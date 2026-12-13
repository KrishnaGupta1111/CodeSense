# CodeSense: AI Pull Request Reviewer

An AI code reviewer for GitHub pull requests. Three specialist agents (Security, Correctness, Testing) review the changed code
using RAG over the whole codebase. They post findings with suggested fixes to a dashboard and to the PR.

Design docs: [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Database](docs/DATABASE.md) ·
[API](docs/API.md) · [Decisions](docs/DECISIONS.md)

> Status: prototype in progress (Step 1: setup).

## Prerequisites
Python 3.13, Docker (with Compose), Git.

## Run locally

```powershell
# 1. Config: copy the example and fill in values (at least the database ones)
copy .env.example .env

# 2. Database: Postgres + pgvector in Docker (host port 5435)
docker compose up -d
docker compose ps            # wait until db shows "healthy"

# 3. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/health to see `{"status":"ok","database":"ok"}`. Interactive API docs are at http://localhost:8000/docs.

## Project layout
```
backend/app/     FastAPI app (main.py, config.py, db.py)
db/init/         SQL run once when the database is first created (enables pgvector)
docs/            Design docs
docker-compose.yml, .env.example
```
