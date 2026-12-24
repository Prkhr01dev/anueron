# Anueron: Architecture

Implements the [PRD](PRD.md). Controls are in [SECURITY.md](SECURITY.md). Sarvam facts were checked against its docs on 24 Dec 2026; anything unproven is listed in section 13.

## 1. What drives the design

1. **Traceability.** A value without evidence cannot be `verified`. The database enforces this, not a prompt.
2. **Calls reach real people.** A duplicate call is worse than a missed one.
3. **One developer, five days.** One codebase, one database, one server.
4. **Telephony may not be ready.** Live calls and uploads share everything after the recording arrives.

## 2. Overview

```mermaid
flowchart LR
  F[Founder / Judge] --> W[React app]
  W --> A[FastAPI]
  A --> DB[(PostgreSQL + pgvector)]
  A --> FS[(Private audio volume)]
  J[Worker] --> DB
  J --> FS
  J -->|place call, fetch recording| VA[Sarvam Voice Agents]
  VA -->|phone call| R[Respondent]
  VA -->|webhook| A
  J --> S[Saaras v4]
  J --> L[Sarvam 105B]
  J --> P[Sarvam Prism]
  J --> E[EmbeddingGemma 2]
  A --> L
  A --> E
```

The API and the worker are two processes from the same image. FastAPI serves the built React app, so there is one origin and no CORS setup.

| Part | Choice | Reason |
|---|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2 | Official `sarvamai` SDK; typed boundaries |
| Data | PostgreSQL 17 + pgvector, SQLAlchemy 2, Alembic | Records, queue and vectors in one place |
| Frontend | React, TypeScript, Vite, TanStack Query | Static build, no second server |
| Hosting | Docker Compose + Caddy on one VM | Automatic HTTPS for webhooks, simple rollback |

## 3. Sarvam products

| Need | Product | Detail |
|---|---|---|
| Conversation | Voice Agents | `POST apps.sarvam.ai/api/outbounds/v1/orgs/{org}/workspaces/{ws}/outbounds` |
| Recording | Voice Agents analytics | `GET .../api/analytics/v1/{org}/{ws}/{app}/recordings/{interaction_id}` |
| Speech to text | `saaras:v4`, Batch API | Word timestamps; REST is limited to 30 s per file |
| Drafting, extraction, consultant | `sarvam-105b` | JSON schema output and tool calling |
| Evidence check | `sarvam-prism` | Yes/no with probability |
| Retrieval | `embeddinggemma-2` | 768 dimensions, requires task prefixes |

Two auth headers are in play: `api-subscription-key` for `api.sarvam.ai`, and `X-API-Key` for `apps.sarvam.ai`.

**The voice agent** is built once in the dashboard. It is generic: study questions, respondent name and area are passed as `agent_variables`, so a new study needs no new agent. Its version is pinned in config.

## 4. Pipeline

```mermaid
sequenceDiagram
  participant W as Worker
  participant VA as Voice Agents
  participant API as FastAPI
  participant M as Sarvam models
  W->>W: Check consent, suppression, hours, budget
  W->>VA: Place call (call_id + nonce in metadata)
  VA-->>API: Webhook: attempt finished
  API->>API: Check nonce, enqueue, return 200
  W->>VA: Fetch stereo recording
  W->>M: Transcribe each channel
  W->>M: Extract fields with utterance IDs
  W->>W: Rule checks
  W->>M: Prism check
  W->>W: Save answers + evidence, embed exchanges
```

### 4.1 Call states

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> blocked: gate failed
  queued --> dialing
  dialing --> dial_unknown: timeout, outcome unclear
  dialing --> not_connected: busy, no answer, failed
  dialing --> recording_pending: connected
  dial_unknown --> recording_pending: reconciled
  dial_unknown --> not_connected: reconciled
  [*] --> recording_pending: upload
  recording_pending --> transcribing
  transcribing --> extracting
  extracting --> verifying
  verifying --> done
  recording_pending --> failed
  transcribing --> failed
  extracting --> failed
  verifying --> failed
