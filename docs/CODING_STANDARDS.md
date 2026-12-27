# Anueron: Coding Standards

Tools enforce what they can. Review covers the rest. Security rules live in [SECURITY.md](SECURITY.md).

## 1. Principles

1. **Simple first.** Add an abstraction on the second real use, not the first.
2. **Make wrong states impossible** using types and database constraints before runtime checks.
3. **Fail visibly.** An honest error is better than a plausible wrong value.
4. **Code decides, models suggest.** Anything a rule can check, a rule checks.

## 2. Python

- Python 3.12, managed with `uv`. `ruff` formats and lints; `mypy --strict` checks `app/`.
- Type every function. Avoid `Any`; where a library forces it, convert to a typed model at once.
- Use Pydantic at boundaries (HTTP, webhooks, model output, config) and frozen dataclasses inside.
- Keep business words such as "order" out of `playbooks`, `evidence` and `actions`. If the core needs an `if playbook == ...`, the design is wrong.
- Use `StrEnum` for states and statuses, never bare strings.
- Use `async` for I/O. Move CPU work, such as audio splitting, to a thread.
- Every network call has an explicit timeout.
- Never use bare `except:` or swallow an exception. Catch specific errors and either handle or re-raise with context.
- Read config only through `core/config.py`. No `os.environ` elsewhere.
- Aim for functions under 40 lines and files under 400. Split by responsibility, not to hit a number.

```python
# Good: typed, explicit, and failure is a value the caller must handle
async def verify_answer(candidate: Candidate, exchange: Exchange) -> Verdict:
    if not quote_matches(candidate.quote, exchange):
        return Verdict.needs_review(Reason.QUOTE_NOT_FOUND)
    ...

# Bad: hides failure and invents a default
def get_quantity(data):
    try:
        return float(data["quantity"])
    except:
        return 0
```

## 3. Layers

`route → service → repository or Sarvam client`

- **Routes** validate, authorise, call one service and map the response. No business logic.
- **Services** hold rules and own the transaction.
- **Repositories** hold queries and never commit.
- **`sarvam/`** is the only package that calls Sarvam. It owns auth, timeouts, retries, usage logging and error mapping.
- Never hold a database transaction open during a network call.

## 4. Database

- Change the schema only through Alembic migrations. Never edit one that has been deployed.
- Enforce invariants with `NOT NULL`, `CHECK`, `UNIQUE` and foreign keys.
- Units belong in names: `start_ms`, `cost_paise`, `credit_days`.
- Store UTC; convert to IST only for display and calling hours.
- Avoid N+1 queries. Add an index when a real query needs it.

## 5. Working with models

- Prompts are files in `backend/prompts/`, named like `extract_answers.v3.md`. Save the version with every result.
- Never edit a prompt version after it is used in a reported evaluation. Create a new one.
- Always set `model`, `max_tokens` and `temperature`. Model IDs live in config.
- Use JSON schema output, then validate it again with Pydantic. Never extract JSON with a regex.
- Check `finish_reason` before parsing.
- Separate instructions from data. Mark transcripts clearly as untrusted.
- A prompt change needs a tuning-set result in the commit message.
- Check Sarvam's current docs before using an endpoint or parameter. Do not rely on memory.

## 6. TypeScript and React

- `strict` mode, with no `any` and no non-null `!`. ESLint and Prettier run in CI.
- Generate API types from the OpenAPI schema; do not write them by hand.
- Keep server data in TanStack Query and local state in components. No global store.
- Every data view handles loading, empty, error and success.
- Accessibility: real buttons, labels, visible focus, full keyboard use. Status always has text or an icon as well as colour.
- Check at 375 px and 1440 px. Hindi text must not clip.
- Keep user-facing strings in one file.

## 7. Errors and logs

- Raise typed domain errors; one handler maps them to HTTP responses.
- User messages say what happened and what to do next. Technical detail goes to logs under the same `request_id`.
- Log events, not sentences: `call.dialed call_id=... attempt=1`.
- `ERROR` means someone should act. Expected outcomes, such as no answer, are `INFO`.

## 8. Tests

Test behaviour where a mistake would hurt. There is no coverage target.

| Must be tested | Example cases |
|---|---|
| Call gate | No consent, withdrawn, suppressed, 6:59 PM and 7:00 PM, cap reached, kill switch |
| Dialing | Timeout becomes `dial_unknown`; no second request |
| Playbooks | All three run; a fourth from a test file; removing approval is rejected; published versions cannot change |
| Approval | Double click, stale version, two managers at once, last item in stock, crash before commit |
| WhatsApp | Nothing sent before approval; unclear timeout is not resent; missing credentials show a preview |
| Webhook | Forged nonce, duplicate, arrives before `attempt_id` is saved |
| Verification | Wrong ID, altered quote, agent-only evidence, "haan" to a read-back, "10... no, 12", unknown product, missing unit |
| Hindi numbers | `अठारह`, `18`, `१८`, `eighteen`, `साढ़े सात`, `डेढ़` |
| Consultant | Digit outside a placeholder, unknown reference, `n < 5`, unanswerable question |
| Daily summary | Counts add up; 11:59 PM and midnight IST; "So far" and "Final"; `n < 5`; matches the consultant |
| Access | Every route against owner, manager, demo, voice agent and anonymous |
| Export | Formula injection, Hindi text, links |

- Use `pytest` with a real PostgreSQL container. Do not mock the database.
- Fake Sarvam at the client interface, using recorded and scrubbed response shapes.
- CI never calls a paid API or places a call. Live checks run by hand with `make smoke-live`.
- Every bug fix adds a test that fails without it.
- One Playwright test covers the demo path: open a proposal, hear a clip, approve it, see stock change.

## 9. Dependencies

Before adding one, ask whether the standard library or about 30 lines of code would do. Check maintenance and licence. Do not add LangChain or a similar framework: we have two tools and one loop, and need to see exactly what is sent.

## 10. Git

- Work in short branches; keep `main` deployable.
- Conventional commits: `feat(evidence): play clip for a verified answer`. Say why in the body when it is not obvious.
- One logical change per commit. Commit real progress daily; never pad the history.
- No commented-out code. A `TODO` names a requirement or issue.

## 11. Comments and docs

Comment on **why**: constraints, odd API behaviour, rejected options. Do not restate the code. Update the architecture doc in the same commit as a design change.

## 12. Definition of done

- [ ] Meets its acceptance criteria in the PRD
- [ ] `make check` passes: format, lint, types, tests, secret scan
- [ ] Failure cases handled and tested
- [ ] No personal data in code, logs or fixtures
- [ ] Tried in the running app, not only in tests
- [ ] Docs updated if behaviour or design changed

## 13. Correct as it grows

1. **Measure first.** Before a change for speed, time it with 10,000 calls in one business and 200 other businesses. Put the figures before and after in the pull request. No figures, no change.
2. **One business never holds up another.** No loop, lock or failure may make the rest wait, except the lock on spending and on the one phone line.
3. **Saved data outlives its rules.** Before a check gets stricter, ask what happens to rows saved under the old one. Reading them for display or deletion must still work.
4. **Every job can stop and start again.** It may be cut off at any point and run twice, or at the same time as another job of the same call.
5. **Releases overlap.** The old and the new version run side by side for a moment, and a rollback is possible. Neither may break on what the other one saved.
6. **Prove a fix.** Its test fails without the change. For what a person sees, use it in the app too, also with nothing, too much and a failed request.
