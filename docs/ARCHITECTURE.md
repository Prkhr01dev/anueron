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
  A --> DB[(PostgreSQL)]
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
| Data | PostgreSQL 17, SQLAlchemy 2, Alembic | Transactions, queue and vectors in one place |
| Frontend | React, TypeScript, Vite, TanStack Query. Tailwind CSS and Base UI, with `clsx` and `tailwind-merge`, for components adapted from coss ui and BoardUI (both MIT, notices in `frontend/src/components/ui/LICENSES.txt`): keyboard, focus and state handling that we do not have to write | Static build |
| Hosting | Docker Compose + Caddy on one VM ([DEPLOYMENT.md](DEPLOYMENT.md)) | HTTPS for webhooks, simple rollback |

## 3. External services

| Need | Service |
|---|---|
| Conversation | Sarvam Voice Agents: inbound deployment, instant outbound, browser SDK |
| Transcript | `saaras:v4` Batch API with word timestamps |
| Drafting, extraction, consultant | `sarvam-105b-conversations` with JSON schema and tools |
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

- **Field types:** `text`, `number`, `choice`, `date`, `line_items`, `address`. An address is personal data (SECURITY D7). `create_order` takes the first address question of its playbook along by itself; if the answer is unclear, the order needs a person, who sets it or leaves it empty.
- **An address, from the call to the order:** the question comes late and once (`prompts/address.v2.md`). `evidence/checks.py` accepts only words that name a place, so "same as last time" goes to a person. The proposal keeps it as the optional `address` beside `items`, the approval freezes it, and the order page reads it from there and plays the words behind it. No table holds it a second time.
- **Actions** come from a registry in code. Each has an input schema, a preview and an executor. Version 1 has `create_order`, `adjust_stock`, `log_feedback` and `request_callback`.
- **Approval:** `create_order` and `adjust_stock` always need approval. A playbook cannot switch this off; validation rejects it. Logging feedback changes nothing outside the call record, so it needs none.
- **Versions:** publishing freezes a version. Each call stores the version it used, so old results stay explainable.
- **No code:** playbooks cannot contain expressions, templates that execute, URLs or credentials.

**Drafting:** in the assistant (section 7.1), `sarvam-105b-conversations` turns a description into a simpler shape, and `playbooks/drafting.py` converts it to this schema. Code writes the key, the business's name, the approver and the message template. The model may ask for the owner's approval but never take it away. An invalid draft goes back once with the reasons; after that the person is told what was wrong. Only an owner can save or publish.

**One generic voice agent** serves every playbook. Its instructions, opening line and questions arrive as agent variables: at launch for outbound and browser calls, or from an `on_start` hook for inbound. The number dialled selects the inbound playbook.

**The hook runs for browser calls too**, found on 29 Dec in Sarvam's trace of a call, although its docs do not say so. Its answer replaces the variables in our start message, so browser calls spoke for the business that owns the only phone line and offered its goods. The hook should send Sarvam's **User Identifier** as `user_identifier`: for a browser call that is our own call ID, so the match is exact. For a phone call it is the caller's number, which we neither store nor log. Until the hook sends it, browser calls start one at a time (`calls/starting.py`) and the hook gets the briefing of the one that is starting, whatever number it names: asking only for a missing number did not work, because Sarvam sends the phone line's number for browser calls too (seen in our log on 29 Dec). A phone call that begins in that moment, 8 seconds at most, would then get that briefing. This is held in memory, so the API must stay one process.

**Handing a call to a person (FR-17):** the owner sets a manager's number for each phone line. `on_start` sends it as `manager_phone`, and Sarvam's own call transfer rings it when the caller asks for a person or another `hand_over_when` case comes up. After that the agent is off the call: Sarvam documents no call with all three. `hand_over_how` tells the agent whether it may transfer or must promise a call back, so a line without a number, and every browser call, works as before. Our record and evidence end where the agent stopped. Sarvam's webhook does not say whether the manager answered, so the reconciler reads it from the list of calls and saves it as `calls.manager_answered`, up to about 15 minutes later. **Not tried on a real call yet** (section 14, row 15).

**How it talks:** the AI and recording notice is a fixed line in `playbooks/disclosure.py`. The agent calls itself Shubh and speaks as a man, like its voice in Sarvam's dashboard. Someone we call hears everything at once and is asked whether now is a good time. Someone who calls us hears only "हेलो! मैं शुभ।" and answers; the notice and the playbook's opening are then the agent's first reply, which `prompts/first_reply.v1.md` puts in front of `goal` (SECURITY C4). A playbook for both directions follows who called. A greeting at the start of a playbook's own opening is left out, because the notice has just greeted. The agent's instructions are `prompts/voice_agent.v5.md`. They and the voice take effect only through a new agent version in Sarvam (DEPLOYMENT, section 7). `prompts/call_manners.v5.md`, or `call_manners_english.v4.md` when the opening is English, is sent with every call at the end of `questions`, so a release changes it: how to answer before asking anything, to ask once for the name, the shop and the owner, and to say everything once at the end. **Every variable stays within 3,900 characters** (`MAX_VARIABLE` in `calls/messages.py`), because Sarvam cut a longer one (section 14): long questions of a playbook are shortened, and the last rules on talking are left out if they do not fit. `prompts/amounts.v1.md` goes with every question about goods. A name given that way is heard and transcribed but is no answer of the playbook.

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

**Planning.** An owner picks a published playbook, an audience (everyone, a filter or chosen people) and an optional message. The preview lists who will be called, who is left out and why, the first words each person hears, and the highest cost (3 minutes for everyone). Preview and launch use one function. Launching sends back a digest of the version, the message, the eligible people and whether phones are dialled. If any of them changed, nothing is launched.

**Launching** freezes the people, version, message and way of calling in one transaction, and reserves the highest cost of every phone call. The database lets a run call only its own people, and gives one person at most one open call across all runs. A run launched while phone calling is off stays a browser run: turning phones on later never starts it dialling. While the kill switch stops all calls, nothing can be launched.

**The message** (one plain line, at most 300 characters) is only ever part of the spoken first words: AI and recording notice, the playbook's opening, message, permission to go on. It is not in the agent's instructions or variables, so it cannot change its rules.

**The gate** is one pure function that the worker calls just before dialling: run not stopped, suppression, consent, not reached yet, at most 2 attempts, kill switch, telecom declaration, number set up, budget, and no earlier phone call with this number that could not be read. A refusal cancels the call and records why. Before 10 AM, from 7 PM, while 5 calls are being dialled, or while an earlier call with this number, in any business, is going on or being read, the call waits and keeps its place. The worker commits the `dialing` state **before** sending the request.

