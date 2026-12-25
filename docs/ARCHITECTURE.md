# Anueron: Architecture

Implements the [PRD](PRD.md). Controls are in [SECURITY.md](SECURITY.md). Sarvam facts were checked against its docs on 24 Dec 2026; anything unproven is listed in section 14.

## 1. What drives the design

1. **Configuration over code.** The core knows about fields, proposals and approvals. It does not know about detergent.
2. **AI proposes, people approve, code executes.** No model or voice agent can change an order or stock.
3. **Traceability.** The database rejects a verified value without evidence.
4. **Calls reach real people.** A duplicate call is worse than a missed one.
5. **One developer, five days.** One codebase, one database, one server.

## 2. Overview

```mermaid
flowchart LR
  C[Shop, dealer or customer] <-->|phone or browser| VA[Sarvam Voice Agents]
  VA -->|read-only lookup| A[FastAPI]
  VA -->|call finished| A
  U[Owner and manager] --> W[React app]
  W --> A
  A --> DB[(PostgreSQL + pgvector)]
  J[Worker] --> DB
  J -->|calls, recordings| VA
  J -->|speech, reasoning, checks| M[Sarvam models]
  A -->|consultant| M
  J -->|approved only| WA[WhatsApp Cloud API]
  WA --> U
  WA --> C
```

The API and worker are two processes from one image. FastAPI also serves the built React app, so there is one origin.

| Part | Choice | Reason |
|---|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2 | Official SDK; typed boundaries |
| Data | PostgreSQL 17 + pgvector, SQLAlchemy 2, Alembic | Transactions, queue and vectors in one place |
| Frontend | React, TypeScript, Vite, TanStack Query | Static build |
| Hosting | Docker Compose + Caddy on one VM | HTTPS for webhooks, simple rollback |

## 3. External services

| Need | Service |
|---|---|
| Conversation | Sarvam Voice Agents: inbound deployment, instant outbound, browser SDK |
| Transcript | `saaras:v4` Batch API with word timestamps |
| Drafting, extraction, consultant | `sarvam-105b` with JSON schema and tools |
| Evidence check | `sarvam-prism`, a yes/no answer with probability |
| Quote search | `embeddinggemma-2`, 768 dimensions |
| Confirmation | WhatsApp Cloud API, called by our worker |

`api.sarvam.ai` uses the `api-subscription-key` header; `apps.sarvam.ai` uses `X-API-Key`.

## 4. Playbooks

A playbook is data, validated by a strict schema. Example, shortened:

```yaml
key: order-desk
business_name: Anueron
direction: inbound
goal: Take a repeat order from a shop
languages: [hi-IN, en-IN]
fields:
  - key: items
    type: line_items
    ask: What would you like to order, and how many?
    required: true
  - key: needed_by
    type: date
    ask: When do you need it?
actions:
  - use: create_order
    from: items
    approve: manager
notify:
  - on: order.approved
    to: [owner, contact]
    template: order_confirmed
```

- **Field types:** `text`, `number`, `choice`, `date`, `line_items`.
- **Actions** come from a registry in code. Each has an input schema, a preview and an executor. Version 1 has `create_order`, `adjust_stock`, `log_feedback` and `request_callback`.
- **Approval:** `create_order` and `adjust_stock` always need approval. A playbook cannot switch this off; validation rejects it. Logging feedback changes nothing outside the call record, so it needs none.
- **Versions:** publishing freezes a version. Each call stores the version it used, so old results stay explainable.
- **No code:** playbooks cannot contain expressions, templates that execute, URLs or credentials.

**Drafting:** `sarvam-105b` turns a description into this schema. Invalid drafts return clear errors. Only an owner can publish.

**One generic voice agent** serves every playbook. Its instructions, opening line and questions arrive as agent variables: at launch for outbound and browser calls, or from an `on_start` hook for inbound. The number dialled selects the inbound playbook.

## 5. Call pipeline

```mermaid
sequenceDiagram
  participant C as Contact
  participant VA as Voice Agent
  participant API as FastAPI
  participant W as Worker
  participant M as Manager
  C->>VA: Speaks
  VA->>API: Look up product (read-only)
  VA-->>API: Call finished
  API->>W: Queue job
  W->>VA: Fetch recording
  W->>W: Transcribe, extract, verify
  W->>API: Save proposal
  M->>API: Listen, then approve
  API->>API: Order + stock + messages, one transaction
  W->>C: WhatsApp confirmation
```

