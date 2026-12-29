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

**Trust boundaries.** Treat these as untrusted: browsers, Excel, CSV, PDF and audio uploads, webhooks, **everything a caller or contact says**, and all model output.

## 2. Calling people

- **C1. MUST** have recorded consent covering an AI call, recording and use in this project before an outbound call. Consent for the public demo or video is a **separate** opt-in.
- **C2. MUST** enforce the gate in the worker immediately before dialing: launched run, consent, suppression, hours, attempts, budget, kill switch. A UI check does not count.
- **C3. MUST** place outbound calls only between 10 AM and 7 PM IST, with at most 2 attempts per contact per run. Browser calls to the people of a run follow every rule except the hours, because no phone rings.
- **C4. MUST** tell the person at the start of every inbound, outbound and browser call that it is an AI and that the call is recorded. On outbound calls that is in the first words, with the question whether to go on. On inbound calls the agent says hello, the caller answers, and the notice is the agent's first reply, before anything else. Since 29 Dec the owner has the callers' line "say so if you do not want this" left out; whoever refuses the recording still ends the call (C5).
  - **Limit:** code fixes the first words, but the model speaks the first reply. On 29 Dec we wrote 12 different first answers to it, and it said the notice word for word in all 182 replies, and in all 30 in English. Three earlier wordings failed: "हाँ जी" could make it ask for a name instead. With earlier wordings it said goodbye in all 12 tries in which the recording was refused. These were written tests with `sarvam-105b-conversations`, not real calls, and a playbook with another opening is not measured. A caller who hangs up before the reply has heard no notice.
- **C5. MUST** end the call on refusal. An opt-out suppresses the number across all playbooks of all businesses here.
  - **Said in a call:** after every transcript, whatever the playbook, a job looks for it. The model may only point at lines. Code checks that the lines exist and that the contact spoke at least one of them, and takes the number from the call's own record. So a caller can stop only their own number, and nothing said in a call lifts a stop.
  - **In doubt the number is stopped** and marked as uncertain. Staff see the words and hear the clip on the call. Nobody can lift a suppression, not even after a mistake: who may do that is the owner's decision, still open.
  - **Until a phone call has been read, no business here can dial that number.** If it can never be read, because its jobs failed for good, the number stays silent. If its words are deleted first, the number is suppressed.
  - A browser test call never suppresses anyone, because one of us is speaking. A withheld number cannot be suppressed. Both are shown on the call.
  - **Not covered:** a caller's own incoming call is unknown to us until Sarvam reports its end, or the reconciler finds it. Until then a queued call to them may ring. WhatsApp messages check suppressions when sent, but do not wait for a call to be read.
  - **Sarvam's DND list is not updated by us.** Its docs mention a DND API but do not describe one, and say only that the list applies to campaigns, which we do not use. Whoever starts a campaign in Sarvam's dashboard must add the numbers there by hand first.
- **C12. MUST** hand a call only to the number an owner set for that line, never to one a caller or a model names. It may not be a number the AI answers, because two agents would talk until the credits are gone. The number is encrypted, shown by its last 4 digits, and kept from the model by a setting in Sarvam (DEPLOYMENT, section 7). Sarvam receives it with every incoming call. The manager must know that the call may still be recorded.
- **C6. MUST NOT** automatically retry a call request whose outcome is unknown.
- **C7. MUST NOT** call purchased, scraped or public-directory numbers.
- **C8. MUST NOT** clone or imitate a real person's voice.
- **C9. MUST** keep `CALLS_ENABLED=false` by default. Development and tests use a fake client.
- **C11. MUST** keep outbound phone calling off (`OUTBOUND_NUMBER_DECLARED=false`) until we have written confirmation that the number is declared to its telecom provider for automated calls. TRAI's September 2026 amendment treats undeclared ones as spam. Until then, test outbound playbooks as browser calls.
- **C10. MUST NOT** use outbound playbooks for advertising. Existing customers who agreed to be called only. The owner confirms this at every launch.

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
- **A4. MUST** check object access on every request. Demo access requires `is_public_demo = true` on the parent record, including for clips and exports. Return 404, not 403. The demo without a login also needs the key of its private link.
- **A5. MUST** build demo responses from a separate allow-list model with no phone, contact name or full recording. Do not filter the owner's response. Phone numbers are hidden by the server; a **name spoken aloud is not**, so an owner must listen to a call and confirm it before it is marked public.

