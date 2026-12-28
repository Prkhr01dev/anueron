# Evaluation

30 test calls measure how accurate Anueron is (FR-15). People we know play the callers, with their consent. **Simulated respondents:** the results say nothing about real demand.

Nothing here was measured yet. `report.md` appears once the calls are made.

| File | What it is |
|---|---|
| `personas/` | One card for each call: what the caller does, and the facts to compare with |
| `splits.json` | 10 calls for tuning, 20 held out. Fixed before the first call |
| `products.csv` | The made-up catalogue that the cards use |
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