### 5.1 Three ways in, one pipeline

| Source | Start | Identifying the call |
|---|---|---|
| Inbound phone | Caller dials our number | Signed deployment webhook with `interaction_id` |
| Outbound phone | Worker, after the call gate | `call_id` and random nonce in webhook metadata |
| Browser | Signed-in tester | Session created by our server |

After the recording arrives, all three follow the same path.

### 5.2 Outbound calls

The worker checks the gate just before dialling: launched run, consent, suppression, telecom declaration, hours, attempts, budget, kill switch. It commits the `dialing` state **before** sending the request.

**The request is never retried automatically.** After a timeout we cannot know whether the phone rang, so the call becomes `dial_unknown` until a webhook or the reconciler resolves it.

### 5.3 Browser calls

Sarvam's web SDK accepts a `baseUrl` and an empty `apiKey`, so our server can act as a proxy and add the key. The proxy allows only the paths the SDK needs, for one configured agent, with a signed-in session, a time limit and a spend cap.

### 5.4 Live lookup

The agent has one tool: `POST /api/v1/voice/products/lookup`. It uses its own bearer token, stored in Sarvam's Secrets, and returns matching names, units and whether stock is available. It cannot see customers or prices we have not approved for sharing, and cannot write. It answers within 1 second or the agent says the manager will check.

### 5.5 Webhooks

- **Inbound:** use a stored webhook configuration, so deliveries carry an HMAC signature. We verify it over the timestamp and raw body. The call record is created when the call ends.
- **Outbound:** instant calls accept only a URL and metadata, with no documented signature. We verify our per-call nonce.
- In both cases the payload is a **hint**. We fetch the recording from Sarvam with our own key.
- Events are stored under a unique key, so repeats are harmless. A reconciler finds calls whose webhook never arrived.

### 5.6 Transcript and evidence

Phone recordings are stereo: the contact on the left, the agent on the right. We split the channels and transcribe each with word timestamps, which separates speakers without guessing. Words are grouped into utterances with IDs such as `u14`.

Extraction returns values with utterance IDs and quotes. Each value then passes three checks:

| Check | Method |
|---|---|
| 1. Evidence exists | IDs belong to this call, include the contact's words, and the quote matches |
| 2. Value fits | Type, unit and range are valid; the number appears in that exchange, as digits or words; the product matches one catalogue item |
| 3. Reply supports it | Prism probability is at or above the threshold (starts at 0.80, set on tuning calls only) |

Any failure means `needs_review`. For line items, every line is checked separately.

**Corrections matter.** In "10 packets... no, make it 12", the last confirmed value wins and both utterances are kept as evidence. The agent's read-back plus the contact's "yes" is the strongest evidence.

## 6. Proposals, approval and stock

```mermaid
stateDiagram-v2
  [*] --> needs_review: some value is unclear
  [*] --> ready: all values verified
  needs_review --> ready: manager fixes or removes it
  ready --> approved: manager approves
  ready --> declined
  needs_review --> declined
  approved --> [*]
  declined --> [*]
```

Approval runs in **one database transaction**:

1. Lock the proposal and check that it is `ready` and its version matches what the manager saw.
2. Lock the products in ID order, which avoids deadlocks.
3. Check availability. If stock is short, stop and show the manager.
4. Create the order, stock movements, approval record and queued WhatsApp messages.
5. Commit.

So there is never an order without its stock movement, or a confirmation for something that was not saved. Approving twice returns the first result.

**Stock is a ledger.** Each change is a new row in `stock_movements`; nothing is overwritten. Corrections are new movements. `products.available` is a running total with a database rule that keeps it at or above zero.

**WhatsApp messages** are sent by the worker after commit. The Cloud API has no general idempotency guarantee we rely on, so an unclear timeout is marked `unknown` for a person to check, not resent. Messages use fixed templates filled with approved data. No model writes them.

## 7. Business consultant

**Figures come from SQL. Quotes come from retrieval. The model never writes a number.**