- **A6. MUST** give the voice agent its own token that can only look up products and read call context. It learns names, units, whether there is stock and the price that an owner entered, and never a count. It cannot create orders, change stock or approve.

### Several businesses on one deployment

- **A7. MUST** keep every business's data to itself in PostgreSQL, not only in the code. Every table except `businesses` has a `business_id` and a row-level security policy, enabled and forced. A test fails for a table without them.
- **A8. MUST** run every query as `anueron_app`, a role that has no login and is held to every policy. One hook in `app/core/tenancy.py` sets the role and the business at the start of each transaction, and both end with it. Without a business, a query fails.
- **A9. MUST** stop references across businesses. A foreign key check ignores policies, so each key to another table also compares `business_id`. An ID of another business answers exactly like one that does not exist.
- **A10. MUST** use `across_businesses` for the few questions asked before a business is known: whose session, email, invitation, call ticket, phone line, call or message this is, which business has work waiting, what all of them spent, and whether a phone call with a number still has to be read. Its role `anueron_lookup` reads only the columns listed in the migrations and writes nothing. A test holds the reviewed list.
- **A11. MUST** let a business reach people only after the operator allows it (section 10, B7).
- An opt-out counts for **every** business here. The person knows one voice on the phone, not our customers' list, so protecting them comes first. The others can see that a number is suppressed, not who asked or when. While someone's call is still being read, others who queued a call to them see only that it waits, or that an earlier call could not be read, not with whom. The cost: one business can stop calls by others to a number it knows. The audit log shows who did it.

**Limits of this:** the login in `DATABASE_URL` can take on each of these roles, so whoever can run SQL of their own as that login has passed every policy. We send none that a person or a model wrote. The login should not be a superuser. It must be a member of the three roles `WITH INHERIT FALSE`, and migration 0007 stops if it inherits them.

### Opening an account

- With `SIGN_UP_ENABLED=true`, anyone may open a business and becomes its owner. It is off by default. Otherwise an invitation is the only way in, and it leads into the inviter's business.
- **We send no email, so an address is not verified.** Someone can sign up with an address that is not theirs, and its real holder can then not use it. Never treat an address as proof of who someone is, and do not call it verified.
- An email belongs to one account on the whole deployment. Sign-up refuses one that is in use. That does tell a stranger the email has an account here: without email, success and refusal cannot look alike. The message says no more than that, and the limits in B1 and B4 slow down anyone who tries a list. An owner who invites such an address is not told; the holder of the link is.
- There is no way to delete a business yet.

### A forgotten password

- **A12. MUST** create a reset link only on the server's command line (`python -m app.cli reset-password EMAIL`). No route makes one, so an owner cannot take over the account of someone else, and a stranger cannot ask for one.
- **Whoever holds the link can open the account**, and we cannot verify an address. So the operator first makes sure who is asking, over a way to reach them that was known before, and gives the link only to that person.
- The link holds a random 256-bit token. Only its hash is saved. It works once and for 1 hour. A newer link, a changed password, a changed role or a deactivated account ends it. Used, replaced, expired and invented links all get the same answer.
- The token is in the address after `#`, which browsers send to no server, and the page removes it from the address and the history at once.
- Setting the password ends all sessions of that person and signs in the one who used the link. The rules for a new password are the usual ones. The audit log keeps both steps, without the email or the token.

