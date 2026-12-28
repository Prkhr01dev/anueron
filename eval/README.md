# Evaluation

30 test calls measure how accurate Anueron is (FR-15). People we know play the callers, with their consent. **Simulated respondents:** the results say nothing about real demand.

No call was measured yet. `report.md` appears once the calls are made.

| File | What it is |
|---|---|
| `personas/` | One card for each call: what the caller does, and the facts to compare with |
| `splits.json` | 10 calls for tuning, 20 held out. Fixed before the first call |
| `products.csv` | The made-up catalogue that the cards use |
| `consultant.json` | 20 fixed questions for the consultant, 5 of them without an answer in the records |
| `consultant-replies.json` | Written by `make eval-consultant`: every reply, right or wrong |
| `calls.json` | Written by hand: which call belongs to which card |
| `by_ear.json` | Written by hand: whether the clip of each verified value really says it |

## Making the calls

1. In the business that runs the tests, import `products.csv` and publish the three playbooks as they are in `playbooks/`.
2. Give the caller only their card. They say the facts in their own words, never the address of a real person.
3. Make each held-out call **once**. If the line fails, note it; do not pick the better of two calls.
4. Add the call's ID, from its address in the app, to `calls.json`: `{"order-01": "…"}`.
5. Play the clip of each verified value and write what you heard to `by_ear.json`: `{"value ID": true}`.
6. Run `make eval`. It writes `report.md`, with every error.

Change prompts and wording only with the tuning calls. Do not edit a held-out card: the report names each one that was changed. A card left without a call is reported as "no call was made".

## The consultant

`make eval-consultant` asks the real model the questions in `consultant.json`, once each, about a made-up shop in a temporary database. It costs a few rupees and places no call. `make eval` puts the result into `report.md`.

Do not change a question or the assistant because of a reply here: write a new question instead. If the questions change, the report says that they were not measured.

**Result on 28 Dec 2026: 17 of 20, below the target of 18.** It cost ₹0.59. All 15 questions with an answer and all 5 without one were asked once; nothing was changed or asked again afterwards.

| Question | What went wrong |
|---|---|
| c03 | Asked about today, it counted all days: 21 instead of 9. The line under the reply does say "all days" |
| c08 | Asked what a shop had ordered, it looked up the contact and not the orders |
| c20 | It said that visits are not saved, and then added figures about calls that nobody asked for |

Counting by code also misses things. These replies count as right, but are not good: three English questions (c01, c04, c09) were answered in Hindi, c12 says "2 dealers" and then "4", the number of all contacts, and c13 says that there was no clear answer, although the list under it correctly shows no consent.
