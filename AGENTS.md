# Anueron: Working Rules

Anueron is a voice agent that does a small business's phone work. It makes and answers calls, records what was said, and prepares orders and other actions for a person to approve. **AI proposes, people approve, and every detail has a voice behind it.**

These rules apply to people and AI coding agents.

| Read | When |
|---|---|
| [docs/PRD.md](docs/PRD.md) | Before starting any feature |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Before changing structure, data or an integration |
| [docs/SECURITY.md](docs/SECURITY.md) | Before touching calls, keys, auth, approvals, webhooks, personal data or prompts |
| [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md) | Before writing code |

If documents conflict: Security, then PRD, then Architecture, then Coding standards. Point out the conflict; do not pick silently.

## Never break these

1. **No approval, no change.** Orders and call-driven stock changes need a person's approval. Models, callers and WhatsApp replies cannot approve.
2. **No evidence, no value.** Only the verification step may set `verified`.
3. **Keys stay on the server.** Never in the repo, frontend, logs, prompts or chat.
4. **New use case, new playbook.** The core has no code for one business or product.
5. **The model never writes a number or SQL.** Figures come from `query_metric`.
6. **No outbound call without consent and the worker's gate.** Never retry a call or message whose outcome is unknown.
7. **No personal data** in the repo, logs or fixtures.
8. **Simulated data is labelled** "Simulated respondents" wherever results appear.
9. **Report measured results only.** Never tune on held-out calls or hide a failure.
10. **Everything here is written for this project.** Do not copy code, names or data from private projects.

## Ask the owner first

- Placing a real call, sending a real message, or spending noticeable credits
- Making the repo public, deploying or submitting
- Deleting data or recordings
- Adding a dependency, service, action type or anything outside P0 scope
- Changing an invariant above

## How to work

1. Name the requirement (`FR-n`) you are working on. If there isn't one, ask why it is needed.
2. Build the thinnest version that works end to end, then improve it.
3. Test risky unknowns first (Architecture, section 14).
4. Run `make check`, then try the change in the app.
5. Say plainly what works, what doesn't and what you did not test.

After the feature freeze at 10 PM on 28 Dec, only fixes, docs and the demo.

## Commands

All of these work except `make smoke-live`, which is not written yet.

| Command | Purpose |
|---|---|
| `make hooks` | Turn on the secret-scanning Git hooks (run once after cloning) |
| `make secrets` | Scan the full history and working files for secrets |
| `make dev` | Run database and API |
| `make web` | Run the screens on http://localhost:5173 |
| `make worker` | Run background jobs |
| `make check` | Format, lint, types, tests, secret scan |
| `make migrate` | Apply migrations |
| `make eval` | Produce `eval/report.md` |
| `make eval-consultant` | Ask the real model the newest 20 fixed questions; costs a few rupees |
| `make smoke-live` | Small paid check against Sarvam; places no calls |

## Sarvam AI

Before writing or changing code that calls Sarvam, read
https://docs.sarvam.ai/api/developer-tools/build-with-ai.md and look up each endpoint, parameter and model ID. Append `.md` to a docs URL for plain text. Do not rely on memory.

- Use the official `sarvamai` SDK for model APIs. Voice Agents endpoints use a small HTTP client.
- `api.sarvam.ai` uses `api-subscription-key`; `apps.sarvam.ai` uses `X-API-Key`.
- Browser calls use `@sarvam/voice-agents-sdk` with an empty `apiKey` and our proxy as `baseUrl`.
- Current models: `saaras:v4`, `sarvam-105b-conversations`, `sarvam-prism`, `embeddinggemma-2`, `bulbul:v4-flash`.
- For timestamps, use `timestamp_granularity`, not `with_timestamps`.
- Retry only 429, 500, 502 and 503. A 402 means credits are exhausted, so stop.
- If the docs and API disagree, trust the API, note it in Architecture section 14, and tell the owner.