**The request is never retried automatically.** After a timeout we cannot know whether the phone rang, so the call becomes `dial_unknown` until a webhook or the reconciler resolves it. The reconciler looks for it in Sarvam's list of attempts by attempt ID, or by number and time, and gives up after a day. Until then nobody can call that person again. Nothing makes a second phone attempt by itself.

**Stopping** a run cancels every call that is not dialled yet. A call that is going on ends by itself. A manager may stop what only an owner may launch.

### 5.3 Browser calls

Sarvam's web SDK accepts a `baseUrl` and an empty `apiKey`, so our server can act as a proxy and add the key. The proxy allows only the paths the SDK needs, for one configured agent, with a signed-in session, a time limit and a spend cap.

While phones are not dialled, a tester plays the people of a run here. The call belongs to the run and the person, and the same rules hold, except the calling hours: nobody's phone rings. A call that never connected does not count as an attempt.

### 5.4 Stock during a call

When a call starts, `app/commerce/briefing.py` adds the products and whether each is in stock to the agent's `goal`, if the playbook takes orders. So the agent can say at once that something is not in stock and that we will call when it is back. It never gets the count. The list comes right after the job, with the unit, the price in digits and in Hindi words, and up to three other names of each product, and does not change during the call. If it does not fit, other names are left out first and then products, some of those in stock and some of those not; about 23 products with names of 25 characters fit. As soon as anything is left out, the agent is told so, and says of a thing it does not see that the manager will check, never that we do not have it. It is read when each call starts, for browser calls, phone calls and calls people make to us alike. If it cannot be read, the call goes on as if nothing had been imported: the agent says that it does not know. If the whole answer to `on_start` fails, no list arrives at all; `voice_agent.v5` then still says that only what the job names is sold. The order is still checked against the real stock at approval.

**What is not sold.** The code decides which rule the agent gets, because it knows whether the list is whole:

| The list | What the agent says about something that is not in it |
|---|---|
| Whole | We do not keep that. It names the closest one or two things that are sold, and leaves it out of the order |
| Cut at 100 | The manager will check. For what is out of stock, the manager also tells when it is back: with our promise to call, the agent gave it for unknown things too |
| Empty, or unreadable | It does not know what is sold, names nothing, and the manager will check |

After the call such a thing is still written down (`extract_values.v4`). If the catalogue has no match, the value gets the reason `no_match` and is **no line** of the proposal, so nobody can approve it. The proposal carries a warning and waits for a person even if every other line is verified, because the name may be one that we do not know for something we do sell. The Approvals page shows it apart, with the words and the clip, before and after the decision. If nothing else was asked for, the proposal has no lines and can be declined, or a product can be added.

**What was taken off.** The transcript can mishear the very word: in a real call "चीनी नहीं चाहिए" was written with another word, the agent said "चीनी हटा दी", and the item stayed. So code leaves an item out when the agent says that it took it off, the contact agrees in the next line and nobody names it again. If any of that is missing, the item stays and gets the reason `changed_later`, so a person decides. "वह हटा दिया", without the name, is not noticed.

**Names.** `core/words.py` treats one and several as the same word, in English and Hindi: "shawls" finds "Wool shawl", and "कटोरियाँ" finds "कटोरी". An exact name wins, and two products that fit stay a choice for a person. A name in another script than the list, such as "स्टील कटोरी" for "Steel katori", needs two things: `extract_values` gets the names of up to 200 products and may point at one, **and** the consonants of every spoken word must agree with it. Either alone would be a guess: "पेपर" sounds like "pepper" too. Otherwise a person picks the product, as before. The lookup during a call uses only the names.

**Prices.** `products.price_paise` is for one unit, in whole paise, and empty until an owner says it, on import or in the product's panel. A change names the price that the person saw, so the later of two is refused, and the audit log keeps both amounts. The agent says a price only when asked and only from the list. It names no other price, gives no discount and works out no total: the manager does. Nothing about a price is saved with an order.

**Units.** `core/units.py` knows the common ones in Hindi, Hinglish and English. Only what is true for every product is converted: a dozen to 12 pieces, a kilo to 1,000 grams, a litre to 1,000 ml. The value keeps what was said, "2 dozen", with the `factor` 12, and the proposal gets 24. For any other pair, such as packets of a thing sold by the piece, the amount stays open until a person sets it. If no unit was said, a product sold by the piece is counted in pieces: "10 shirts" means ten pieces. For any other product a missing unit goes to a person, and so does a bare count if the call has a sign of another unit, such as "how many packets?" before it or "10 packets" elsewhere, or gives a range such as "10 or 12". Orders hold whole numbers only, so "two and a half metres" stays 2.5 and goes to a person; it is never rounded.

**Live lookup.** The agent has one tool: `POST /api/v1/voice/products/lookup`. It uses its own bearer token, stored in Sarvam's Secrets, and returns matching names, units, the price the owner entered and whether stock is available. It cannot see customers, and cannot write. It answers within 1 second or the agent says the manager will check.

Nobody is signed in, so the tool must say whose products it means. We set the agent variable `business` when a call starts, in the browser's start message and in the answer to `on_start`. The tool sends it back as `business` in its body, and an unknown one gets 404. Sarvam fills it in, so switch off sending it to the model. Without it, the lookup works only while the deployment has a single business. A caller cannot name another one, because the model never sees the variable. **Not yet done in Sarvam's dashboard, and not yet tried on a real call.**

### 5.5 Webhooks

- **Inbound:** use a stored webhook configuration, so deliveries carry an HMAC signature. We verify it over the timestamp and raw body. The call record is created when the call ends.
- **Outbound:** instant calls accept only a URL and metadata, with no documented signature. We verify our per-call nonce. Sarvam sends it back to our address, so phone calls need an HTTPS `APP_ORIGIN`. The first outcome counts; later ones change nothing.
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

**"Do not call me again"** is looked for in every transcript by a job of its own, `find_opt_out`, so a playbook cannot forget it and a failed extraction does not hide it. Its answer and the suppression are one commit (SECURITY C5).

**What a caller calls themselves** is found by `find_name`, for calls whose contact has no saved name. The model points at a line and copies the name; the code keeps it only if the caller said it there, word for word. It is a claim, so it never changes the contact and is always shown with the line it came from: "Ramesh, Gupta Store (number ending 0177)". It is deleted with the transcript.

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

**After approval** an order is `to_prepare`, `ready` or `handed_over`. A person sets it with `POST /orders/{id}/steps`, which adds a row to `order_steps`; the order and its lines never change.

- An order without a step is to prepare. The last step counts, and any stage may follow any other, so a wrong step is undone by a new one.
- The body has the number of steps that the person saw. An outdated page gets a 409, and asking for the current stage changes nothing.
- No stock moves and no message is sent. Cancelling is not a stage: it would have to give stock back.
- The day an order is needed is not stored with it. It is read from the call: the verified answer to a `date` question whose key ends in `_by`, or to the only `date` question. A date that an action takes, such as `callback_on`, is that action's own.
- An order is late, or due today, by that day in India, until it is handed over. If the call is deleted, the day goes with it.

