# Status

The claims pilot is being built from `docs/PLAN.md`.

## Built

- Phase 1, the backend's data: SQLite in `backend/undercover.db`, seeded from `data/` the first time the backend starts, and the read routes for claims, policies, claim history, the policy wording and handlers.
- Phase 2, the backend's workflow: `start_claim`, `record_step`, `decide_claim`, `pay_claim`, `sign_off_claim` and `get_instructions`. A payout over $1,000 moves the claim to `awaiting_signoff` and `pay_claim` refuses it with a 409 until a handler signs off, which releases the payment. The agent's instructions are in `backend/instructions.md`.
- Phase 3, the UnderCover Agent: `create_agent` with six tools that call the backend (`get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `decide_claim`, `pay_claim`). It runs on the instructions from `get_instructions`, and its runner records each tool call as a step on the claim.
- Phase 4, the dashboard: the queue with a count of claims in each state (`#/`), each claim in full with its decision, policy and earlier claims (`#/claims/CLM-1001`), and the agent's instructions, read only (`#/instructions`), in UnderCover's brand with light and dark modes.
- Phase 5, live steps and sign-off: the claim page polls every two seconds while a claim is waiting or in progress and lists the agent's steps as they arrive; the queue polls every five seconds. A claim waiting for sign-off shows the held payout, a choice of handler and a Sign off button. Playwright tests in `e2e/` run their own backend on port 8001 and dashboard on 5174 against `e2e/undercover-e2e.db`, reseeded each run, so they never touch the dev servers or database.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173
- `uv run -m backend.seed`: reset the database to the seed data
- `uv run -m agent`: work every waiting claim in queue order (needs the backend running)
- `uv run -m agent CLM-1001`: work one claim
- `npm run e2e`: the Playwright tests on their own servers and database
- `npm run check`: every check

`UNDERCOVER_DB` points the backend at a different database file.
