# Anueron: Working Rules

Anueron phones respondents, turns their answers into a verified dataset, and answers questions about it. **Every number has a real voice behind it.**

These rules apply to people and AI coding agents.

| Read | When |
|---|---|
| [docs/PRD.md](docs/PRD.md) | Before starting any feature |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Before changing structure, data or a Sarvam integration |
| [docs/SECURITY.md](docs/SECURITY.md) | Before touching calls, auth, uploads, webhooks, personal data or prompts |
| [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md) | Before writing code |

If documents conflict: Security, then PRD, then Architecture, then Coding standards. Point out the conflict; do not pick silently.

## Never break these

1. **No evidence, no value.** Only the verification step may set `verified`.
2. **The model never writes a number or SQL.** Figures come from `query_metric`.
3. **No call without consent and the worker's gate.** Never retry a call whose outcome is unknown.
4. **No secrets or personal data** in the repo, logs, prompts or fixtures. The repo is public.
5. **Simulated data is labelled** "Simulated respondents" wherever results appear.
6. **Report measured results only.** Never tune on held-out calls or hide a failure.
7. **Everything here is written for this project.** Do not copy code, names or data from private projects.

## Ask the owner first

- Placing a real call or running anything that spends noticeable credits
- Pushing, publishing, deploying or submitting
- Deleting data or recordings
- Adding a dependency, a service or anything outside P0 scope
- Changing an invariant above

## How to work

1. Name the requirement (`FR-n`) you are working on. If there isn't one, ask why it is needed.
2. Build the thinnest version that works end to end, then improve it.
3. Test risky unknowns first (Architecture, section 13).
4. Run `make check`, then try the change in the app.
5. Say plainly what works, what doesn't and what you did not test.

After the feature freeze at 10 PM on 28 Dec, only fixes, docs and the demo.

## Commands

To be created on day 1. Update this table if they change.

| Command | Purpose |
|---|---|
| `make dev` | Run database, API, worker and frontend |
| `make check` | Format, lint, types, tests, secret scan |
| `make migrate` | Apply migrations |
| `make eval` | Produce `eval/report.md` |
| `make smoke-live` | Small paid check against Sarvam; places no calls |

## Sarvam AI

Before writing or changing code that calls Sarvam, read
https://docs.sarvam.ai/api/developer-tools/build-with-ai.md and look up each endpoint, parameter and model ID. Append `.md` to a docs URL for plain text. Do not rely on memory.

- Use the official `sarvamai` SDK for model APIs. Voice Agents endpoints use a small HTTP client.
- `api.sarvam.ai` uses `api-subscription-key`; `apps.sarvam.ai` uses `X-API-Key`.
- Current models: `saaras:v4`, `sarvam-105b`, `sarvam-prism`, `embeddinggemma-2`, `bulbul:v4-flash`.
- For timestamps, use `timestamp_granularity`, not `with_timestamps`.
- Retry only 429, 500, 502 and 503. A 402 means credits are exhausted, so stop.
- If the docs and API disagree, trust the API, note it in Architecture section 13, and tell the owner.
