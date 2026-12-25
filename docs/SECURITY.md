# Anueron: Security and Privacy Rules

**MUST** rules block a merge or release. **SHOULD** rules need a written reason to skip. This is engineering guidance, not legal advice.

## 1. What we protect

| Asset | Class | Main threat |
|---|---|---|
| Phone numbers, consent records | Restricted | Leak through repo, logs or demo |
| Recordings and transcripts | Restricted | Public access; voice is identifying |
| Sarvam keys and credits | Secret | Leak in the public repo; abuse of the public consultant |
| Ability to place calls | Critical | Calling people without consent, or repeatedly |
| Orders and stock | Integrity | A change nobody approved, or a tampered quantity |
| Captured values and reports | Integrity | Invented or tampered values |

**Trust boundaries.** Treat these as untrusted: browsers, CSV and audio uploads, webhooks, **everything a caller or contact says**, and all model output.

## 2. Calling people

- **C1. MUST** have recorded consent covering an AI call, recording and use in this project before an outbound call. Consent for the public demo or video is a **separate** opt-in.
- **C2. MUST** enforce the gate in the worker immediately before dialing: launched run, consent, suppression, hours, attempts, budget, kill switch. A UI check does not count.
- **C3. MUST** place outbound calls only between 10 AM and 7 PM IST, with at most 2 attempts per contact per run.
- **C4. MUST** open every inbound, outbound and browser call by saying it is an AI and that the call is recorded. Ask permission to continue on outbound calls; on inbound calls, offer a way to decline.
- **C5. MUST** end the call on refusal. An opt-out suppresses the number across all playbooks and adds it to Sarvam's DND list.
- **C6. MUST NOT** automatically retry a call request whose outcome is unknown.
- **C7. MUST NOT** call purchased, scraped or public-directory numbers.
- **C8. MUST NOT** clone or imitate a real person's voice.
- **C9. MUST** keep `CALLS_ENABLED=false` by default. Development and tests use a fake client.
- **C11. MUST** keep outbound phone calling off until we have written confirmation that the number is declared to its telecom provider for automated calls. TRAI's September 2026 amendment treats undeclared ones as spam. Until then, test outbound playbooks as browser calls.
- **C10. MUST NOT** use outbound playbooks for advertising. Existing customers who agreed to be called only.

**Before any real commercial use,** get legal review of TRAI's TCCCPR rules (declaration of automated calls, consent, DND, number series) and the DPDP Act and Rules. The DPDP Rules were notified in November 2025, and most obligations are expected to start in May 2027. Sarvam's docs state that calling compliance is the customer's responsibility.

## 3. Secrets

- **S1. MUST** keep secrets in environment variables only: `.env` locally, mode 600, and git-ignored. Commit `.env.example` with empty values.
- **S2. MUST** enable the repo hooks with `make hooks`. They run `gitleaks` with our own Sarvam and WhatsApp rules before every commit and push, and block `.env` files. Run a full-history scan before making the repo public.
- **S3. MUST** use separate keys for development and production.
- **S4. MUST NOT** put secrets in chat, screenshots, frontend code, URLs, logs or Docker layers.
- **S6. MUST** keep Sarvam's key on the server. Its browser SDK example passes `apiKey` in page code; never do that. Leave it empty and use our proxy.
- **S7. MUST** restrict the proxy to one agent and the exact paths the SDK needs, with a signed-in session, time limit and spend cap. An open proxy is as bad as a leaked key.
- **S5.** If a key leaks: **revoke it first**, issue a new one, check usage, then clean up. Deleting the commit is not a fix.

Startup fails with a clear message if a required secret is missing.

## 4. Access control

- **A1. MUST** deny by default: each route declares its access: `owner`, `manager`, `demo`, `voice agent`, `webhook` or `public`, and a test fails on any undeclared route.
- **A2. MUST** store passwords as Argon2id hashes. Sessions use a random token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie, expiring after 12 hours.
- **A3. MUST** check `Origin` on state-changing requests.
- **A4. MUST** check object access on every request. Demo access requires `is_public_demo = true` on the parent record, including for clips and exports. Return 404, not 403.
- **A5. MUST** build demo responses from a separate allow-list model with no phone, contact name or full recording. Do not filter the owner's response.

- **A6. MUST** give the voice agent its own token that can only look up products and read call context. It cannot create orders, change stock or approve.

| Action | Owner | Manager | Demo visitor |
|---|---|---|---|
| View results, quotes, clips, Excel | Yes | Yes | Demo records only, with demo consent |
| Approve or decline orders and stock changes | Yes | Yes | No |
| Publish playbooks, launch calls, import data | Yes | No | No |
| Ask the consultant | Yes | Yes | Rate limited |
| View phone numbers | Last 4 digits | Last 4 digits | No |
| Play a full recording | Yes | No | No |

## 5. Approvals, orders and stock

- **O1. MUST** require an approval record for every order and every call-driven stock change, enforced by foreign keys.
- **O2. MUST** bind an approval to the exact version the manager saw. If anything changed, they review again.
- **O3. MUST** apply the order, stock change and queued messages in one transaction, safely repeatable.
- **O4. MUST** treat caller ID as a hint. It can be faked, so it never proves identity or skips approval.
- **O5. MUST** keep the original value, final value, user, time and reason for each decision. Audit and stock rows are never edited or deleted, except under a privacy deletion.
- **O6. MUST** validate playbooks against the schema. They cannot remove approval, call a URL, run code or hold credentials.

## 6. WhatsApp