| Tool | Input | Returns |
|---|---|---|
| `query_metric` | Metric, aggregate, optional group and filters, from fixed lists | Value, sample size, excluded count, source IDs |
| `search_quotes` | Text and optional filters | Up to 8 exchanges with utterance IDs |

Metrics come from orders, stock and the numeric or choice fields of published playbooks, so a new playbook becomes queryable without code. The server builds parameterised SQL.

Answers contain placeholders such as `{{r1.value}}`. The server rejects unknown references or digits outside placeholders, then fills in values. After one failed repair it shows the raw table. Limits: 6 tool calls and 30 seconds.

### Daily summary

`GET /summary` builds the owner's **Today** view from saved records. It uses the same metric code as the consultant, so the two can never show different figures.

| Part | Source |
|---|---|
| Call counts | `calls`, grouped by state |
| Findings | Numeric and choice fields: SQL over `verified` values, with sample size and excluded count |
| Themes in open answers | `sarvam-105b` groups the replies and returns their IDs; **the server counts them** |
| Waiting | Proposals not yet decided, values needing review, failed messages |

- "Today" means the calendar day in IST. A call belongs to the day it started.
- Call counts are mutually exclusive: completed, ended early, not reached, still processing. They always add up to the calls attempted.
- While calls are processing, the summary is labelled **"So far"**. It becomes **"Final"** when none remain. A later correction updates it and shows the time.
- Fewer than five answers are shown individually, without an average.

## 8. Data model

```mermaid
erDiagram
  PLAYBOOK ||--o{ PLAYBOOK_VERSION : has
  PLAYBOOK_VERSION ||--o{ CALL : guides
  CONTACT ||--o{ CALL : takes_part_in
  CALL ||--o{ UTTERANCE : contains
  CALL ||--o{ FIELD_VALUE : yields
  FIELD_VALUE }o--o{ UTTERANCE : evidenced_by
  CALL ||--o{ PROPOSAL : creates
  PROPOSAL ||--o| APPROVAL : decided_by
  APPROVAL ||--o| ORDER : creates
  ORDER ||--|{ ORDER_LINE : has
  APPROVAL ||--o{ STOCK_MOVEMENT : causes
  PRODUCT ||--o{ STOCK_MOVEMENT : changes
  APPROVAL ||--o{ NOTIFICATION : sends
```

| Table | Key columns and rules |
|---|---|
| `playbook_versions` | playbook, version, `spec` JSON, published_at; immutable once published |
| `contacts` | kind, name, language, `phone_encrypted`, `phone_hash` unique |
| `consents`, `suppressions` | purpose, method, time; suppression applies to every playbook |
| `runs` | outbound batch, playbook version, launched_by |
| `calls` | direction, source, state, playbook version, interaction_id unique, cost_paise |
| `utterances` | call, seq, speaker, text, start_ms, end_ms |
| `field_values` | call, field key, item index, status, review_reason, typed value, prism_score, model, prompt_version |
| `value_evidence` | field value, utterance, exact quote |
| `products` | name, aliases, unit, `available` with `CHECK (available >= 0)` |
| `proposals` | call, action, payload, version, status, warnings; unique (call, action) |
| `approvals` | proposal unique, decision, user, original and final payload, reason |
| `orders`, `order_lines` | approval unique; product, quantity, unit |
| `stock_movements` | product, change, reason, approval; append-only |
| `notifications` | approval, recipient, template, language, approved text, status, reason; unique (approval, recipient, template); never queued again once sent or ended |
| `phone_lines` | number we own (hash and last 4 digits), playbook that answers it |
| `exchanges` | question and reply, `embedding vector(768)` |
| `jobs`, `webhook_events`, `usage_events`, `audit_events` | Operations |

`orders`, and any stock movement caused by a call, require an `approval_id`. This makes "no change without approval" a foreign key, not a convention. Opening stock from a CSV import is recorded separately with the importing user.

Conventions: UUIDv7 keys, UTC timestamps, money in paise, audio offsets in milliseconds, whole-number quantities in the product's base unit.

## 9. API

All under `/api/v1`. Errors share one shape: `{"error": {"code", "message", "request_id"}}`.

