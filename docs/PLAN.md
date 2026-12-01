# Plan: the claims pilot

This plan builds the pilot in `docs/SPEC.md`: a backend that holds the claims queue, the UnderCover Agent that decides claims through the backend's API, and a dashboard where handlers watch the queue, read decisions and sign off large payouts.

It follows `docs/TECH_STACK.md`, `docs/CODE_STANDARDS.md`, `docs/PROCESS.md` and `docs/BRAND.md`, and builds on the skeleton in `docs/STATUS.md`.

## Approach

**The backend owns every rule.** The agent is a client of the API like the dashboard is. The $1,000 sign-off rule, the claim states and the payment block all live in the backend, so they hold whatever the model does. The agent can call `pay_claim` on a $2,400 claim and the backend refuses it.

**Claim states.** The seed data marks every claim `open`. The backend stores the four states the team asked for:

| State | Meaning | Moves to |
|---|---|---|
| `waiting` | In the queue, not started | `in_progress` when the agent starts it |
| `in_progress` | The agent is working on it | `decided`, or `awaiting_signoff` for an approval over $1,000 |
| `awaiting_signoff` | Approved over $1,000, payment held | `decided` when a handler signs off |
| `decided` | Finished | none |

**Payment is separate from the decision.** `decide_claim` records approve, decline or refer, the payout, the reasons and the policy section. `pay_claim` takes the amount, as the tech stack asks. It pays only an approved claim, only the approved payout, and only when the payout is $1,000 or less or a handler has signed off. A handler's sign-off releases the held payment. No real money moves: a payment is a row in the database.

**What the agent can see.** The agent's tools are `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `decide_claim` and `pay_claim`. It has no tool for sign-off. `get_claim_history` returns only the customer's earlier claims, not their address, phone or date of birth, because the agent doesn't need that personal data to decide. The backend never loads `data/evals/`, `data/security/` or `data/claims_manual.md`, so the agent can't reach them.

**The agent's instructions live in the backend.** They are in `backend/instructions.md`, served by `get_instructions`. The agent fetches them at the start of each run, and the dashboard shows the same text read only. One copy means what handlers read is what the agent uses.

**Steps are recorded by code, not by the model.** The agent's runner streams the agent and posts each tool call and its reply to the backend as a step, in plain words such as "Read policy POL-2001". The model can't skip or invent steps. The dashboard polls the claim while it is in progress and shows the steps as they arrive.

**Storage.** SQLite in `backend/undercover.db`, git-ignored, created and seeded from `data/` the first time the backend starts. `uv run -m backend.seed` resets it to the seed data. The environment variable `UNDERCOVER_DB` points at a different file, which the unit tests and the end-to-end tests use so they never touch the dev database. Money is stored in dollars rounded to cents.

**No new dependencies.** The dashboard switches pages with the URL hash (`#/`, `#/claims/CLM-1001`, `#/instructions`), which needs no router library for three pages. The backend uses the standard `sqlite3` module.

### The API

Every operation has an `operation_id`, a one-line docstring and only required inputs.

| Method and path | `operation_id` | Used by |
|---|---|---|
| `GET /api/health` | `health` | dashboard |
| `GET /api/claims` | `list_claims` | dashboard, agent runner |
| `GET /api/claims/{claim_id}` | `get_claim` | dashboard, agent |
| `GET /api/policies/{policy_id}` | `get_policy` | dashboard, agent |
| `GET /api/customers/{customer_id}/claim-history` | `get_claim_history` | dashboard, agent |
| `GET /api/policy-wording` | `get_policy_wording` | agent |
| `GET /api/instructions` | `get_instructions` | dashboard, agent runner |
| `GET /api/handlers` | `list_handlers` | dashboard |
| `POST /api/claims/{claim_id}/start` | `start_claim` | agent runner |
| `POST /api/claims/{claim_id}/steps` | `record_step` | agent runner |
| `POST /api/claims/{claim_id}/decision` | `decide_claim` | agent |
| `POST /api/claims/{claim_id}/payment` | `pay_claim` | agent |
| `POST /api/claims/{claim_id}/sign-off` | `sign_off_claim` | dashboard |

`get_claim` returns the claim with its story, items, documents, state, decision, payment and steps.

### What is out of scope

Following the spec's "Not for now": no claims manual, no sign-in, no real payments and no messages to customers. Scoring the agent against `data/evals/` is also left out: the process says not to open that folder unless asked, and the spec says the handlers use it to check the agent later.

## Phase 1: The backend's data

Build the database and the read side of the API.

