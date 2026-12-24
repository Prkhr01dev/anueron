# Anueron: Product Requirements

| | |
|---|---|
| Status | Draft for build, 24 Dec 2026 |
| Event | Sarvam Year-End Hackathon, track: **Stop Procrastinating** ("an agent that gets everyday tasks done for you") |
| Build window | 12 AM IST 25 Dec to 12 AM IST 30 Dec. **29 Dec is the last full day.** |
| Related | [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Coding standards](CODING_STANDARDS.md) · [Working rules](../AGENTS.md) |

## 1. Summary

Anueron calls the market for you. A solo founder states a goal. Voice agents phone the respondents in their own language, every answer lands in a spreadsheet, and an AI consultant answers questions about the results.

**The promise: every number has a real voice behind it.** Click any value and hear the moment the respondent said it. If nobody said it, Anueron shows "not stated" and never guesses.

## 2. Problem

A founder launching a namkeen brand needs to know what kirana shops stock, what margin they get and how long they get credit. That means calling dozens of shops, often in another language, taking notes and cleaning a sheet. One person keeps putting it off, then decides on instinct.

Existing options fail in specific ways:

| Option | Why it falls short |
|---|---|
| Call personally | Slow; notes are inconsistent and cannot be checked later |
| Online form | Shopkeepers rarely fill in forms |
| Research agency | Priced and paced for larger companies |
| Ask a chatbot | Has no primary data and may invent a figure |

These are our working assumptions, not survey findings.

## 3. Users

- **Founder (primary):** works alone, speaks Hindi or English, comfortable with Excel.
- **Respondent:** a shopkeeper with about three minutes, speaking Hindi or Hinglish, possibly from a noisy shop.
- **Judge:** opens the live link with no login and must understand the value within 60 seconds.

## 4. Goals and non-goals

**Goals**
1. Go from a one-line goal to a verified dataset without manual note-taking.
2. Make every reported value traceable to audio.
3. Publish measured accuracy, including failures.

**Non-goals for this build**
- Cold-calling strangers, sales calls or bulk campaigns
- Multi-tenancy, billing, team accounts, mobile apps
- A general survey builder: the engine is generic, but we demo and test one use case
- Languages beyond Hindi and Hinglish as a *claimed* capability
- Statistical claims about the real namkeen market (see section 9)

## 5. Demo use case

**Goal:** "Find out namkeen margins and demand from kirana shops in Indore."

| Field key | Type | Question intent |
|---|---|---|
| `top_brand` | text | Best-selling namkeen brand |
| `retailer_margin_pct` | number, % **of MRP** | Margin the shop earns |
| `credit_days` | number, days | Credit period from the distributor |
| `weekly_packets` | number, packets | Namkeen packets sold per week |
| `top_complaint` | text | Biggest problem with current suppliers |
| `would_stock_new` | enum: yes / no / maybe | Openness to a new brand |

The agent must say "MRP par" when asking about margin. Margin on MRP and margin on purchase price are different numbers and must not be mixed.

## 6. User journey

1. Founder types the goal. Anueron drafts the fields and questions; the founder edits and approves them.
2. Founder imports contacts, each with recorded consent.
3. Anueron shows the call count, calling window and estimated cost. The founder presses **Start calls**.
4. The agent says it is an AI, says the call is recorded, asks permission, then asks the questions.
5. Rows fill in as calls finish. Each value is *verified*, *needs review* or *not stated*.
6. Founder clicks `18%` and hears the shopkeeper say it.
7. Founder asks "Which area should I start with?" The consultant answers with counts, quotes and sample size.
8. Founder downloads the Excel file.

## 7. Functional requirements

P0 is required to submit. P1 only starts after every P0 passes.

| ID | P | Requirement | Acceptance criteria |
|---|---|---|---|
| FR-1 | P0 | Goal to study draft | Produces 3 to 8 typed fields with questions. Nothing is used until the founder approves. Approved fields are frozen for that study. |
| FR-2 | P0 | Contact import | CSV with name, phone, area, language, consent. Invalid rows are listed with reasons. Rows without consent import but cannot be called. |
| FR-3 | P0 | Launch gate | Shows eligible count, excluded count with reasons, and estimated cost. No call is placed without this explicit approval. |
| FR-4 | P0 | Outbound call | Discloses AI and recording before the first question. A refusal ends the call politely. "Don't call again" adds the number to the suppression list. Target length is 3 minutes. |
| FR-5 | P0 | Recording upload | A founder can upload a call recording, and it goes through the same pipeline as a live call. |
| FR-6 | P0 | Timed transcript | Original-language transcript, split by speaker, with start and end times per utterance. |
| FR-7 | P0 | Extraction and verification | Every field ends in exactly one status: `verified`, `needs_review`, `not_stated` or `refused`. A `verified` value always links to at least one utterance. |
| FR-8 | P0 | Tap to verify | Clicking a value plays the matching clip and shows the quote. Playback starts within 1 second on the demo deployment. |
| FR-9 | P0 | Excel export | Data sheet, evidence sheet and method sheet. Each value links to its evidence. Status is visible without relying on colour. |
| FR-10 | P0 | Consultant | Figures come from database queries; quotes come from retrieval. Every claim cites its evidence and sample size. It declines when the data cannot answer. |
| FR-11 | P0 | Public demo | Read-only study with no login. Cannot place calls, upload files or reveal phone numbers. |
| FR-12 | P0 | Evaluation report | One command produces the accuracy tables published in the README. |
| FR-13 | P1 | Review queue | Founder accepts, corrects or rejects `needs_review` values. The original is kept. |
| FR-14 | P1 | Spoken answer | Consultant's answer read aloud in Hindi with Bulbul. |