| Method and path | Access | Purpose |
|---|---|---|
| `POST /session` | Public, limited | Login |
| `POST /playbooks/draft` | Owner | Description to draft |
| `POST /playbooks/{id}/publish` | Owner | Freeze a version |
| `POST /contacts/import` · `/products/import` | Owner | CSV |
| `GET /runs/preview` · `POST /runs` | Owner | Review, then launch outbound calls |
| `POST /browser-calls` · `/sarvam-proxy/*` | Owner, manager | Test in the browser |
| `POST /voice/products/lookup` · `/voice/on-start` | Voice agent token | Read-only call context |
| `GET` · `PUT` · `DELETE /phone-lines` | Owner | Which playbook answers which number |
| `POST /webhooks/sarvam/calls` · `/webhooks/whatsapp` | Signature | Events |
| `GET /webhooks/whatsapp` | Verify token | Meta's one-time check of our address |
| `GET /proposals` | Manager, demo | Inbox |
| `GET /proposals/open` | Manager | How many wait for a decision |
| `POST /proposals/{id}/approve` · `/decline` | Manager | Needs the version seen |
| `GET /values/{id}/evidence` · `/clip` | Owner, manager, demo | Quote and short clip |
| `GET /orders` · `/products` · `/results` | Owner, manager, demo | Lists |
| `GET /results/export.xlsx` | Owner, manager, demo | Excel |
| `GET /summary?date=&playbook=` | Owner, manager, demo | Daily counts, findings and open items |
| `POST /consult` | Owner, demo (limited) | Ask the consultant |

## 10. Background jobs

Jobs live in PostgreSQL, claimed with `FOR UPDATE SKIP LOCKED` and a lease. A job is created in the same transaction as the change that needs it.

| Job | Retries |
|---|---|
| `place_call` | **0** |
| `fetch_recording` | 6; the recording may arrive after the webhook |
| `transcribe`, `extract`, `verify`, `embed` | 4; each replaces its earlier output |
| `send_whatsapp` | 4, only after a definite temporary rejection |
| `reconcile_calls`, `purge_expired` | Scheduled |

## 11. Failure handling

| Failure | Behaviour |
|---|---|
| Sarvam 429, 500, 502, 503 | Backoff with jitter, 1 s to 60 s; honour `Retry-After` |
| Sarvam 402 | Pause paid jobs and show a banner; retrying will not help |
| Truncated model output | Failure; retry once with a higher limit |
| Prism unavailable | Values stay `needs_review`; the check is never skipped |
| Lookup tool fails mid-call | Agent notes the request and says the manager will check |
| Stock changed since the call | Approval stops and shows current availability |
| WhatsApp fails | Order stays valid; failure is visible in the inbox |
| No WhatsApp consent, or contact suppressed | Not sent; the reason is shown |
| Webhook lost, worker dies | Reconciler, or lease expiry, recovers the work |

## 12. Observability and evaluation

Logs carry request, call and job IDs, never phone numbers or transcripts. `usage_events` records each paid model request. Its highest possible cost is saved before the request, corrected afterwards, and counts towards the spend cap. `audit_events` records who published, launched, approved, edited or declined.

`make eval` compares results with persona cards and writes `eval/report.md`: PRD metrics per playbook, every error, model and prompt versions, and commit hash. Held-out calls are fixed in a committed file before tuning.

## 13. Decisions

| # | Decision | Rejected | Reason and cost |
|---|---|---|---|
| 1 | Playbooks as validated data | Generated code or a workflow engine | Safe and testable; new action types still need code |
| 2 | Approval enforced by foreign keys | Approval as a UI step | Cannot be bypassed by a bug elsewhere |
| 3 | Proposal built after the call | Agent writes orders live | A mishearing never becomes an order; confirmation comes minutes later |
| 4 | Stock ledger | Editable stock number | Full history; slightly more work to read |
| 5 | One generic voice agent | One agent per playbook | New jobs without dashboard work; instructions must stay compact |
| 6 | Transcribe recordings ourselves | Webhook transcript | We need original words with timing; about ₹1 per call-minute |
| 7 | Server proxy for browser calls | Key in the browser | A key in a public page will be stolen |
| 8 | WhatsApp for messages only | Approval by reply | Clear identity and audit trail |
| 9 | Modular monolith on PostgreSQL | Microservices, Redis, vector database | Fits the team size and data volume |