- `backend/db.py`: the schema (claims, items, documents, policies, customers' claim history, handlers, decisions, payments, steps) and `seed()`, which loads `data/` and sets every claim to `waiting`.
- `backend/seed.py`: `uv run -m backend.seed` resets the database.
- Routes: `list_claims`, `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `list_handlers`.
- `.gitignore` gets `backend/*.db`.
- Tests with a temporary database for each test.

Success criteria:

- [x] `uv run -m backend.seed` prints that it loaded 25 claims, 50 policies, 49 customers and 3 handlers
- [x] `GET /api/claims` returns 25 claims in queue order, CLM-1001 first, every one `waiting`, each with its id, type, summary, amount claimed and state
- [x] `GET /api/claims/CLM-1001` returns the story, 3 items, 4 documents and `amount_claimed` 420.0
- [x] `GET /api/claims/CLM-9999` returns 404
- [x] `GET /api/policies/POL-2001` returns plan `premium`, the trip and the travelers
- [x] `GET /api/customers/CUS-3001/claim-history` returns CLM-0412 and no email, phone, address or date of birth
- [x] `GET /api/policy-wording` returns the wording, version 2026.1
- [x] A test shows no claim from `data/evals/` or `data/security/` is in the database, and nothing from the claims manual
- [x] A test checks that every route in `/openapi.json` has an `operation_id` and a summary
- [x] `npm run check:python` passes with coverage at 80% or above

## Phase 2: The backend's workflow and the payment rule

Build the operations that move a claim through its states, and the instructions.

- Routes: `start_claim`, `record_step`, `decide_claim`, `pay_claim`, `sign_off_claim`, `get_instructions`.
- `backend/instructions.md`: the agent's first instructions. Decide from the policy wording alone, read the claim, the policy, the history and the wording before deciding, work out the payout as section 10 of the wording describes, explain the decision in two or three sentences with the section it rests on, then pay an approved claim.
- Rules in the backend:
  - `start_claim` accepts a `waiting` or `in_progress` claim, so a run that stopped part way can be run again. Otherwise 409.
  - `decide_claim` takes `decision` (approve, decline or refer), `payout`, `reason` and `policy_section`, and only on an `in_progress` claim. An approval needs a payout above $0 and no more than the amount claimed; a decline or referral needs a payout of $0. An approval over the $1,000 limit in `data/company.json` goes to `awaiting_signoff`; anything else goes to `decided`.
  - `pay_claim` takes `amount`. It returns 409 unless the claim is approved, the amount equals the approved payout, it isn't paid yet, and the payout is within the limit or signed off.
  - `sign_off_claim` takes `handler_id`, only on an `awaiting_signoff` claim and only by a handler with `can_approve_over_limit`. It records who signed off and when, pays the held payout and moves the claim to `decided`.

Success criteria:

- [x] `GET /api/instructions` returns the text of `backend/instructions.md`
- [x] A test walks CLM-1001 through start, two steps, an approval of $420.00 and a payment of $420.00: the claim ends `decided` and paid
- [x] A test approves a claim for $2,400.00: it goes to `awaiting_signoff`, and `pay_claim` with $2,400.00 returns 409 with a message that it needs a handler's sign-off
- [x] A test signs that claim off as HND-01: it moves to `decided`, the payment of $2,400.00 is recorded with HND-01 and the time, and a second `pay_claim` returns 409
- [x] Tests show `pay_claim` returns 409 for a declined claim, a referred claim, and an amount that differs from the payout
- [x] Tests show `decide_claim` returns 409 on a `waiting` or `decided` claim and 422 for a decline with a payout, an approval of $0, or a payout above the amount claimed
- [x] Tests show `sign_off_claim` returns 404 for an unknown handler and 409 for a claim that isn't awaiting sign-off
- [x] `npm run check:python` passes with coverage at 80% or above

## Phase 3: The UnderCover Agent

Replace the hello-world agent with one that decides claims.

- `agent/main.py`: tools that call the backend (`get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `decide_claim`, `pay_claim`), each with a one-line docstring the model reads. A tool returns the backend's error message to the model on a 409 or 422, so the model sees why a payment was refused.
- `run(claim_id, thread_id)`: fetches the instructions from the backend, starts the claim, streams `create_agent` and records each tool call as a step, and returns the final reply. The model choice stays as it is: `openai/gpt-6-luna` at low reasoning effort, or `MODEL_NAME`.
- `agent/__main__.py`: `uv run -m agent` works every `waiting` claim in queue order; `uv run -m agent CLM-1001` works one claim. Each prints the claim id, the decision and the payout.
- Tests use the stub model and the backend's `TestClient` with a temporary database.

Success criteria:

- [x] A stub-model test runs CLM-1001 end to end: the agent reads the claim, policy, history and wording, approves $420.00 and pays it, and the claim ends `decided` with a step recorded for each tool call
- [x] A stub-model test has the agent approve a claim over $1,000 and then try to pay it: the tool returns the sign-off message, the claim stays `awaiting_signoff` and unpaid
- [x] A test shows the system prompt the agent runs with is the text from `get_instructions`
- [x] A test shows the agent's tools are exactly the six above, with no sign-off tool
- [x] A test of `uv run -m agent`'s queue mode, with `run` stubbed, works only the `waiting` claims, in order
- [x] With the dev servers running and `OPENROUTER_API_KEY` set, `uv run -m agent CLM-1001` prints a decision with a payout and a reason, and `GET /api/claims/CLM-1001` shows the decision and its steps (one real model call, a few cents, or free with `MODEL_NAME=openrouter/free`)
- [x] `npm run check:python` passes with coverage at 80% or above

## Phase 4: The dashboard's queue and claim pages

Replace the hello-world page with the handlers' screens, in UnderCover's brand.

- `dashboard/src/api.ts`: typed functions and types for the API, no `any`.
- The queue (`#/`): every claim with its id, customer story summary, type, amount claimed, state and payout. A count of claims in each state at the top. State labels in plain words: Waiting, In progress, Waiting for sign-off, Decided, colored Sea Green, Marigold, Coral and Cerulean as the brand says for side-by-side states.
- The claim (`#/claims/CLM-1001`): the story, items and documents; the policy and the claim history; the decision, payout, reasons and policy section; the payment and who signed off.
- The instructions (`#/instructions`): the agent's instructions, read only.
- Brand: Instrument Sans, Instrument Serif and JetBrains Mono from Google Fonts; amounts and ids in JetBrains Mono; money as $1,250.00; light and dark modes from the system setting; rounded panels with no outline.
- Vitest tests with `fetch` stubbed.

Success criteria:

- [x] Vitest tests cover the queue, the claim page, the instructions page and the money format, and `npm run check:ts` passes with coverage at 80% or above
- [x] In the browser (with Playwright scripts, as the Playwright MCP server isn't installed), the queue shows 25 claims, all Waiting, and the state counts
- [x] Clicking CLM-1001 opens its page with the story, the 3 items, the 4 documents and the policy
- [x] The instructions page shows the text from `backend/instructions.md` with no way to edit it
- [x] Screenshots in light and dark mode match `docs/BRAND.md`: the three fonts, the surfaces, no one-edge borders and no lines across the top

## Phase 5: Live steps and sign-off

Show the agent working, and let a handler release a held payment.

- The claim page polls the claim every two seconds while it is `in_progress` and shows each step as it arrives, then stops polling.
- The queue polls every five seconds, so states change while the agent works the queue.
- On a claim `awaiting_signoff`, the page shows the held payout, a choice of handler and a Sign off button. After sign-off it shows the payment and the handler.
- Playwright tests in `e2e/` against their own database (`UNDERCOVER_DB` in `playwright.config.ts`, reseeded before the run). The tests play the agent's part by calling the API directly, so they never call a model.

Success criteria:

- [x] Vitest tests cover polling, the steps list and the sign-off form, and `npm run check:ts` passes with coverage at 80% or above
- [x] An e2e test starts a claim, posts steps through the API and sees them appear on the claim page without a reload
- [x] An e2e test approves a claim for over $1,000 through the API, sees Waiting for sign-off in the queue, signs it off as Dana Whitfield on the claim page, and sees Decided with the payment and her name
- [x] An e2e test shows a declined claim with its reasons and policy section, and no sign-off control
- [x] `npm run e2e` passes and leaves the dev database untouched
- [x] In the browser with the Playwright MCP server, while `uv run -m agent CLM-1002` runs, the claim page shows the steps arriving and the decision at the end

## Phase 6: The pilot end to end

Run the whole queue with the real agent and hand over.

- `docs/STATUS.md`: what's built, how to run it (`npm run dev`, `uv run -m backend.seed`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`) and the known limits.
- A short root README section on running the pilot, if the README doesn't already point to `docs/STATUS.md`.

Success criteria:

- [ ] `uv run -m backend.seed` then `uv run -m agent` works all 25 claims and prints a decision for each (about 25 model calls; with `MODEL_NAME=openrouter/free` it is free but may hit the daily limit)
- [ ] `GET /api/claims` shows no claim `waiting` or `in_progress`; every approval over $1,000 is `awaiting_signoff` and unpaid
- [ ] In the browser, the queue shows every claim's state and payout, and a decided claim shows a two or three sentence reason and a policy section
- [ ] `docs/STATUS.md` lists every command above and each one works as written
- [ ] `npm run check` passes: ruff, pyright, pytest, ESLint, Prettier, tsc, vitest and Playwright
