# Contributing to Novaro AI

## Branch flow

| Branch | Purpose |
|--------|---------|
| `main` | Stable, deployable |
| `dev` | Active development — open PRs target `main` from here |

```bash
git checkout dev
# make changes, commit, push
git checkout main && git merge dev   # when ready to release
```

## Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB (local or Atlas)
- Copy env files: `cp backend/.env.example backend/.env` and `cp frontend/.env.example frontend/.env.local`

Generate local secrets:

```bash
cd backend && .venv/bin/python scripts/gen_secrets.py
```

## Run locally

```bash
# Backend (port 8000)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (port 3000)
cd frontend
npm install
npm run dev
```

Demo login (after seed): `chaudharykuldip453@gmail.com` / `Kuldip@1027`

Seed demo data (**dev only**):

```bash
cd backend && ENV=dev .venv/bin/python -m app.seed
```

## Tests

```bash
# Backend — all unit/integration tests (+ coverage report)
cd backend && .venv/bin/python -m pytest tests/ -v --cov=app --cov-report=term-missing

# Frontend — Playwright e2e (backend must be running + seeded)
cd backend && ENV=dev .venv/bin/python -m app.seed
cd backend && .venv/bin/uvicorn app.main:app --port 8000 &
cd frontend && npx playwright install chromium && npm run test:e2e

# Lint
cd frontend && npm run lint && npm run build
cd backend && .venv/bin/python -m compileall app
```

CI runs on every push to `main` and `dev` via `.github/workflows/ci.yml`.

## Before committing

1. Never commit `.env`, `SECRETS.md`, or real API keys.
2. Run `pytest tests/` — all tests must pass.
3. Use clear commit messages: `feat:`, `fix:`, `chore:`, `test:` prefixes.
4. Do not weaken CRM or AI safety (no auto-send/spend without `ai_proposals` approval).

## Integration status

On backend boot, check logs for the `Integration status` table (`LIVE` vs `MOCK` per provider). See `backend/.env.example` for every variable and `SECRETS.md` (local, git-ignored) for where to obtain external keys.