## 8. Answer rules

1. An empty cell is acceptable. An invented value is a release blocker.
2. Aggregates use `verified` answers only and show how many were excluded.
3. Every aggregate shows `n`. Below `n = 5`, show the individual answers and no average.
4. Vague answers ("15-20 ke beech") are stored as a range and marked `needs_review`, not silently averaged.
5. Observations and recommendations are labelled separately.

## 9. Test data and honesty

We will not cold-call shops. **10 to 15 people we know play shopkeepers**, with consent.

Each call uses a **persona card** containing planted answers, for example "margin 18%, credit 7 days, do not reveal weekly sales". The card is the ground truth, so accuracy can be measured rather than claimed.

Because respondents are role-playing, the results say nothing about the real market. The UI, Excel file, README and video must all carry the label **"Simulated respondents"**.

## 10. Success metrics

Targets, not results. The README reports whatever we actually measure.

| Metric | Definition | Target |
|---|---|---|
| Field accuracy | Correct `verified` values ÷ all `verified` values | ≥ 95% |
| Coverage | `verified` values ÷ values the respondent actually gave | ≥ 80% |
| False values | Values filled where the respondent gave none | 0 |
| Evidence accuracy | Clips that contain the claimed answer, checked by ear | ≥ 95% |
| Consultant correctness | Correct on 20 fixed questions, including 5 unanswerable | ≥ 18 of 20 |
| Processing time | Recording available to row complete, median | ≤ 2 min |
| Cost | Total per completed call | Reported, no target |

Evaluation set: 30 calls. Ten may be used to tune prompts; **20 are held out** and only run for reported numbers.

## 11. Budget

The FAQ states 1,000 credits per participant. We **assume** 1 credit = ₹1; confirm in the dashboard. Prices below exclude GST.

| Item | Basis | Estimate |
|---|---|---|
| Voice agent | 30 calls × 3 min × ₹3.50 | ₹315 |
| Telephony | 90 min × ₹0.40 (₹0.20 per 30 s) | ₹36 |
| Number rental | 30 days | ₹59 |
| Speech to text | 90 min × 2 channels × ₹0.49 | ₹88 |
| LLM, decisions, embeddings | Allowance, to be measured | ₹50 |
| **Total** | | **≈ ₹550** |

That leaves about ₹450 for failed calls and retesting. Voice minutes round up per call, so short test calls cost more than they appear to. The app stops placing calls at a configured spend cap.

## 12. Plan

Commit every day: the leaderboard awards points for each build day.

| Day | Outcome | Gate |
|---|---|---|
| 25 Dec | Uploaded recording becomes one verified row with a playable clip. **One real outbound call attempted.** | FR-5, 6, 7, 8 on one file |
| 26 Dec | Goal to study, contacts, launch gate, outbound calls, webhook | **Telephony decision, 6 PM** |
| 27 Dec | Consultant and Excel export; first 10 calls | FR-9, 10 |
| 28 Dec | Remaining 20 calls, evaluation, fixes, public deployment | FR-11, 12. **Feature freeze, 10 PM** |
| 29 Dec | README, 90-second video, final checks | **Submit by 8 PM** |

**Telephony decision:** if a real call has not completed by 6 PM on 26 Dec, stop working on it. Respondents record role-play calls, we use FR-5, and the README says so. The core promise still holds.

**Cut order if late:** FR-14, FR-13, study drafting (use a fixed template), live progress updates. Never cut evidence playback, evaluation or consent.

## 13. Submission checklist

- [ ] Public repo with setup steps; no secrets, phone numbers or real recordings
- [ ] Live link works in a private browser window
- [ ] 90-second video: goal → calls → table → **click 18% and hear it** → consultant → accuracy numbers
- [ ] "Simulated respondents" label is visible everywhere results appear
- [ ] Leaderboard updates sent by 8 PM (reviews take about 3 hours and stop at midnight)
- [ ] Social posts tag @SarvamAI and @SarvamForDevs with #SarvamYearEndHackathon
- [ ] Product feedback form submitted
- [ ] Final submission sent using the instructions shared on Discord

Leaderboard points are 10% of the final score and judges' review is 90%, so the demo takes priority over points.

## 14. Risks

| Risk | Likelihood | Response |
|---|---|---|
| Telephony approval or setup takes too long | High | Test on day 1; 26 Dec cutoff; upload path |
| Judges see market research as a weak fit for the track | Medium | Pitch it as "the calls you keep putting off", and lead the demo with the agent doing the work |
| Poor transcription of phone audio | Medium | Test 11 kHz recordings on day 1; repeat numbers back during the call |
| Credits run out | Medium | Spend cap; tune on uploads, not live calls |
| Too few role-players | Medium | Two personas per person; schedule on 25 Dec |

## 15. Open questions

1. Does one hackathon credit equal ₹1, and do credits cover number rental?
2. Can a hackathon account rent a number and call Indian mobiles without extra KYC?
3. Does the "Stop Procrastinating" track accept a business task? Ask on Discord on day 1.

## Sources

Checked 24 Dec 2026: [hackathon page](https://www.sarvam.ai/year-end-hackathon) · [FAQ](https://www.sarvam.ai/year-end-hackathon/faq) · [model pricing](https://docs.sarvam.ai/api/getting-started/pricing) · [voice agent pricing](https://docs.sarvam.ai/voice-agents/pricing)
