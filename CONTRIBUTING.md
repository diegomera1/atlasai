# Contributing to AtlasAI

Start with the English or Spanish README and the architecture decision records. Open a focused branch. Describe the failing case first, then implement the smallest change that fixes it. Include a negative test and a short note on the tradeoff. Keep user-facing changes keyboard accessible, verify a narrow viewport, and use fictional fixtures.

## Local gates

Run `uv sync --frozen`, `npm ci --ignore-scripts`, `npm run lint`, `uv run --frozen python -m pytest -q`, `npm test` and `npm run e2e`. Keep the frozen evaluation sets unchanged for a comparable run. Add a separate labeled run when a model, prompt or corpus changes.

Keep lockfiles in sync. Use a separate database or local state for tests. Never run cleanup scripts against shared resources. Document any AI assistance, the code you inspected yourself, the checks you ran, and what remains unverified. Commit messages should describe an actual change. Do not publish packages, data or deployments from CI.