```

Transitions happen in one function that updates `WHERE id = :id AND state = :expected`. Zero rows updated means another worker already moved it.

### 4.2 Placing a call

1. Lock the call row and run the gate: approved study, consent, not suppressed, inside calling hours, under attempt limit, under spend cap, kill switch off.
2. Set `dialing` and **commit before** the HTTP request.
3. Send the request with `call_id` and a random nonce in `webhook_config.metadata`.
4. Save the returned `attempt_id`.

**Never retry this request automatically.** After a timeout we cannot know whether the phone rang, so the call becomes `dial_unknown` and waits for the webhook or reconciler. Only a definite rejection (4xx) is treated as "not placed".

### 4.3 Webhook

The documented signature applies to saved campaign webhooks. Instant outbound accepts only a URL and metadata, and its docs describe no signature. So:

- Sarvam echoes our metadata; we compare the nonce in constant time against a stored hash.
- The payload is a **hint**. We use it to identify the call and interaction, then fetch the recording with our own API key.
- Handling is idempotent: the event is stored with a unique key, a job is enqueued, and we return 200.
- Webhook transcripts contain only `en_text`, an English translation. They are never used as evidence.

A reconciler runs every 5 minutes and queries the analytics API for calls stuck in `dialing` or `dial_unknown` for over 10 minutes.

### 4.4 Audio and transcript

Recordings are stereo: **respondent on the left, agent on the right**. This gives exact speaker separation without diarization.

1. Validate the WAV, store it, split the channels using Python and NumPy. No FFmpeg required.
2. Send both mono files in one Batch job with `timestamp_granularity=word`.
3. Group words into utterances, splitting on pauses longer than 0.8 s.
4. Merge both speakers by start time and assign IDs: `u1`, `u2`, and so on.

Mono uploads use Batch diarization instead. The founder confirms which speaker is the respondent, because guessing wrong would attribute the agent's words to the respondent.

### 4.5 Extraction and verification

Input: approved fields plus the transcript with utterance IDs. Output, by strict JSON schema:

```json
{
  "field_key": "retailer_margin_pct",
  "status": "answered",
  "value_number": 18,
  "utterance_ids": ["u14"],
  "quote": "हमको अठारह परसेंट मिलता है"
}
```

`status` is `answered`, `not_stated`, `refused` or `unclear`. An `answered` value then passes three checks:

| Check | Method | On failure |
|---|---|---|
| 1. Evidence exists | IDs belong to this call and include a respondent utterance; quote matches the text after normalisation | `needs_review` |
| 2. Value is plausible | Type, unit and range; the number appears in the cited exchange as digits or Hindi/English words | `needs_review` |
| 3. Evidence supports value | Prism: "Does the respondent state that {field} is {value}?" at or above the threshold | `needs_review` |

Check 2 covers the **exchange**, meaning the agent's question plus the reply. When the agent asks "18 percent, sahi hai?" and the respondent says "haan", the number is only in the question.

The Prism threshold starts at 0.80 and is set using the 10 tuning calls, never the held-out set.

## 5. Consultant

**Figures come from SQL. Quotes come from retrieval. The model never writes a number.**

Averages cannot come from RAG, because it sees only the passages it retrieved. The model gets two read-only tools:

| Tool | Parameters | Returns |
|---|---|---|
| `query_metric` | field, aggregate, optional group and filters | Value, `n`, excluded count, answer IDs |
| `search_quotes` | text, optional area and field | Up to 8 exchanges with utterance IDs |

`query_metric` accepts enumerated options only: count, mean, median, min, max, share. The server compiles these into parameterised SQL. **The model never writes SQL**, which removes a class of injection and wrong-query bugs.

Answers use placeholders:

```json
{
  "claims": [
    {
      "kind": "observation",
      "text": "The median margin is {{r1.value}}% across {{r1.n}} shops.",
      "evidence": ["r1"]
    }
  ]
}
```

The server rejects unknown references and any digit typed outside a placeholder, then fills in values. After one failed repair attempt, the user sees the raw results table instead of prose. Spelled-out numbers are not fully caught by this check, so the evaluation set tests for them.

Limits: 6 tool calls, 30 seconds and one repair per question.

**Retrieval:** each exchange is one chunk, embedded as `title: none | text: ...`; queries use `task: search result | query: ...`. At roughly 1,000 chunks, an exact vector scan is enough, so there is no approximate index.

## 6. Data model

```mermaid
erDiagram
  STUDY ||--o{ STUDY_FIELD : defines
  STUDY ||--o{ CONTACT : targets
  CONTACT ||--o{ CONSENT : gives
  CONTACT ||--o{ CALL : receives
  CALL ||--o{ UTTERANCE : contains
  CALL ||--o{ ANSWER : yields
  STUDY_FIELD ||--o{ ANSWER : types
  ANSWER ||--o{ ANSWER_EVIDENCE : cites
  UTTERANCE ||--o{ ANSWER_EVIDENCE : supports
  CALL ||--o{ EXCHANGE : indexed_as
```

| Table | Key columns and constraints |
|---|---|
| `studies` | goal, status, `is_public_demo`, `is_simulated`, approved_at |
| `study_fields` | key, type, unit, question, min/max, enum options; unique (study, key) |
| `contacts` | name, area, language, `phone_encrypted`, `phone_hash`; unique (study, phone_hash) |
| `consents` | contact, purposes, method, granted_at, withdrawn_at |
| `suppressions` | `phone_hash` primary key, reason; applies to all studies |
| `calls` | source, state, attempt_id, interaction_id, nonce_hash, audio_path, cost_paise |
| `utterances` | call, seq, speaker, text, start_ms, end_ms; unique (call, seq) |
| `answers` | call, field, status, value_number, value_text, value_min, value_max, prism_score, model, prompt_version; unique (call, field) |
| `answer_evidence` | answer, utterance; composite primary key |
| `exchanges` | call, first and last seq, text, `embedding vector(768)` |
| `jobs` | kind, dedupe_key, status, run_after, attempts, locked_until; unique (kind, dedupe_key) |
| `webhook_events` | dedupe_key unique, received_at, processed_at |
| `usage_events` | product, model, units, cost_paise, latency_ms, request_id |

Conventions: UUIDv7 keys, `timestamptz` in UTC, money in integer paise, audio offsets in integer milliseconds.

**Evidence rule in the database:** a deferred constraint trigger rejects a commit where a `verified` answer has no respondent utterance in `answer_evidence`.

## 7. API

All routes are under `/api/v1`. Errors use one shape: `{"error": {"code", "message", "request_id"}}`.

| Method and path | Access | Purpose |
|---|---|---|
| `POST /session` | Public, rate limited | Founder login |
| `POST /studies` · `PATCH /studies/{id}` | Founder | Draft and edit |
| `POST /studies/{id}/approve` | Founder | Freeze fields |
| `POST /studies/{id}/contacts` | Founder | Import CSV |
| `GET /studies/{id}/launch-preview` | Founder | Counts, exclusions, cost |
| `POST /studies/{id}/launch` | Founder | Requires the preview token |
| `POST /studies/{id}/recordings` | Founder | Upload audio |
| `GET /studies/{id}/results` | Founder, demo | Table rows |
| `GET /answers/{id}/evidence` · `/clip` | Founder, demo | Quote and short audio clip |
| `GET /studies/{id}/export.xlsx` | Founder, demo | Excel file |
| `POST /studies/{id}/consult` | Founder, demo (limited) | Ask the consultant |
| `POST /webhooks/sarvam/call-finished` | Nonce | Attempt result |
| `GET /healthz` | Public | Liveness and database check |

The launch preview token binds the study version, contact list and cost. If any of them changes, the founder must review again. The UI polls results every 3 seconds, so no WebSocket is needed.

## 8. Background jobs

Jobs live in PostgreSQL and are claimed with `FOR UPDATE SKIP LOCKED` and a lease. Creating a job in the same transaction as the state change means neither can be lost without the other.

| Job | Retries | Notes |
|---|---|---|
| `place_call` | **0** | Max 4 concurrent, the pay-as-you-go limit |
| `fetch_recording` | 6 | A recording may lag the webhook, so 404 is retried |
| `transcribe` | 4 | Stores the job ID so a restart resumes polling |
| `extract`, `verify`, `embed` | 4 | Replace previous output in one transaction |
| `reconcile_calls`, `purge_expired` | Scheduled | |

## 9. Failure handling

| Failure | Behaviour |
|---|---|
| 429, 500, 502, 503 | Backoff with jitter from 1 s, max 60 s; honour `Retry-After` |
| 400, 403, 422 | No retry; mark failed with a readable reason |
| 402, credits exhausted | Pause all paid jobs and show a banner |
| Output cut off (`finish_reason=length`) | Treat as failure; retry once with a higher limit, never parse partial JSON |
| Prism unavailable | Values stay `needs_review`; the check is never skipped |
| Webhook lost | Reconciler recovers it |
| Worker dies | Lease expires and another run picks up the job |

`max_tokens` is always set explicitly: the 2,048 default includes reasoning tokens and can truncate extraction.

## 10. Observability

JSON logs carry `request_id`, `call_id` and `job_id`, never phone numbers or transcripts. `usage_events` records cost, latency and Sarvam's request ID for each paid request. A founder-only status page shows calls by state, failed jobs, oldest queued job, and spend against the cap.

## 11. Evaluation

`make eval` compares results with persona cards and writes `eval/report.md`: metrics from PRD section 10, a per-field breakdown, every error, model IDs, prompt versions and commit hash.

- Persona cards live in `eval/personas/` with fictional names and no phone numbers.
- Tuning and held-out call IDs are fixed in a committed file before tuning starts.
- Model responses are cached by input hash, so report changes cost nothing.

## 12. Decisions

| # | Decision | Rejected | Reason and cost |
|---|---|---|---|
| 1 | Modular monolith | Microservices | One developer; module boundaries keep later splits possible |
| 2 | PostgreSQL queue | Redis, Celery | Atomic with state changes; would need revisiting at high volume |
| 3 | pgvector | Separate vector database | About 1,000 vectors |
| 4 | Typed metric tool | Free-form text-to-SQL | Safer and testable; answers fewer kinds of question |
| 5 | Re-transcribe the recording | Webhook or analytics transcript | Need original words with timestamps; costs about ₹1 per call-minute for both channels |
| 6 | Own extraction step | Agent output variables | Output variables are string or enum and carry no evidence |
| 7 | Instant outbound API | Campaigns | Per-call gate and correlation; we give up built-in retries and signed webhooks |
| 8 | Python | Java | Official SDK and AI tooling |

**Beyond the hackathon:** signed campaign webhooks, object storage, tenant isolation with row-level security, and a telemarketing compliance review would come first.

## 13. Unproven: test on day 1

| # | Question | If it fails |
|---|---|---|
| 1 | Can our account call an Indian mobile? | Upload path (PRD section 12) |
| 2 | Does Batch STT handle the 11.025 kHz recordings well? | Resample to 16 kHz and compare |
| 3 | Are word timestamps accurate enough for clips? | Widen clip padding from 1 s to 2 s |
| 4 | Does metadata come back unchanged in the webhook? | Match on `attempt_id`; keep fetching from the API |
| 5 | Does `sarvam-105b` follow strict schemas and placeholders reliably? | Simplify the schema; one field per request |
| 6 | How are spoken Hindi numbers written in `transcribe` mode? | Extend the number normaliser |

## 14. Repository layout

```text
backend/
  app/
    api/          routes, auth, request and response models
    studies/      goal, fields, contacts, consent
    calls/        gate, dialing, webhook, reconciliation
    evidence/     audio, transcript, extraction, verification
    consultant/   tools, retrieval, answer rendering
    export/       Excel
    sarvam/       the only code that calls Sarvam
    jobs/         queue and worker
    core/         config, database, logging, errors
  prompts/        versioned prompt files
  migrations/
  tests/
frontend/src/     features/, components/, api/
eval/             personas/, splits.json, report.md
deploy/           compose file, Caddyfile
docs/
```

Modules call each other through their `service.py`. `sarvam/` and `core/` import no feature module.

## Sources

[Instant outbound](https://docs.sarvam.ai/api-reference/instant-outbound/create) · [its webhook](https://docs.sarvam.ai/api-reference/instant-outbound/webhook-payload) · [recordings API](https://docs.sarvam.ai/api-reference/analytics/recordings) · [stereo recordings](https://docs.sarvam.ai/voice-agents/monitor/call-recordings) · [Batch STT](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api) · [Chat](https://docs.sarvam.ai/api-reference/chat/chat-completions-v2) · [Decisions](https://docs.sarvam.ai/api/token-factory/decisions-api) · [Embeddings](https://docs.sarvam.ai/api/token-factory/embeddings-api) · [errors](https://docs.sarvam.ai/api/getting-started/errors-troubleshooting)
