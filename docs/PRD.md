# Anueron: Product Requirements

| | |
|---|---|
| Status | Version 2, 24 Dec 2026. Replaces the single-purpose research tool in version 1. |
| Event | Sarvam Year-End Hackathon, track: **Stop Procrastinating** ("an agent that gets everyday tasks done for you") |
| Build window | 12 AM IST 25 Dec to 12 AM IST 30 Dec. **29 Dec is the last full day.** |
| Related | [Market](MARKET.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Coding standards](CODING_STANDARDS.md) · [Working rules](../AGENTS.md) |

## 1. Summary

Anueron is a voice agent that does a small business's phone work. It makes calls, answers calls, writes down what was said and prepares the next step. A manager approves it, and WhatsApp confirms it to everyone involved.

**One engine, many jobs.** Each job is a *playbook*: a short configuration that says whom to talk to, what to find out, what the agent may propose and who must approve. A new job needs a new playbook, not new code.

**The promise: AI proposes, people approve, and every detail has a voice behind it.** Click any quantity, rating or date and hear the person say it.

## 2. Problem

In many small businesses, work arrives and leaves by phone. A supplier rings shops for repeat orders. Shops ring back while the supplier is driving. Orders end up in a notebook, stock is updated later, and "I said 10, not 12" has no answer. Feedback calls simply never happen.

One person cannot be on every call. Hiring is expensive, and rigid software does not fit how each business works.

See [Market](MARKET.md) for evidence and its limits.

## 3. Users

| Role | Needs |
|---|---|
| **Owner** | Set up jobs, see results, get a WhatsApp message when something is confirmed |
| **Manager** | Review proposed orders and stock changes quickly, with proof |
| **Contact** (shop, dealer or customer) | Speak normally in their own language and get a clear confirmation |
| **Judge** | Understand the value within 60 seconds, without logging in |

## 4. Playbooks

The demo business is a fictional **detergent maker** that supplies local shops. Three playbooks run on the same engine:

| Playbook | Direction | What happens | Proposed action |
|---|---|---|---|
| **Order desk** | Shop calls in | Agent takes the order, checks the catalogue and reads it back | Create order, reserve stock |
| **Restock calls** | Agent calls shops | Asks what is running low and takes a repeat order | Create order, reserve stock |
| **Product feedback** | Agent calls customers | Asks about cleaning, fragrance, price and complaints | Log feedback, request a callback |

A playbook defines:

- **Goal and direction:** inbound, outbound or both
- **Conversation:** opening line, questions, languages, when to hand over to a person
- **Fields:** text, number, choice, date or line items, each with limits
- **Allowed actions:** chosen from a fixed list
- **Approval:** the role that must approve each action
- **Messages:** who gets a WhatsApp message, and when

**Adding a use case:** describe it in plain words, review the drafted playbook, test it in the browser, then publish. If it needs an action that is not on the list, that action requires code. We say so plainly instead of claiming the product can do anything.

## 5. Main journey: a shop places an order

1. A shopkeeper calls: *"दस पैकेट वॉशिंग पाउडर भेज दो।"*
2. The agent says it is an AI and the call is recorded, matches the product, checks availability and reads the order back.
3. It says a manager will confirm. It never promises delivery.
4. The manager sees *Washing powder 1 kg × 10* and clicks `10` to hear the shopkeeper say it.
5. The manager approves, edits or declines.
6. On approval, the order is created and stock is reserved **in one step**.
7. The owner and shopkeeper receive WhatsApp confirmations.

### At the end of the day

The owner opens **Today** and sees, for example, that 24 feedback calls were made and 18 were completed. Below that is the result: the average cleaning score, the most common complaint and the quotes behind them. Anything still undecided is listed last. The same view works for every playbook, so a research job ends with an answer and not just a list of recordings.

## 6. Goals and non-goals

**Goals**
1. Run three different jobs on one engine with no job-specific code in the core.
2. Change no order or stock without a person's approval.
3. Make every captured value traceable to audio.
4. Publish measured accuracy, including failures.

**Non-goals for this build**
- Payments, GST and tax invoices, delivery routing or a full inventory system
- Approving by WhatsApp reply or by voice
- Cold calling, promotional calling or bulk campaigns
- Billing, plans or verified email for businesses that sign up
- Healthcare, lending, debt collection or other regulated uses
- Claimed support for languages beyond Hindi, Hinglish and English