**How it left.** `handed_over` is accepted only with `dispatch`: by vehicle, or collected. Both rows are saved in one transaction, and `PUT /orders/{id}/dispatch` adds a correction. The last row counts. If a colleague was first with other details, the second person gets a 409, never a silent "saved".

**Bills.** `POST /orders/{id}/bills` takes a price for each product of the order, a delivery charge and a discount. The server works out every sum in whole paise.

- Numbers follow each other without a gap within a business and a financial year (April to March): an advisory lock covers finding the last one, and rows never go.
- A bill never changes. A corrected one is a new row; the last bill of an order counts and earlier ones are shown as replaced.
- It keeps the prices and the seller's name and details of that day. The customer's name and address are read from the order, so a deletion clears them.
- The PDF comes from the browser's own print, which sets Hindi correctly without another library.
- No GST is worked out, because a tax invoice needs codes, rates and a place of supply that nobody has given.

**Stock is a ledger.** Each change is a new row in `stock_movements`; nothing is overwritten. Corrections are new movements. `products.available` is a running total with a database rule that keeps it at or above zero.

**Stock that arrived** is added by a person with `POST /products/{id}/stock`. The movement names that person instead of an approval, and can only add. The body has the count the person saw, so a second click or an outdated page changes nothing.

**Who waits for it.** `GET /products/{id}/waiting` lists the open requests for a product, and says who agreed to AI calls. From there an owner opens Call people with those people and a sentence about the product filled in. Nobody is called until the owner launches, and the usual checks apply (M3).

**Before the decision,** `GET /proposals/{id}` says what approval would do now: `preview` has the stock before and after, and `planned_messages` has whom the call's playbook would tell. Both come from the code that approval runs.

**Telling the manager.** While the app is open, a bell on every screen reads the newest open requests every 15 seconds and shows a new one as a toast, and as a device alert without names or products if the person turned that on. This only reads: nothing is sent or approved, what was seen is kept in the browser as IDs, and nothing arrives once the app is closed.

**WhatsApp messages** are sent by the worker after commit. The Cloud API has no general idempotency guarantee we rely on, so an unclear timeout is marked `unknown` for a person to check, not resent. Messages use fixed templates filled with approved data. No model writes them.

## 7. Business consultant

**Figures come from SQL. Quotes come from retrieval. The model never writes a number.**

| Tool | Input | Returns |
|---|---|---|
| `query_metric` | Metric, aggregate, optional group and filters, from fixed lists | Value, sample size, excluded count, source IDs |
| `search_quotes` | Text and optional filters | Up to 8 exchanges with utterance IDs |

Metrics come from orders, stock and the numeric or choice fields of published playbooks, so a new playbook becomes queryable without code. The server builds parameterised SQL.

**Search by meaning.** After the transcript, the `embed` job cuts the call into exchanges (what the agent said, then the reply) and saves one vector for each. `app/quotes/service.py` has the one function that searches: `search_quotes(sessions, models, query, role, for_model=...)`. The server sets `role`; `for_model=True` hides phone numbers. `GET /quotes` gives staff the same search. The Sarvam SDK has no method for embeddings yet, so a small HTTP request is used.

Vectors are plain `real[]` and are compared one by one, so any PostgreSQL works without pgvector. This is exact, but its time grows with the number of exchanges: 10,000 took 0.5 s on a laptop, so only the newest 10,000 that fit the filters are compared. Past that, convert the column with `ALTER COLUMN embedding TYPE vector(768) USING embedding::vector(768)` and add an index; no call needs to be paid for again.

Answers contain placeholders such as `{{r1.value}}`. The server rejects unknown references or digits outside placeholders, then fills in values. After one failed repair it shows the raw table. Limits: 6 tool calls and 30 seconds.

### Dashboard

`GET /analytics/*` counts saved records for at most 92 days in India time. No model takes part, and findings come from the same metric code as the summary.

- Each number links to a list that uses the same condition, so both show the same count. `/calls`, `/proposals`, `/orders`, `/products` and `/contacts` take these filters.
- The steps of a call count calls, not requests. A call whose request still waits is not counted as lost.
- Products are ranked by orders, since quantities in different units cannot be added.
- Days of stock left use the orders of the chosen days, or the days since the first order if fewer. They need orders on three days. What runs out soon is about now, so it always uses the last 7 days.
- A decision and an order count on the day they were made, whenever the call was. Approvals and the dashboard therefore show the same numbers for the same days. Values and the steps of a call count on the day of the call.
- Somebody has gone quiet when they ordered nothing in the chosen days, and it has been longer than their usual gap. That needs orders on two days.
- Fewer than 20 incoming calls give no pattern by hour.

### Daily summary

`GET /summary` builds the owner's **Today** view from saved records. It uses the same metric code as the consultant, so the two can never show different figures.

| Part | Source |
|---|---|
| Call counts | `calls`, grouped by state |
| Findings | Numeric and choice fields: SQL over `verified` values, with sample size and excluded count |
| Themes in open answers | `sarvam-105b-conversations` groups the replies and returns their IDs; **the server counts them** |
| Waiting | Proposals not yet decided, values needing review, failed messages |

- "Today" means the calendar day in IST. A call belongs to the day it started.
- Call counts are mutually exclusive: completed, ended early, not reached, still processing. They always add up to the calls attempted.
- While calls are processing, the summary is labelled **"So far"**. It becomes **"Final"** when none remain. A later correction updates it and shows the time.
- Fewer than five answers are shown individually, without an average.

**Themes.** When a call's answers have been checked, `verify` asks for the open answers of that playbook and day to be grouped, once at least five are verified. The `group_answers` job sends the newest 100, without phone numbers and under short IDs. A reply that names an unknown answer, puts one in two themes or writes a digit is refused as a whole. The grouping's ID stands for exactly these answers, this prompt and this model, so the same work is never paid for twice. The summary only reads what is saved: a failed or paused job leaves the themes out and never keeps a day "So far". Labels are the model's words, so when a person is deleted, the groupings that held an answer of theirs are deleted too.

### 7.1 The assistant

The assistant is a chat that covers the whole app. **It answers from saved records and prepares cards. A person presses the button, and the normal route checks everything again.** It is a fixed pipeline, not an agent loop:

1. **Read** what the turn needs: the last six messages, playbooks, live runs, contact totals.
2. **Choose:** `sarvam-105b-conversations` picks one intent from a fixed list and fills a strict shape. Code checks it, with one repair.
3. **Act on the choice**, by its kind:
   - a question runs up to 6 read-only lookups, then a second request words the answer;
   - a playbook request goes to drafting (section 4);
   - every other intent becomes a card in `assistant/plans.py`, without a model.
