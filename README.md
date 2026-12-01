# UnderCover Claims

A claims platform for UnderCover, a fictional travel insurer. The UnderCover Agent reads each claim, the customer's policy and claim history and the policy wording, then approves, declines or refers it, works out the payout and explains the decision. Handlers watch the queue and the agent's steps live in a dashboard, and sign off any payout over $1,000, which the backend holds until they do.

- `backend/`: FastAPI and SQLite; every business rule, including the sign-off block on payments
- `agent/`: LangChain `create_agent` on OpenRouter, reaching claims only through the backend's API
- `dashboard/`: React, Vite and TypeScript
- `e2e/`: Playwright tests

Built as my project on the AI FDE course. See `docs/STATUS.md` for what's built and how to run it, and `docs/SPEC.md` for the requirements.

## Run it

```
uv sync
npm install
npm run dev
uv run -m agent
```

Put `OPENROUTER_API_KEY` in `.env`. `npm run check` runs every check.