| Action | Owner | Manager | Demo visitor |
|---|---|---|---|
| View results, quotes, clips, Excel | Yes | Yes | Demo records only, with demo consent |
| Approve or decline orders and stock changes | Yes | Yes | No |
| Say how far an order is | Yes | Yes | No |
| Say how an order left, make a bill | Yes | Yes | No |
| Name a caller | Yes | Yes | No |
| Add stock that arrived | Yes | Yes | No |
| Publish playbooks, launch calls, import data | Yes | No | No |
| Ask the consultant | Yes | Yes | Rate limited |
| Change one's own name and password (needs the current one) | Yes | Yes | No |
| Change the business name | Yes | No | No |
| Use the assistant | Yes | Yes, without owner's cards | No |
| View phone numbers | Last 4 digits | Last 4 digits | No |
| Play a full recording | Yes | No | No |

One exception for phone numbers: while an owner checks a file before importing it, the full number stands in the edit field of a row that they must correct. It comes from their own file and is not saved yet. Every other row shows the last 4 digits.

## 5. Approvals, orders and stock

- **O1. MUST** require an approval record for every order and every call-driven stock change, enforced by foreign keys.
- **O2. MUST** bind an approval to the exact version the manager saw. If anything changed, they review again.
- **O3. MUST** apply the order, stock change and queued messages in one transaction, safely repeatable.
- **O4. MUST** treat caller ID as a hint. It can be faked, so it never proves identity or skips approval.
- **O5. MUST** keep the original value, final value, user, time and reason for each decision. Audit and stock rows are never edited or deleted, except under a privacy deletion.
- **O6. MUST** validate playbooks against the schema. They cannot remove approval, call a URL, run code or hold credentials.
- **O7. MUST** record who added stock by hand. A person can only add this way, never lower it, and must have seen the current count. No model, caller or tool can use it.
- **O8. MUST** keep every step of an order with its user and time. Steps are never edited or deleted, move no stock and send nothing. No model, caller or tool can add one.

## 6. WhatsApp

- **N1. MUST** message only people who opted in to WhatsApp, and honour opt-outs.
  A person may also open their own WhatsApp from a bill, with the text ready. The app does not send it, does not know to whom, and cannot check consent: that person answers for it. The text goes to WhatsApp in a web address, so it never holds the name, number or address of a customer or driver.
- **N2. MUST** send only after an approval is saved, using approved templates and approved data. Models do not write or send messages.
- **N3. MUST** verify Meta's `X-Hub-Signature-256` over the raw body on incoming webhooks.
- **N4. MUST** treat replies as untrusted text. "Yes" on WhatsApp approves nothing.
- **N5. MUST** keep the access token on the server, limited to messaging permissions.

## 7. Input and output

- **I1. MUST** validate all input with Pydantic, reject unknown fields, and cap sizes: JSON 1 MB, CSV 1 MB and 500 rows, audio 50 MB and 15 minutes.
  - An uploaded Excel, CSV or PDF file is at most 2 MB, 500 rows, 50 columns and 20 pages. An Excel or PDF file may hold at most a million cells, blank ones between others included. Its content decides its type, never its name. The size, number and compression of an Excel file's parts are checked before it is opened.
  - Excel and PDF files are read in a separate process without our settings or keys, which is stopped after 15 seconds. Files with a password or macros are refused, and formulas are never run.
  - Reading a file saves nothing. A model may see column names and the shape of a few cells, never what they say, and may never suggest a consent column (C1).
- **I2. MUST** check audio by content, not extension. Store it under a generated name outside the web root.
- **I3. MUST** use parameterised queries only.
- **I4. MUST** neutralise Excel formula injection: write contact and CSV text as string cells, never formulas, and prefix values starting with `=`, `+`, `-`, `@`, tab or carriage return.
- **I5. MUST** render model and contact text as plain text. `dangerouslySetInnerHTML` is banned.
- **I6. MUST** make outbound requests only to configured Sarvam and WhatsApp hosts, plus the upload and download URLs its Batch API returns. Require HTTPS, and never fetch a URL from a webhook or upload.
- **I7. MUST** set CSP (`default-src 'self'`), HSTS, `nosniff`, `frame-ancestors 'none'` and `Referrer-Policy: same-origin`.

## 8. Sarvam webhooks