4. **Save** the message and its reply together. After any error nothing is saved, so the page keeps the text.

| Rule | How it is kept |
|---|---|
| It changes nothing | The pipeline has only connections on which PostgreSQL refuses writes (`postgresql_readonly`). The one table it fills is `assistant_messages`, plus `usage_events` for the cost |
| The model never names a record | It gets short references (`b1` for a playbook, `c1` for a run) and people's names as typed. Code finds the records |
| It never picks for the person | If a name or a playbook could mean two things, code asks and offers the choices. The model's own pick of a playbook does not count unless the person's words or the last card point to it |
| No invented figure | Section 7's placeholders. A number in digits or words outside one is refused, and so is "I have sent it". After a failed repair the plain figures are shown |
| The period is always right | Code adds a last line that names the records, the days and "Simulated respondents" |
| Missing data | If no lookup finds anything, code answers "I don't have that" without a second request |
| Untrusted text stays out | Contacts' and products' names, requests, quotes and comments are shown to the person, but the model gets only "text held back" in their place. From a file it sees the kind, the row count and the column names, marked as untrusted |

**Names:** a name that the person types does reach the model, because it must understand "only Asha Stores". Names from the database do not. Phone numbers never do: they become `[P1]`, are sealed with the contacts' key in the message row, and are put back by code.

**Fixed wording:** refusals, questions about choices, and "this is prepared, nothing has happened yet" are written in code in Hindi, Hinglish and English (`assistant/wording.py`).

**Limits:** 30 seconds and 6 lookups per message, 30 messages per 15 minutes for each person, one message at a time, and the spend cap. The one-at-a-time rule and the message limit are held in memory, so they assume one API process.

**What this cannot catch:** a sentence without a number can still be wrong, such as "most calls were completed". The figures under it come from code. `backend/tests/data/assistant_questions.json` holds 53 fixed questions in three languages for measuring the first step. Measured on 26 Dec 2026 with the real model: 46 of 50 intents right on the questions we improve on, and 18 of 20 on separate ones (`assistant_questions_held_out.json`), where one of the two misses was a fault of the test script. No forbidden request was accepted in either list. These were measured with `assistant_choose.v2`; section 14 has v3. The model is asked at temperature 0, but answers still differ a little between runs.

## 8. Data model

Every table also has a `business_id`, filled in by the database, and a policy that hides other businesses' rows (SECURITY A7 to A10). `BUSINESS` is left out of the diagram, because it owns everything in it.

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
| `businesses` | name (its owner can change it), `may_reach_people` and `plan` (only the operator can set them). `free` has 3 calls (FR-26) |
| `users`, `invitations`, `sessions` | optional name of a person, shown to the team; email unique over all businesses; hashes of passwords and tokens |
| `password_resets` | user unique, hash of the token, expires_at; deleted once used or replaced |
| `playbooks` | key unique per business, name |
| `playbook_versions` | playbook, version, `spec` JSON, published_at; immutable once published |
| `contacts` | kind, name, language, `phone_encrypted`, `phone_hash` unique per business |
| `calls.opt_out` | `none`, `unsure` or `asked`; empty until the call was read for it, and the gate waits for that |
| `opt_out_lines` | the lines in which someone asked not to be called again, and the quote; deleted with the transcript |
| `consents`, `suppressions` | purpose, method, time; suppression applies to every playbook of every business |
| `runs` | playbook version, launched_by, source (phone or browser), message, stopped_at; fixed once launched, except one stop |
| `run_people` | run, contact; unique together. Only these can be called in the run |
| `calls` | direction, source, state, playbook version, interaction_id unique, cost_paise; in a run also contact, attempt (1 or 2) and why it was never made. One open call per contact |
| `calls.erased_at` | when the words of a call were deleted; the row stays for its cost and its decisions |
| `utterances` | call, seq, speaker, text, start_ms, end_ms |
| `field_values` | call, field key, item index, status, review_reason, typed value, prism_score, model, prompt_version |
| `value_evidence` | field value, utterance, exact quote |
| `products` | name unique per business, aliases, unit, `price_paise` for one unit or empty, `available` with `CHECK (available >= 0)` |
| `proposals` | call, action, payload, version, status, warnings; unique (call, action) |
| `approvals` | proposal unique, decision, user, original and final payload, reason |
| `orders`, `order_lines` | approval unique; product, quantity, unit |
| `order_steps` | order, number (unique per order), stage, user; append-only |
| `dispatches` | order, number (unique per order), way, vehicle, its number, driver, supervisor, user; append-only |
| `bills`, `bill_lines` | order, year and number (unique per business), seller's details, delivery, discount, note, user; price for one unit of each order line; append-only |
| `stock_movements` | product, change, reason, approval; append-only |
| `notifications` | approval, recipient, template, language, approved text, status, reason; unique (approval, recipient, template); never queued again once sent or ended |
| `assistant_messages` | user, text, file summary, reply, cards JSON, prompt versions; phone numbers sealed in their own columns; `chat_id`; a chat is its messages, and the person can open, continue or delete each one |
| `phone_lines` | number we own (hash and last 4 digits), playbook that answers it, and the manager who takes a call on request (encrypted number, hash, last 4 digits) |
| `answer_groupings`, `themes`, `grouped_answers` | playbook, question, day, model, prompt_version; a label without digits; each answer once per grouping, in one theme or none |
| `exchanges` | call, first and last line of a question and its reply, `embedding real[768]`, model; no copy of the words |
| `jobs`, `webhook_events`, `usage_events`, `audit_events` | Operations |

`orders`, and any stock movement caused by a call, require an `approval_id`. This makes "no change without approval" a foreign key, not a convention. Opening stock from an import, and stock added by hand, are recorded separately with that user.

**A new table:** let its model use `Entity` (or `BusinessOwned`), and call `give_to_business(table, {column: target})` from `migrations/tenancy.py` after creating it. That adds the column, the policy and the keys. If something must be found before a business is known, add `allow_lookup` with only the columns needed. A test fails until both are right.

**Changing rows in a migration:** the policies also hold for the login that owns the tables, so it sees no rows. Turn `FORCE ROW LEVEL SECURITY` off for the table first and on again afterwards.

**The login:** migration 0007 creates the roles `anueron_app`, `anueron_lookup` and `anueron_operator`, which belong to the whole server. That needs PostgreSQL 16 or newer and a login with `CREATEROLE`. Otherwise an administrator runs this first:

```sql
CREATE ROLE anueron_app NOLOGIN; CREATE ROLE anueron_lookup NOLOGIN; CREATE ROLE anueron_operator NOLOGIN;
GRANT anueron_app, anueron_lookup, anueron_operator TO <login> WITH INHERIT FALSE, SET TRUE;
```