**After the hackathon:** separate businesses with row-level security, accounting and stock-system connectors, object storage, and a full calling-compliance review.

## 14. Unproven: test on day 1

| # | Question | If it fails |
|---|---|---|
| 1 | Does the browser SDK work through our proxy, including its WebSocket? | Use the Python SDK on the server and stream audio ourselves |
| 2 | Are browser calls recorded in stereo and available through the API? | Capture both sides in our own session |
| 3 | Can agent variables carry a full playbook reliably? | One agent per playbook |
| 4 | Can an `on_start` hook set the inbound playbook before the greeting? | One inbound agent, order desk only |
| 5 | How long does number KYC take? | Browser calls only |
| 6 | Are timestamps accurate on 11 kHz phone audio? | Resample; widen clips to 2 s each side |
| 7 | Does `sarvam-105b` handle corrections and Hindi numbers? | Rely on the agent's read-back; extend number rules |

**Seen on 25 Dec, in one 83-second browser call:**

- **1, yes.** The SDK worked through our proxy and WebSocket relay.
- **2, yes.** The recording is 16 kHz stereo, contact left and agent right. It was not ready at once; the first retry, about a minute later, found it. In the next call, Sarvam answered 200 after 3 seconds with a file that was not a usable WAV; minutes later the file was good. Both cases are retried.
- **3, partly.** The agent followed the opening and goal. In a second call it took a Hindi order, accepted a correction, read the order back and said a manager will confirm it.
- **4, open.** Sarvam's docs let `on_start` fill variables before the agent speaks, but not replace the greeting. So the greeting must be only the `opening` variable, with a default that holds the AI and recording notice. The docs do not list the dialled number as an input: with one phone line we do not need it.
- Sarvam's docs say a call uses the latest committed version of the agent. Ours kept using version 1 after version 2 was committed, so `SARVAM_AGENT_VERSION` names the version.
- **Not yet run against the real service:** reading and checking values (request shapes, whether strict mode accepts our schema, and whether 0.80 is the right threshold), clip timing, phone calls, Sarvam's signed webhook, and WhatsApp.
- An interaction ID holds a time with colons, as in `20260828/8448d531-12:47:17-0f1a2cb7`.
- Before it confirms a call, Sarvam sends sound at 8 kHz even when 16 kHz was asked for. The relay drops it. In two recordings the agent starts speaking at 0.9 s or later, and two other calls were confirmed within 0.8 s, so no words seem to be lost.

## 15. Repository layout

```text
backend/
  app/
    api/            routes, auth, request and response models
    playbooks/      schema, drafting, publishing, versions
    calls/          inbound, outbound gate, browser proxy, webhooks
    evidence/       audio, transcript, extraction, verification
    actions/        registry, proposals, approval
    commerce/       products, stock ledger, orders
    notifications/  WhatsApp templates and delivery
    consultant/     metric and quote tools, answer rendering
    sarvam/         the only code that calls Sarvam
    jobs/  core/
  prompts/  migrations/  tests/
playbooks/          order-desk, restock-calls, product-feedback
frontend/src/       features/, components/, api/
eval/               personas/, splits.json, report.md
deploy/  docs/
```

`playbooks`, `evidence` and `actions` never import `commerce`. Actions register themselves at startup, which keeps the core free of business specifics.

## Sources

[Inbound calls](https://docs.sarvam.ai/voice-agents/deploy/inbounds) · [inbound webhook](https://docs.sarvam.ai/api-reference/deployments/webhooks/webhook-payload) · [instant outbound](https://docs.sarvam.ai/api-reference/instant-outbound/create) · [API tools](https://docs.sarvam.ai/voice-agents/build/tools/https-tool) · [browser SDK and proxy](https://docs.sarvam.ai/voice-agents/deploy/sdks/web) · [recordings](https://docs.sarvam.ai/voice-agents/monitor/call-recordings) · [Batch speech to text](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api) · [Prism](https://docs.sarvam.ai/api/token-factory/decisions-api) · [embeddings](https://docs.sarvam.ai/api/token-factory/embeddings-api)