- **W1. MUST** generate a 256-bit random nonce per outbound call, store only its hash, and compare in constant time. Give it only to an HTTPS address of ours.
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

- **M7. MUST** give the assistant only read-only database connections. It may save its own messages and nothing else. A test runs every intent and compares all other tables.
- **M8. MUST** show what the assistant prepares as a card that a person presses. The card's button calls the normal route, which checks the role, the version and the record again. Cards that need an owner are never sent to a manager.
- **M9. MUST** keep text from calls, contacts, products and file rows out of the assistant's requests. The person sees it as plain text; the model gets a marker in its place. Column names are sent as untrusted data.

## 10. Abuse and cost

- **B1. MUST** limit login to 5 attempts per 15 minutes per IP.
  Trying reset links is limited to 10 attempts per 15 minutes per IP.
- **B2. MUST** limit the demo consultant to 10 questions per hour per IP, with a global daily spend cap. At the cap, show saved example answers.
- **B4. MUST** limit the assistant to 30 messages per 15 minutes and one at a time for each person, 30 seconds and 6 lookups per message.
- **B3. MUST** stop placing calls at the configured spend cap.
- **B4. MUST** limit each address to 3 new businesses a day. An IPv6 address counts as its whole /64 network. The count is in memory, so a restart clears it. Behind a proxy, the server must be told to trust its forwarded address, or everyone shares one limit.
- **B5. MUST** hold every paid request to three caps: per business (`BUSINESS_SPEND_CAP_PAISE`), per day in India over all of them (`DAILY_SPEND_CAP_PAISE`) and in total (`SPEND_CAP_PAISE`). The worst case is reserved first, one request at a time. The app does not start with sign-up open and one of the first two missing.
- **B6. MUST** limit the rows one business may add (`app/core/quotas.py`). Recordings need no limit of their own, because each belongs to a call that was paid for under B5.
- **B8. MUST** let a business that signed up by itself start one call, of at most 2 minutes. The server checks this under the spending lock, so two people cannot both start it. The app's role cannot change `businesses.plan`; only the command line can, and it leaves an audit event.
- **B7. MUST** keep a new business from reaching people. `businesses.may_reach_people` is false for whoever signs up. Until the operator changes it, the business has no phone line, its WhatsApp messages are only previews, and no phone call may be dialled. The app checks this, and database triggers refuse a phone line, a call in `dialing` and a message in `sending` whatever the app does. The app's role cannot change the switch. Only the command line can, and it leaves an audit event:

  ```
  python -m app.cli businesses
  python -m app.cli reach-people --business-id ID --allow      # or --no-allow
  ```

  Taking it back also stops an existing line and messages that still wait. Businesses made from the command line, and the one that existed before migration 0007, are allowed.

## 11. Data handling

- **D1. MUST** encrypt phone numbers in the application (AES-GCM) and use a keyed HMAC for lookup. The keys are separate and stored outside the database.
- **D2. MUST** use HTTPS everywhere. PostgreSQL is not exposed publicly.
- **D3. MUST NOT** log phone numbers, names, transcripts, audio, prompts, cookies or keys.
- **D4. MUST NOT** commit real recordings, transcripts, contacts or database dumps. Test fixtures are synthetic.
- **D5. MUST** serve evidence as short clips. Audio has no public URL.
- **D6. MUST** set Sarvam's retention before the first call, because its default is **indefinite**: 1 month for Voice Agents, 1 day for Model APIs. Keep public signed URLs off.
- **D7. MUST** treat a delivery address as personal data. It is never in logs, audit details, figures, grouped answers, downloads or WhatsApp templates, and the assistant does not write it into a chat. A demo visitor never sees a call in which one may have been said. It goes with the call: from the answer, the request, its edits and the decision.

| Data | Retention |
|---|---|
| Audio, transcripts, contacts, assistant messages | 45 days after the event, or on request |
| Consent and suppression records | While needed to honour them |
| Logs | 14 days |