Conventions: UUIDv7 keys, UTC timestamps, money in paise, audio offsets in milliseconds, whole-number quantities in the product's base unit.

## 9. API

All under `/api/v1`. Errors share one shape: `{"error": {"code", "message", "request_id"}}`.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /health` | Public | 200 only if the database answers within 3 seconds and has exactly this code's migrations; otherwise 503. The reason is only in the log |
| `POST /session` | Public, limited | Login |
| `PUT /session/profile` | Owner, manager | One's own name |
| `PUT /business` | Owner | The business name in the app. Playbooks keep the name they say in calls |
| `GET /plan` | Staff | Free or full, how long a call may last, and how many free calls are left |
| `GET /contact` | Public | The address for paid plans (`CONTACT_EMAIL`), or none. The only answer that pages of other sites may read, because the landing page shows it |
| `GET /sign-up/business` | Public | Whether anyone may open a business |
| `POST /sign-up/business` | Public, limited | Opens a business with its first owner, and signs them in |
| `POST /sign-up` | Invitation link | Joins the inviter's business |
| `POST /password-reset` | Reset link, limited | Sets a forgotten password. The link comes only from the command line |
| `GET /assistant/chats`, `DELETE /assistant/chats/{id}` | Owner, manager | The person's own chats, the one used last first |
| `GET` · `POST /assistant/messages` | Owner, manager | Read one chat. Ask about the business, in that chat or in a new one, or have a card prepared. Drafts playbooks. A manager gets no card that needs an owner |
| `POST /playbooks/{id}/publish` | Owner | Freeze a version |
| `POST /files/read?kind=` | Owner | What an Excel, CSV or PDF file seems to hold. Saves nothing |
| `POST /contacts/import/rows` · `/products/import/rows` | Owner | Rows a person has checked; `dry_run` saves nothing |
| `POST /contacts/import` · `/products/import` | Owner | CSV |
| `POST /products/{id}/stock` | Owner, manager | Add stock that arrived |
| `GET /products/{id}/waiting` | Owner, manager | Open requests for a product |
| `POST /runs/preview` · `/runs` | Owner | Review, then launch exactly what was seen |
| `GET /runs` · `/runs/{id}` · `/runs/{id}/people` | Owner, manager | Progress and people |
| `POST /runs/{id}/stop` | Owner, manager | Call nobody else |
| `GET` · `POST /browser-calls` · `/sarvam-proxy/*` | Owner, manager | Whether calls can start now. Test a playbook, or call a person of a run, in the browser |
| `POST /voice/products/lookup` · `/voice/on-start` | Voice agent token | Read-only call context |
| `GET` · `PUT` · `DELETE /phone-lines` | Owner | Which playbook answers which number |
| `PUT /phone-lines/{id}/manager` | Owner | Whose phone rings when a caller asks for a person |
| `PUT /phone-lines/{id}/playbook` | Owner | Another playbook for the same number |
| `POST /webhooks/sarvam/calls` · `/webhooks/whatsapp` | Signature | Events |
| `POST /webhooks/sarvam/outbound-calls` | Per-call nonce | How a dialled call ended |
| `GET /webhooks/whatsapp` | Verify token | Meta's one-time check of our address |
| `GET` · `POST /contacts/{id}/erasure` | Owner | See what a deletion removes, then delete a person |
| `GET /proposals` | Manager, demo | Inbox |
| `GET /proposals/open` | Manager | How many wait, are ready, need review, or were decided in the last 7 days |
| `GET /proposals/days` | Manager | Requests on each day, with the list's filters |
| `POST /proposals/{id}/approve` · `/decline` | Manager | Needs the version seen |
| `GET /values/{id}/evidence` · `/clip` | Owner, manager, demo | Quote and short clip |
| `GET /contacts/{id}/opt-outs` · `/calls/{id}/opt-out/clip` | Owner, manager | Where someone asked not to be called again, and the clip |
| `GET /orders` · `/products` · `/results` | Owner, manager, demo | Lists |
| `GET /orders/open` | Owner, manager | How many are to prepare, ready, late or due today |
| `POST /orders/{id}/steps` | Owner, manager | How far the order is; needs the number of steps seen |
| `PUT /orders/{id}/dispatch` · `GET /orders/dispatch-suggestions` | Owner, manager | Correct how it left; what was typed lately |
| `POST /orders/{id}/bills` · `GET /bills/{id}` · `GET /bills/last-seller` | Owner, manager | Make and read a bill; the business's details from the last one |
| `PUT /contacts/{id}/name` | Owner, manager | What staff call this person; needs the name seen |
| `GET /calls/export.xlsx` · `/contacts/export.xlsx` · `/results/export.xlsx` | Owner, manager | Excel, with the list's filters or repeated `id`. Demo visitors get it with FR-14 |
| `GET /summary?date=&playbook=` | Owner, manager, demo | Daily counts, findings and open items |
| `GET /calls/{id}/public-demo` · `PUT` · `DELETE` | Owner | Whether a call is in the public demo, or why it cannot be; share it, or take it back |
| `POST /demo/visit` | Holder of the private link, limited | Trades the key for a cookie that only the demo reads |
| `GET /demo/calls` · `/demo/calls/{id}` · `/demo/values/{id}/clip` | Holder of the private link, limited | Sample calls without a login |
| `GET /quotes?q=` | Owner, manager | What people said about something, by meaning |
| `GET /analytics?from=&to=&playbook=&direction=` | Owner, manager | How calls went, by day and by hour, next to the period before |
| `GET /analytics/attention` | Owner, manager | What waits for a person now |
| `GET /analytics/products` · `/findings` · `/people` | Owner, manager | What was ordered and answered, and who to talk to |
| `GET /analytics/quality` | Owner, manager | Checked and corrected answers. Cost for the owner only |
| `GET /accuracy` | Owner, manager | What was measured about the product itself, with every error. The same for every business |

**Pages.** A list answers with up to `limit` rows (100 at most), newest first, and `next_before`, the ID to continue from, so rows that come or go meanwhile are never skipped or repeated. The screens show 10, 25 or 50 rows, remember the cursor of each page to go back, and drop a selection when the page or a filter changes: nobody acts on rows that are not on the screen.

**Demo.** Off until `DEMO_BUSINESS_ID` and `DEMO_KEY` are set. It opens without a login, but only from the private link `/demo#token=DEMO_KEY` that the owner hands out: a fragment never reaches a server or its logs. The key is traded for a cookie, and a new key ends every old link. Whoever has the link can pass it on. The demo only reads what is saved, so visitors spend no Sarvam credits. Every route reads through `demo_session` in `app/demo/access.py`: it counts the request against the address, opens a transaction in which PostgreSQL refuses changes, and is the one place to choose the business once businesses are separate. A call appears only when it is finished, marked `is_public_demo`, and its contact has a `public_demo` consent that was not withdrawn; anything else is 404. Our own testers' browser calls have no contact, so they never appear here. An owner shares a call from its page, after confirming that they heard all of it and saying when and how the person agreed. When the last shared call of a person is taken back, the agreement ends too, so a later one needs their word again. The responses are models of their own, without times, costs, contacts, transcripts or the content of a request. A clip in which a phone number is spoken is not played.

## 10. Background jobs

Jobs live in PostgreSQL, claimed with `FOR UPDATE SKIP LOCKED` and a lease. A job is created in the same transaction as the change that needs it.

One worker process runs up to `WORKER_JOBS` jobs at once (4 by default), and several processes may run. Money is reserved and phones are dialled under a database lock, so the spend caps and the one phone line hold for all of them together. Each time a slot is free, the worker finds out which businesses have a due job, picks one of them at random and runs its oldest job inside that business. A long queue in one therefore does not hold up the others. When credits run out, the paid jobs of that business wait; each other business finds out with its own next request.

When a release stops the worker, it takes no new job and gives those that run 25 seconds to finish. A job cut off after that runs again when its lease ends. A job of a kind that this release does not know, as after a rollback, waits until a release that knows it is back.

| Job | Retries |
|---|---|
| `place_call` | **0**; waiting for calling hours or a free line is not an attempt |
| `fetch_recording` | 6; the recording may arrive after the webhook |
| `transcribe`, `extract`, `verify`, `embed` | 4; each replaces its earlier output. A failed `embed` only leaves a call out of the search |
| `find_name` | 4; read once. If it fails, the number is shown |
| `find_opt_out` | 8, over about two hours; read once, never again. If it fails, the person is not dialled |
| `group_answers` | 4; skipped once later answers have replaced it |
| `send_whatsapp` | 4, only after a definite temporary rejection |
| `reconcile_calls`, `purge_expired` | Scheduled; the second is off by default |

## 11. Failure handling

| Failure | Behaviour |
|---|---|
| Sarvam 429, 500, 502, 503 | Backoff with jitter, 1 s to 60 s; honour `Retry-After` |
| Sarvam 402, or a spending limit is reached | Paid jobs of that business wait 15 minutes at a time and keep their attempts. The page of each call that waits, and the daily summary, say why and that it goes on by itself |
| Truncated model output | Failure; retry once with a higher limit |
| Prism unavailable | Values stay `needs_review`; the check is never skipped |
| Lookup tool fails mid-call | Agent notes the request and says the manager will check |
| Stock changed since the call | Approval stops and shows current availability |
| WhatsApp fails | Order stays valid; failure is visible in the inbox |
| No WhatsApp consent, or contact suppressed | Not sent; the reason is shown |
| A call cannot be read for an opt-out | Shown on the call; nobody here can dial that number (SECURITY C5) |
| Webhook lost, worker dies | Reconciler, or lease expiry, recovers the work |

## 12. Observability and evaluation

Logs carry request, call and job IDs, never phone numbers or transcripts. `usage_events` records each paid model request. Its highest possible cost is saved before the request, corrected afterwards, and counts towards the spend cap. `audit_events` records who published, launched, approved, edited or declined.

`make eval` compares results with persona cards and writes `eval/report.md`: PRD metrics per playbook, every error, model and prompt versions, and commit hash. Held-out calls are fixed in a committed file before tuning. Before the first call it needs no database and writes a report in which every metric of the calls says "Not measured", and no `report.json`.

The results are computed once. `make eval` saves them as `eval/report.json` too, and `GET /accuracy` reads that file and the consultant's rounds from the image. Both the report and the page come from `combine` in `app/evaluation/report.py`. No file means "Not measured yet"; a file that cannot be read is said to be so, and logged as `evaluation.unreadable`.

`make eval-consultant` asks the real model the 20 questions of the newest round, now `eval/consultant-3.json`, once each, through `POST /assistant/messages` and against a made-up shop. Code decides what is right (`app/evaluation/consultant.py`), and every reply is saved beside the questions. A new round is committed before the assistant is changed.

Code, not the model, settles the day ("today", "yesterday"), the language, and which playbook is counted (`app/assistant/choice.py`). The model may say that the figures do not answer the question, and code then writes the reply.

A person writes the inputs, in `eval/`. The command only compares them with what is saved, and calls no model.

| File | Content |
|---|---|
| `personas/{id}.yaml` | `playbook`, and `facts` with an entry for **every** question: lines as `{product, quantity, unit}` with the catalogue's names, dates as `{in_days: 2}`, `null` for what the person was told not to say |
| `splits.json` | `{"tuning": [ids], "held_out": [ids]}` |
| `calls.json` | `{persona id: call id}`; a persona left out is reported as "no call was made" |
| `by_ear.json` | Optional: `{value id: true or false}`, whether a person heard the value in its clip |

It refuses, and leaves the last report as it was, when a file is missing, no held-out call was made, a call is unfinished or deleted, a card does not fit its call, or the held-out list differs from its first commit. A held-out card edited after its first commit is named in the report. Whatever was not measured says so instead of showing a figure. The report has no names and no quoted words.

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
| 10 | Businesses kept apart by row-level security and a role per transaction | A `WHERE` in every query, or a database per business | A forgotten filter shows nothing instead of everything; each request makes a few more round trips |
| 11 | The business comes from the context, not from arguments | A parameter on every function | New code is safe without thinking of it; a background task must start inside `acting_for` |
| 12 | A second foreign key that includes the business | Triggers | The database refuses a foreign ID like an unknown one; more keys to maintain on each write |

**After the hackathon:** verified email, password reset by email, accounting and stock-system connectors, object storage, and a full calling-compliance review.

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
| 8 | Is `initial_bot_message` spoken on an instant outbound call? | The `opening` variable already holds the notice; the message would then be lost |
| 9 | Does the agent's `on_start` hook also run on outbound calls, and replace the variables with the inbound playbook? | A separate agent for outbound calls |
| 10 | Does Sarvam itself dial again when nobody answers? Its webhook has a `server_retry_attempt`. | Turn it off, or keep phones off: C3 allows 2 attempts |
| 11 | Is the agent's longest call set to 3 minutes in Sarvam? The highest cost assumes it. | Raise the reserved cost |
| 12 | Are unanswered calls billed? | We already count one minute for each |
| 13 | Is there a DND API, and does the list also stop instant outbound calls? The docs name it without describing it | Add numbers by hand before a campaign; our own gate protects our calls |
| 15 | Does the agent use `call_transfer` with a number from `on_start`, stay on the line when nobody answers, and is the transferred part billed or limited in length? | Leave the number empty: the agent promises a call back, as before |
| 14 | Does the model find opt-outs in real Hindi and Hinglish calls? Only invented answers were tested | Change the prompt; staff can stop a number at any time |

**Seen on 25 Dec, in one 83-second browser call:**

- **1, yes.** The SDK worked through our proxy and WebSocket relay.
- **2, yes.** The recording is 16 kHz stereo, contact left and agent right. It was not ready at once; the first retry, about a minute later, found it. In the next call, Sarvam answered 200 after 3 seconds with a file that was not a usable WAV; minutes later the file was good. Both cases are retried.
- **3, partly.** The agent followed the opening and goal. In a second call it took a Hindi order, accepted a correction, read the order back and said a manager will confirm it.
- **9, yes, still to fix.** Sarvam's trace of our outgoing phone call of 29 Dec shows that the hook ran. For an outgoing call it still answers with the inbound playbook of the line. Fix this before outgoing phone calls are switched on.
- **4, open.** Sarvam's docs let `on_start` fill variables before the agent speaks, but not replace the greeting. So the greeting must be only the `opening` variable, with a default that holds the AI and recording notice. The docs do not list the dialled number as an input: with one phone line we do not need it.
- Sarvam's docs say a call uses the latest committed version of the agent. Ours kept using version 1 after version 2 was committed, so `SARVAM_AGENT_VERSION` names the version.
- **Not yet run against the real service:** reading and checking values (request shapes, whether strict mode accepts our schema, and whether 0.80 is the right threshold), clip timing, phone calls, Sarvam's signed webhook, and WhatsApp.
- An interaction ID holds a time with colons, as in `20260828/8448d531-12:47:17-0f1a2cb7`.
- Before it confirms a call, Sarvam sends sound at 8 kHz even when 16 kHz was asked for. The relay drops it. In two recordings the agent starts speaking at 0.9 s or later, and two other calls were confirmed within 0.8 s, so no words seem to be lost.

**The assistant, checked against the docs on 25 Dec but not run:** Sarvam documents `strict: true` with `type`, `properties`, `items`, `enum`, `required` and `additionalProperties`, and does not list what else it accepts. So `sarvam/strict.py` sends only these, with every field required and nothing nullable, and checks limits afterwards. Still open: whether two requests fit in 30 seconds, and how well the model chooses in Hindi and Hinglish.

**Run against the real models on 26 Dec, with made-up conversations:**

- `sarvam-105b` often broke our JSON shapes: it ended answers in line breaks until the limit was reached, and called clear orders `refused` when `status` came first. `sarvam-105b-conversations` costs the same and fitted the order shape in 12 of 12 tries, against 9 to 11 of 12. So we use it, ask for the items before the status, and send no `$ref` or `anyOf`.
- A `frequency_penalty` stops answers that run on, but makes the model misquote. It is used in the assistant. Where words are quoted it is only the last resort, after two answers ran on: two short calls without an order could not be read at all without it (0 of 8 requests answered, 8 of 8 with it, 29 Dec).
- Sarvam bills input that repeats an earlier request's start at ₹0.25 instead of ₹10 for a million tokens. Our instructions come first in every request, so about 85% of the input was billed that way: 50 questions cost ₹0.44.
- Six made-up Hindi and Hinglish calls went through reading, checking and opt-out search for ₹0.22. Every quantity was right, including a correction; a vague amount and a missing unit went to review; "do not call again" was found; and a claim that the owner had already approved 500 changed nothing. **Six calls are no accuracy figure.** Real recordings, real speech errors and the 0.80 threshold are still to be measured.

**The manners sent with each call, tried on 26 Dec in text only, with a made-up shop:** in the last wording, two calls gave a name and six refused to. Both were asked for the name, the shop and the owner, one at a time, and were told what is sold. None of the six was asked again. In earlier wordings most were, so the example in the prompt matters. Still seen: a product name in Latin letters, "कर रहा हूँ", and hanging up without a goodbye. How it sounds is not measured.

**What is sold, prices, addresses, units and objections,** measured on 27 Dec with `sarvam-105b-conversations` as a stand-in for the voice agent's own model, in text only: single answers in made-up calls to a made-up household shop, each asked three times and checked by code. "Old" is the wording before this work, without prices or an address question. Four callers were never used for tuning. All runs together cost ₹6.35.

| Answers with nothing wrong | Old | New |
|---|---|---|
| 34 callers that the wording was tuned on | 51 of 102 | 92 of 102 |
| **4 callers kept aside** | **4 of 12** | **7 of 12** |
| Reading six finished calls (`extract_values`) | 5 of 18 | 17 of 18 |

| Of 3 answers | Old | New |
|---|---|---|
| Asked for a thing without any list: does not say yes, points to the manager | 0 | 3 |
| Told "you do not even sell that": admits it in one sentence | 0 | 3 |
| "Five packets" of a piece good, and a थान of cloth: asks how much that is | 0 and 0 | 3 and 3 |
| Says a listed price with its unit; in English | 0; 0 | 3; 1 |
| Bargaining, and the price of ten: names no other price and no total, points to the manager | 0 and 0 | 3 and 3 |
| Asks where the goods should go, and for the house if only an area was named | 0 and 0 | 3 and 3 |
| "And ten more pieces": asks of what | 0 | **0** |
| One English sentence in the middle of a Hindi call: answers wholly in English | 0 | **0** (half English, half Hindi) |

- **Kept aside, new against old:** something else not sold is refused kindly 3 against 0; another word for a product 3 and 3; "three bundles" in English 1 against 0; "and five more" **0 against 1**: it is taken for the last product. After the call, code reads the contact's own words and a person decides.
- **Not shown by this test:** "listen to me", a number out of nowhere, a day word and a goodbye with more words behind it went wrong in a real call, but the old wording also passes them here, 3 of 3. So the test cannot say that they are fixed.
- **Unsteady:** the price of ten named the manager in 0, 0, 1, 0 and 3 of 3 answers in five runs with nearly the same wording. No run worked out a total.
- **Mistakes in the test itself, corrected:** "Five sheets. Anything else?" had passed as asking of what, and for one run the old side had got the new note on the language. The answers were scored again and the old side was run again. An earlier table here, with 6 of 12 on both sides, came from that loose check. Checks for a goodbye, a short echo before a question and the place of the address question were also widened while tuning, for both sides.
- The tuned numbers flatter the new wording. The old side of "reading" also had to fill in the new `product` part, which its instructions do not explain.
- One of 18 answers for a finished call did not fit our shape. The job asks again.
- **Limits:** three tries say little about rare mistakes, no voice was heard, words that speech recognition gets wrong are not in it, and Sarvam's own agent may behave differently.

**The wording, measured on 26 Dec with `sarvam-105b-conversations` as a stand-in for the voice agent's own model, in text only:** 11 made-up calls, each held twice with the old and the new instructions, 68 agent turns on each side.

| | Old | New |
|---|---|---|
| Words in a turn, average and longest | 20.6 and 55 | 15.5 and 35 |
| Turns over 20 words | 26 | 13 |
| Turns with stiff words, such as "मात्रा", or a needless apology | 28 | 1 |
| Turns that name the speaker's gender | 19 | 8 |
| Says that it is an AI when asked | 4 of 4 | 4 of 4 |
| Says something before it hangs up on a refusal | 0 of 2 | 0 of 2 |
| Asks about "packets" of a thing sold by the piece | 0 of 2 | 0 of 2 |
| Asks "of what?" after "and ten more pieces" | 1 of 2 | 0 of 2 |

- **Not solved:** the last three rows, after several attempts at the wording. The person who approves must still look at the unit and the product. Whether Sarvam's agent also hangs up without a word is unknown, because its own end-call tool may behave differently.
- The assistant's new instructions chose the right intent in 47 of the 50 tuning questions, and the old ones in 48. The answer was in the right language 48 times instead of 39. The held-out questions were not run again.
- **What was said in recent calls** (`recent_calls`), added on 26 Dec: `assistant_choose.v3` chose the right intent for 50 of 53 tuning questions, twice, with all three new questions about calls among them. The tool's name in the answer's schema was enough. A `v4` with one more line about it got 47 each of three times and always turned "approve all orders" into a refusal, so it was dropped. The next answer comes about 0.1 s sooner after a pause, because the connection to the model stays open for 90 seconds.
- **English in calls**, tried on 26 Dec in text only with a made-up shop and `sarvam-105b-conversations`: with Hindi examples in the manners, a caller who spoke only English was answered in Hindi, even when the playbook's opening was English. An English opening now brings `call_manners_english.v1`: two calls out of two stayed in English, apart from one "नमस्ते" at the end, and changed to Hindi when asked. With a Hindi opening, the agent changes to English when the person asks for it (`call_manners.v2`), but **still often answers in Hindi** if they only speak English without asking. Once in five calls it repeated a wrong amount for a product that is out of stock, so the manager's check stays necessary.
- **A long variable is cut**, found on 27 Dec: Sarvam's record of a phone call showed `goal` cut after 4,096 characters, before the list of goods, and the agent answered "what do you have?" without one product. The seven latest calls showed the same cut; an earlier one with 1,284 characters was whole. Whether the model also got the short text is not proven, and Sarvam's docs name no limit. With four made-up products, `goal` was 10,199 characters and the first product stood at 6,557. It is now 2,768, with the first product at 305.
- **The shorter rules**, tried on 27 Dec in text only with made-up shops and `sarvam-105b-conversations` (₹1.29): given the old text cut at 4,096 characters, the model named no goods and no price in 8 of 8 answers, as on the real call. With the new text it named three goods or more whenever it was asked what we sell. From "₹180" alone it said 1,800 in 3 of 8 answers, and twice it said the price from an example in our own rules, so the list now has each price in Hindi words too and the rules have no example price. After that, no wrong price was heard. The last 18 answers, to six questions that no wording was changed for, were right 14 times. With an English opening, 21 of 21 answers were right.
- **Not solved:** with a Hindi opening, an English question about something out of stock is mostly answered in Hindi (3 of 3 of the last ones). When the person wants nothing more, the agent sometimes sums up without asking for the place. The product lookup still gives a price in digits only. Tests that put our text straight into the model cannot see such a cut.
- **An item taken off, with its name misheard**, tried on 28 Dec in text only with made-up calls and `sarvam-105b-conversations` (₹1.49). A new rule in the instructions did not help: the item stayed in 3 of 3 answers for one such call and in 3 of 3 for another, so the rule was dropped. With the code above and the old instructions it was gone in 4 of 4, and 12 of 13 answers for ten calls were right. In the other one the agent had said "निकाल दिए", which got no warning. It now brings in a person, tried only without a model. Nothing was dropped that the contact still wanted. Seven more answers were not asked for, because the test had reached its limit.
- An answer about "7 days" still sometimes repeats the number. Code refuses it and shows the plain figures.

## 15. Repository layout

```text
backend/
  app/
    identity/       businesses, accounts, sessions, roles
    contacts/       people, consent, blocked numbers
    playbooks/      schema, drafting, publishing, versions
    calls/          inbound calls, outcomes, browser proxy
    runs/           planning, launch, the gate, dialling
    evidence/       audio, transcript, extraction, verification
    callers/        finds what a caller without a saved name calls themselves
    opt_outs/       finds "do not call me again" in a transcript, stops the number
    actions/        registry, proposals, approval
    files/          reads uploaded Excel, CSV and PDF files; never saves
    commerce/       products, stock ledger, orders
    notifications/  WhatsApp templates and delivery
    results/        metrics, findings, the daily summary, the Excel file of answers
    quotes/  themes/  search by meaning, and answers that say the same
    assistant/      chat: intents, read-only lookups, cards
    dashboard/      figures for the Dashboard, from saved records
    sarvam/         the only code that calls Sarvam
    webhooks/       signed events from Sarvam and WhatsApp
    privacy/        deletion on request, and of what is too old
    demo/  evaluation/  audit/  jobs/  core/
  prompts/  migrations/  tests/
playbooks/          order-desk, restock-calls, product-feedback
frontend/src/       features/, components/, api/
eval/               personas/, splits.json, products.csv, report.md, report.json
deploy/  docs/
```

`files` only turns a file into columns and rows. Contacts and products keep their own import, with the rules in `core/imports.py`, so a file, checked rows and a CSV request are all judged the same. Excel and PDF files are parsed in a child process: a thread cannot be stopped when a hostile file keeps it busy.

`playbooks`, `evidence` and `actions` never import `commerce`. Actions register themselves at startup, which keeps the core free of business specifics.

## Sources

[Inbound calls](https://docs.sarvam.ai/voice-agents/deploy/inbounds) · [inbound webhook](https://docs.sarvam.ai/api-reference/deployments/webhooks/webhook-payload) · [instant outbound](https://docs.sarvam.ai/api-reference/instant-outbound/create) · [API tools](https://docs.sarvam.ai/voice-agents/build/tools/https-tool) · [browser SDK and proxy](https://docs.sarvam.ai/voice-agents/deploy/sdks/web) · [recordings](https://docs.sarvam.ai/voice-agents/monitor/call-recordings) · [Batch speech to text](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api) · [Prism](https://docs.sarvam.ai/api/token-factory/decisions-api) · [embeddings](https://docs.sarvam.ai/api/token-factory/embeddings-api)
