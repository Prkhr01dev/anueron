# Evaluation

30 test calls measure how accurate Anueron is (FR-15). People we know play the callers, with their consent. **Simulated respondents:** the results say nothing about real demand.

No call was measured yet. Until then, `make eval` writes a [report.md](report.md) that names every metric and says "Not measured", next to the consultant's results. `report.json` appears once calls are measured. The app shows the same results under Dashboard, "How accurate is Anueron?", and says "Not measured yet" until then.

| File | What it is |
|---|---|
| `personas/` | One card for each call: what the caller does, and the facts to compare with |
| `splits.json` | 10 calls for tuning, 20 held out. Fixed before the first call |
| `products.csv` | The made-up catalogue that the cards use |
| `consultant.json`, `consultant-2.json`, `consultant-3.json` | Three rounds of 20 fixed questions for the consultant, 5 in each without an answer in the records |
| `consultant…-replies.json` | Written by `make eval-consultant`: every reply, right or wrong |
| `calls.json` | Written by hand: which call belongs to which card |
| `by_ear.json` | Written by hand: whether the clip of each verified value really says it |
| `report.md`, `report.json` | Written by `make eval`, never by hand: the report, and the same results for the app |

## Making the calls

1. In the business that runs the tests, import `products.csv` and publish the three playbooks as they are in `playbooks/`.
2. Give the caller only their card. They say the facts in their own words, never the address of a real person.
3. Make each held-out call **once**. If the line fails, note it; do not pick the better of two calls.
4. Add the call's ID, from its address in the app, to `calls.json`: `{"order-01": "…"}`.
5. Play the clip of each verified value and write what you heard to `by_ear.json`: `{"value ID": true}`.
6. Run `make eval`. It writes `report.md` and `report.json`, with every error.
7. Commit both. The next release then shows them in the app: only `report.json` and the consultant's files go into the image, never `calls.json`, `by_ear.json` or a card.

Change prompts and wording only with the tuning calls. Do not edit a held-out card: the report names each one that was changed. A card left without a call is reported as "no call was made".

## The consultant

`make eval-consultant` asks the real model the questions of the newest round, once each, about a made-up shop in a temporary database. It costs a few rupees and places no call. `make eval` puts every round into `report.md`. The app reads the rounds from their files, with the same code.

Do not change a question because of a reply. After a change to the assistant, write and commit a new round **before** the change: the old questions have been looked at. If a round's questions change, the report says that it was not measured.

**Result on 28 Dec 2026: 18 of 20 in the third round, which meets the target of 18.** The first two rounds missed it, and the assistant was corrected after each.

| Round | Right | Cost | What was wrong |
|---|---|---|---|
| 1, `consultant.json` | 17 of 20 | ₹0.59 | c03 counted all days, not today. c08 looked up the contact, not the orders. c20 added call figures to "not saved" |
| 2, `consultant-2.json` | 15 of 20 | ₹0.64 | c34 and c35 did not find what customers had answered, partly because of the first correction. c39 did not understand a product written in Hindi. c38 and c40 said rightly, but in their own words, that nothing is saved |
| 3, `consultant-3.json` | 18 of 20 | ₹0.66 | c59 listed the whole stock when asked about towels, which the shop does not sell. c58 said rightly, but in its own words, that opening times are not saved |

How to read this:
- Each round has 20 questions, so one more or less may be chance. The model does not answer the same way each time.
- The questions of rounds 2 and 3 were written before the correction, but by the same author. Nobody outside the project has written any yet.
- Only the app's own sentence counts as "I don't have that", so an honest reply in other words counts as wrong. This rule was not relaxed.
- Since round 2, a reply in another language than the question counts as wrong. In round 1 three English questions were answered in Hindi and still counted.
- Some right replies are not good: they list every figure instead of answering in a sentence (c44, c52, c53, c55), or say the same thing twice (c41, c46).