## 7. Functional requirements

P0 is required to submit. P1 starts only after every P0 passes.

| ID | P | Requirement | Acceptance criteria |
|---|---|---|---|
| FR-1 | P0 | Playbook engine | All three playbooks run from configuration. A test adds a fourth without changing application code. |
| FR-2 | P0 | Playbook builder | Plain-language description in the assistant, in Hindi, Hinglish or English, becomes a valid draft. What no action can do is said plainly. Only a person can save or publish. Published versions never change; edits create a new version. |
| FR-3 | P0 | Contacts and catalogue | Import from Excel, CSV or a PDF with a text table, for contacts (with consent) and products (name, aliases, unit, stock, and a price if they want the agent to say it). The owner sees how each column was understood, changes it, edits or leaves out rows, and only then saves. Invalid rows are listed with reasons. If the file says nothing about consent, the owner may state one date and method for everyone in it; consent is never assumed. A scan or an unclear table is refused, not guessed. |
| FR-4 | P0 | Incoming calls | Agent answers, discloses AI and recording, completes the playbook. Unknown callers are accepted and marked "new". The name and shop that such a caller gives are shown beside their number, until staff save a name. |
| FR-5 | P0 | Outgoing calls | An owner chooses a playbook, whom to call (everyone, a filter or chosen people) and an optional message. The launch screen shows who will be called, who is left out and why, and the highest cost, and launches exactly that. A run can be stopped. No call without consent and explicit launch. Phone dialling also needs a confirmed telecom declaration; until then the playbook runs as a browser call. |
| FR-6 | P0 | Browser calls | An authorised tester can talk to any playbook from the browser. The Sarvam key never reaches the browser. |
| FR-7 | P0 | Live product lookup | During a call the agent can look up products and availability. This access is read-only. |
| FR-8 | P0 | Evidence | Every captured value is `verified`, `needs_review`, `not_stated` or `refused`. Verified values link to the words and audio clip. |
| FR-9 | P0 | Approval inbox | Shows each proposal with its values, clips, warnings and stock effect. Manager can approve, edit or decline with a reason. While the app is open, a new request is announced within seconds, with who asks for what. |
| FR-10 | P0 | Orders and stock | Approval creates the order and stock movement together. Stock cannot go below zero. Approving twice has no extra effect. |
| FR-25 | P0 | Progress of an order | After approval, an order is to prepare, ready or handed over. The owner or a manager says so, and each step is kept with who and when. A wrong step is undone by another. It moves no stock and sends no message. The list shows what is late or due today, from the checked day in the call. |
| FR-27 | P0 | How an order left | Nobody can mark an order handed over without saying how it left: by vehicle, with the vehicle, its number, the driver and the supervisor, or collected by the customer, with the supervisor. People type this; the AI never does. A mistake is corrected by a new entry. |
| FR-28 | P0 | Bill | The owner or a manager makes a bill from an approved order. They set each price, a discount and a delivery charge; the server works out the sums and gives the next number of the financial year. It prints or saves as a PDF in the browser and says that it is not a GST tax invoice. A corrected bill gets a new number and the earlier one stays, marked as replaced. |
| FR-29 | P0 | Confirmation by the business | From a bill, a person opens WhatsApp with the text ready, picks the chat and sends it themselves. The app cannot know whether it was sent and does not say so. |
| FR-30 | P0 | Name a caller | The owner or a manager gives a caller without a name one, or corrects it. It then shows on their calls, requests, orders and bills. It records no consent. |
| FR-11 | P0 | WhatsApp confirmation | Sent to the owner and the contact only after approval is saved. Shows sent, delivered or failed. Without WhatsApp credentials, a clearly marked preview appears instead. |
| FR-12 | P0 | Business consultant | Answers questions across orders and feedback. Figures come from the database, quotes from calls, each with sample size. Declines when data is missing. |
| FR-13 | P0 | Excel export | Results with status and evidence links, for any playbook. Also calls, and contacts without full numbers. Each follows its list's filters or holds chosen rows, up to 5,000, and says so when it is cut. |
| FR-14 | P0 | Demo by private link | Read-only, no login, and opens only from a link that the owner hands out and can end. Cannot place calls, spend credits, approve or reveal phone numbers. |
| FR-15 | P0 | Evaluation report | One command produces the accuracy tables in the README. |
| FR-18 | P0 | Daily summary | For any day and playbook, shows calls attempted, connected, completed and not reached; the main findings with sample sizes and quotes; and what still needs a decision. Every count opens the calls behind it. Past days stay available. |
| FR-23 | P0 | Business sign-up | When the operator opens it, anyone can create a business and starts with an empty one. No business can see or change another's data. New ones have a spend cap and cannot call or message people until the operator allows it. |
| FR-26 | P0 | Three free calls | A business that signs up by itself can make 3 browser calls of up to 2 minutes each. Then no call can start, and everything else goes on working. Paid plans are shown as coming soon, with an address to write to; nothing is charged in the app. The operator can lift the limit. |
| FR-24 | P0 | Profile | Everyone on the team sees their email and role, sets their own name, changes their password with the current one and signs out everywhere. Only an owner renames the business. Playbooks keep the name that they say in calls. |
| FR-21 | P0 | Assistant | One chat for the whole app. It answers from saved records, with figures supplied by code, and says "I don't have that" when data is missing. It prepares drafts, call plans, approvals, imports, exports and invitations as cards, and a person presses the button. It asks when a request is unclear, refuses what the product must not do, and tells a manager when an owner is needed. |
| FR-22 | P0 | Home page and Dashboard | **Home:** a new owner describes the job in their own words and is led to a published, tested and launched playbook. The assistant only suggests: each action needs its own button and confirmation. **Dashboard:** for today, 7 or 30 days, this month or chosen dates, shows what waits for a person, how calls went, when people call, what they want, who to talk to, and what was corrected and spent. Every count opens the records behind it. |
| FR-16 | P1 | Visitor calls | Judges can call the order desk from the browser in a private sandbox with strict time and cost limits. |
| FR-19 | P1 | Summary on WhatsApp | Owner receives the day's totals and a link at a chosen time, if opted in. |
| FR-17 | P1 | Handover | Agent transfers an incoming phone call to the manager's phone on request. If the manager does not answer, it promises a call back, and the call says so. |