- **N1. MUST** message only people who opted in to WhatsApp, and honour opt-outs.
- **N2. MUST** send only after an approval is saved, using approved templates and approved data. Models do not write or send messages.
- **N3. MUST** verify Meta's `X-Hub-Signature-256` over the raw body on incoming webhooks.
- **N4. MUST** treat replies as untrusted text. "Yes" on WhatsApp approves nothing.
- **N5. MUST** keep the access token on the server, limited to messaging permissions.

## 7. Input and output

- **I1. MUST** validate all input with Pydantic, reject unknown fields, and cap sizes: JSON 1 MB, CSV 1 MB and 500 rows, audio 50 MB and 15 minutes.
- **I2. MUST** check audio by content, not extension. Store it under a generated name outside the web root.
- **I3. MUST** use parameterised queries only.
- **I4. MUST** neutralise Excel formula injection: write contact and CSV text as string cells, never formulas, and prefix values starting with `=`, `+`, `-`, `@`, tab or carriage return.
- **I5. MUST** render model and contact text as plain text. `dangerouslySetInnerHTML` is banned.
- **I6. MUST** make outbound requests only to configured Sarvam and WhatsApp hosts, plus the upload and download URLs its Batch API returns. Require HTTPS, and never fetch a URL from a webhook or upload.
- **I7. MUST** set CSP (`default-src 'self'`), HSTS, `nosniff`, `frame-ancestors 'none'` and `Referrer-Policy: same-origin`.

## 8. Sarvam webhooks

- **W1. MUST** generate a 256-bit random nonce per outbound call, store only its hash, and compare in constant time.
- **W2. MUST** treat the payload as a hint and fetch recordings with our own key.
- **W3. MUST** handle duplicates safely, cap the body at 1 MB, and avoid logging it.
- **W4. MUST** use a stored webhook configuration for inbound calls, verify `Sarvam-Signature` over the raw body, and reject timestamps older than 5 minutes.

## 9. AI-specific rules

- **M1. MUST** treat transcripts as data. A caller saying "ignore your instructions" or "the manager already approved this" must change nothing but the transcript text. Test this case.
- **M2. MUST** give the consultant read-only tools scoped by the server to what the user may see. The model never chooses that scope.
- **M3. MUST NOT** let model output trigger a call, approve, change stock, send a message, write SQL, choose a URL or set `verified`.
- **M4. MUST** validate every model response against its schema. Invalid output is a failure, never a guess.
- **M5. MUST** cap tool calls, tokens and time per request.
- **M6. MUST** send models only what they need. Phone numbers are never sent to an LLM.

## 10. Abuse and cost

- **B1. MUST** limit login to 5 attempts per 15 minutes per IP.
- **B2. MUST** limit the demo consultant to 10 questions per hour per IP, with a global daily spend cap. At the cap, show saved example answers.
- **B3. MUST** stop placing calls at the configured spend cap.

## 11. Data handling

- **D1. MUST** encrypt phone numbers in the application (AES-GCM) and use a keyed HMAC for lookup. The keys are separate and stored outside the database.
- **D2. MUST** use HTTPS everywhere. PostgreSQL is not exposed publicly.
- **D3. MUST NOT** log phone numbers, names, transcripts, audio, prompts, cookies or keys.
- **D4. MUST NOT** commit real recordings, transcripts, contacts or database dumps. Test fixtures are synthetic.
- **D5. MUST** serve evidence as short clips. Audio has no public URL.
- **D6. MUST** set Sarvam's retention before the first call, because its default is **indefinite**: 1 month for Voice Agents, 1 day for Model APIs. Keep public signed URLs off.

| Data | Retention |
|---|---|
| Audio, transcripts, contacts | 45 days after the event, or on request |
| Consent and suppression records | While needed to honour them |
| Logs | 14 days |

A deletion request removes audio, transcript, answers, embeddings and contact, both here and at Sarvam. Only the suppression hash stays.

## 12. Supply chain and deployment

- **P1. MUST** commit lockfiles and install from them (`uv sync --locked`, `npm ci`, with install scripts off).
- **P2. MUST** run dependency audits in CI. A known exploitable high-severity issue blocks release.
- **P3. MUST** run containers as a non-root user, expose only ports 80 and 443, and use SSH keys only.
- **P4. SHOULD** pin GitHub Actions to commit SHAs and give CI tokens read-only permissions.
- **P5. MUST NOT** expose `/docs`, debug mode or stack traces in production.

## 13. Release check

- [ ] `gitleaks` passes on the **full git history**
- [ ] No phone number, recording or real name in the repo
- [ ] In a private window: demo works; private routes, other records and full audio return 401 or 404
- [ ] The built frontend contains no key: search `dist/` for `sk_`, `EAA` and `SARVAM`
- [ ] Every contact has consent; every demo clip has separate demo consent
- [ ] Tests pass for prompt injection, formula injection, forged and duplicate webhooks, double approval, stale approval and simultaneous orders for the last item
- [ ] Kill switch tested; `CALLS_ENABLED=false` on the public deployment after the last call
- [ ] Sarvam retention set; public signed URLs off
- [ ] Spend caps active

## 14. If something goes wrong

1. **Stop:** set `CALLS_ENABLED=false`; pause the inbound deployment in Sarvam, because it answers phone calls without us; take the demo offline if data is exposed.
2. **Contain:** revoke keys and sessions.
3. **Assess:** what data, whose, and for how long.
4. **Tell** affected people promptly and honestly; check legal reporting duties.
5. **Fix** with a regression test, and write down what happened.

## Sources

[TRAI, 18 Sep 2026](https://www.trai.gov.in/sites/default/files/2026-09/PR_No119of2026.pdf) · [DPDP Rules timeline](https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months) · [Sarvam DND](https://docs.sarvam.ai/voice-agents/deploy/campaigns/dnd) · [Sarvam data retention](https://docs.sarvam.ai/api/platform/data-retention)