A deletion request removes audio, transcript, answers, embeddings, contact, and assistant chats that name the person, point at their calls or repeat a free answer of twelve or more characters. A chat that only sums up what many said stays. Only the suppression hash stays. A phone call that was never read for an opt-out leaves one too (C5).

- An owner first sees what will go, as counts, and confirms exactly that. If anything changed meanwhile, or a call or message with the person is still in progress, nothing is deleted.
- Requests nobody has decided go too. Decisions, orders, their steps, how they left and their bills stay with their products, quantities, prices, dates, user and time. A bill reads the customer's name and address from the order, so they go from it too; its note stays, and the form says not to write about the customer there. The driver and supervisor are the business's own people and stay. The day an order was needed and the address go, because they are answers from the call. Whatever a person said or typed in them is cleared, including the reason for declining. Database triggers allow this only inside a deletion, and even then never a change to who decided what.
- The call's own row stays without its contact, because its cost counts towards the spend cap. It keeps Sarvam's interaction ID until it is 45 days old, so that Sarvam's list of calls cannot bring it back.
- **At Sarvam:** its API has no way to delete one recording or transcript (checked 25 Dec 2026). Its copy goes when the retention period set under D6 ends, so D6 must be set before the first call: Sarvam does not apply it to calls that already exist. A person who asks for deletion must be told this.
- `purge_expired` deletes everything in the table above that is too old. It is off until `PURGE_ENABLED=true`, runs hourly in the worker and logs counts only. Contacts of kind "owner" are the business itself, so they stay. A contact goes 45 days after the last call or message, or after it was added.

## 12. Supply chain and deployment

- **P1. MUST** commit lockfiles and install from them (`uv sync --locked`, `npm ci`, with install scripts off).
- **P2. MUST** run dependency audits in CI. A known exploitable high-severity issue blocks release.
- **P3. MUST** run containers as a non-root user, expose only ports 80 and 443, and use SSH keys only.
- **P4. SHOULD** pin GitHub Actions to commit SHAs and give CI tokens read-only permissions.
- **P6. MUST** mark every API answer `no-store`, and believe a visitor's address only from our own proxies. Someone in between could otherwise mix up people's data, or lock everyone out with a few wrong passwords.
- **P5. MUST NOT** expose `/docs`, debug mode or stack traces in production.

## 13. Release check

- [ ] `gitleaks` passes on the **full git history**
- [ ] No phone number, recording or real name in the repo
- [ ] In a private window: the demo opens with its private link and not without it; private routes, other records and full audio return 401 or 404
- [ ] The built frontend contains no key: search `dist/` for `sk_`, `EAA` and `SARVAM`
- [ ] Every contact has consent; every demo clip has separate demo consent
- [ ] Tests pass for prompt injection, formula injection, forged and duplicate webhooks, double approval, stale approval and simultaneous orders for the last item
- [ ] Kill switch tested; `CALLS_ENABLED=false` on the public deployment after the last call
- [ ] Sarvam retention set; public signed URLs off
- [ ] Spend caps active: total, daily and per business
- [ ] `DATABASE_URL` names a login that is not a superuser and inherits no `anueron_` role
- [ ] `python -m app.cli businesses` shows only businesses you know as "may reach people"

## 14. If something goes wrong

1. **Stop:** set `CALLS_ENABLED=false`; pause the inbound deployment in Sarvam, because it answers phone calls without us; take the demo offline if data is exposed, by emptying `DEMO_BUSINESS_ID` and restarting the API.
2. **Contain:** revoke keys and sessions.
3. **Assess:** what data, whose, and for how long.
4. **Tell** affected people promptly and honestly; check legal reporting duties.
5. **Fix** with a regression test, and write down what happened.

## Sources

[TRAI, 18 Sep 2026](https://www.trai.gov.in/sites/default/files/2026-09/PR_No119of2026.pdf) · [DPDP Rules timeline](https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months) · [Sarvam DND](https://docs.sarvam.ai/voice-agents/deploy/campaigns/dnd) · [Sarvam data retention](https://docs.sarvam.ai/api/platform/data-retention)