## 8. Decision rules

1. A blank is acceptable. An invented value is a release blocker.
2. The agent may say "I've noted it" but never "it's confirmed".
3. If a product, quantity or unit is unclear, the agent asks once. If still unclear, the line needs review.
4. A proposal cannot be approved while any line needs review. The manager must fix or remove it. Something that the business does not sell is never a line, but the manager sees that it was asked for.
5. Two similar orders from one shop within 24 hours show a possible-duplicate warning.
6. Edits keep the original value, the new value, and who changed it.
7. The confirmation always shows the final approved quantities.
8. Consultant averages need at least five answers. Below that, show the individual answers.

## 9. Testing honestly

We will not call strangers. **10 to 15 people we know** play shopkeepers and customers, with consent. Each follows a **persona card** with known facts, such as "10 packets of 1 kg, then change to 12". The card is the ground truth for measuring accuracy.

Results show how well Anueron works. They say nothing about real demand for a product. The app, exports, README and video carry the label **"Simulated respondents"**.

## 10. Success metrics

Targets, not results. The README will report what we measure.

| Metric | Definition | Target |
|---|---|---|
| Order line accuracy | Product, quantity and unit all correct ÷ verified lines | ≥ 95% |
| Coverage | Verified values ÷ values the person actually gave | ≥ 80% |
| False values | Values filled when none was given | 0 |
| Evidence accuracy | Clips that contain the claimed value, checked by ear | ≥ 95% |
| Unapproved changes | Orders or stock movements without an approval | 0 |
| Consultant accuracy | Correct on 20 fixed questions, 5 of them unanswerable | ≥ 18 of 20 |
| Processing time | Recording available to proposal ready, median | ≤ 2 min |

Evaluation set: 30 calls (12 order desk, 8 restock, 10 feedback). Ten may be used for tuning; **20 are held out**.

## 11. Budget

The FAQ states 1,000 credits per participant. We **assume** 1 credit = ₹1; confirm in the dashboard. Prices exclude GST.

| Item | Basis | Estimate |
|---|---|---|
| Voice agent | 30 calls × 3 min × ₹3.50 | ₹315 |
| Telephony, if all are phone calls | 90 min × ₹0.40 | ₹36 |
| Number rental | 30 days | ₹59 |
| Speech to text | 90 min × 2 channels × ₹0.49 | ₹88 |
| LLM, decisions, embeddings | Allowance, to be measured | ₹50 |
| **Evaluation total** | | **≈ ₹550** |
| Visitor calls (P1) | Hard cap | ₹150 |

About ₹300 remains for failed calls and retesting. WhatsApp is billed separately by Meta; the demo uses its test number and verified recipients.

## 12. Plan

| Day | Outcome | Gate |
|---|---|---|
| 25 Dec | A browser call to the order desk becomes a proposal with playable evidence. **Start number KYC.** | FR-6, 8 on one call |
| 26 Dec | Approval, orders, stock and WhatsApp. One real incoming call. | FR-9, 10, 11. **Phone decision, 6 PM** |
| 27 Dec | Restock and feedback playbooks, builder, outgoing calls. First 10 test calls. | FR-1, 2, 5 |
| 28 Dec | Consultant, export, 20 held-out calls, public deployment | FR-12 to 15, FR-18. **Feature freeze, 10 PM** |
| 29 Dec | README results, 90-second video, final checks | **Submit by 8 PM** |

**Phone decision:** if KYC or a real call is not working by 6 PM on 26 Dec, stop working on it. All testing moves to browser calls and the README says so.

**Cut order if late:** FR-19, FR-17, FR-16, FR-13, then builder drafting (keep editable configuration). Never cut approval, evidence, consent or evaluation.

## 13. Demo video, 90 seconds

1. A shopkeeper calls and orders in Hindi (20 s)
2. The proposal appears; click `10` and hear it (15 s)
3. Approve; stock changes and two WhatsApp messages arrive (15 s)
4. "Now make it collect feedback": switch playbook, same engine (20 s)
5. Ask the consultant what customers complain about (10 s)
6. Measured accuracy, including what failed (10 s)

## 14. Submission checklist

- [ ] Secret scan passes on the full history before the repo becomes public
- [ ] No phone numbers or real recordings in the repo
- [ ] Live link works in a private browser window
- [ ] "Simulated respondents" label is visible wherever results appear
- [ ] README has measured results, setup steps and the video
- [ ] Leaderboard updates sent by 8 PM; reviews take about 3 hours and stop at midnight
- [ ] Discord `#rules` checked, including any rule on AI tools
- [ ] Product feedback form and final submission sent

## 15. Risks

| Risk | Likelihood | Response |
|---|---|---|
| Scope is too wide for five days | **High** | One journey first, fixed cut order, feature freeze |
| Number KYC takes too long | High | Start on day 1; browser calls are the fallback |
| Automated outbound calls need a telecom declaration | High | Inbound leads the demo; outbound runs in the browser until confirmed |
| Similar products exist | High | Never claim to be first; show approval, evidence and flexibility |
| "Works for everything" sounds vague to judges | High | Lead with one order from call to WhatsApp, then switch playbooks |
| WhatsApp setup or template approval is delayed | Medium | Test number; marked preview |
| Product names and units are misheard | Medium | Catalogue aliases, read-back, needs-review status |
| Credits run out | Medium | Hard caps; tune on saved recordings |

## 16. Open questions

1. Does one credit equal ₹1, and do credits cover number rental?
2. How long does KYC take for an individual account?
3. Is a number rented from Sarvam already declared for automated calls, or must we do it? Ask on Discord.
4. Can WhatsApp templates be approved in time for the demo?

## Sources

Checked 24 Dec 2026: [hackathon](https://www.sarvam.ai/year-end-hackathon) · [FAQ](https://www.sarvam.ai/year-end-hackathon/faq) · [inbound calls](https://docs.sarvam.ai/voice-agents/deploy/inbounds) · [number rental and KYC](https://docs.sarvam.ai/voice-agents/deploy/telephony/rent-from-sarvam) · [voice agent pricing](https://docs.sarvam.ai/voice-agents/pricing) · [model pricing](https://docs.sarvam.ai/api/getting-started/pricing)
