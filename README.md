# CodeSense: AI Pull Request Reviewer

An AI code reviewer for GitHub pull requests. Three specialist agents (Security, Correctness, Testing) review the changed code
using RAG over the whole codebase. They post findings with suggested fixes to a dashboard and to the PR.

Design docs: [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Database](docs/DATABASE.md) ·
[API](docs/API.md) · [Decisions](docs/DECISIONS.md)

> Status: working prototype. Opening or updating a PR starts a review, and the findings appear as comments on the PR.

## Prerequisites
Python 3.13, Node 24, Docker (with Compose), Git, a Gemini API key and a registered GitHub App.

## Run locally

```powershell
# 1. Config: copy the example and fill in values (database, Gemini, GitHub App)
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

Then, the first time and after pulling new migrations, create or upgrade the database tables (still in `backend/`):
```powershell
alembic upgrade head
```

Open http://localhost:8000/health to see `{"status":"ok","database":"ok"}`. Interactive API docs are at http://localhost:8000/docs.

```powershell
# 4. Dashboard (in a second terminal)
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 and click **Sign in with GitHub**. Always use `localhost`, not `127.0.0.1`, because cookies treat them as different sites.

### Automatic reviews (webhooks)
GitHub can't reach `localhost`, so in development [smee.io](https://smee.io) forwards its webhooks. Set the same smee URL and
webhook secret in the GitHub App settings and in `.env`, then run this in a third terminal:
```powershell
npx smee-client --url <SMEE_URL> --target http://localhost:8000/webhooks/github
```
Now every new PR, and every push to an open PR, is reviewed automatically.

## Evals: does it find real bugs?
Test pull requests with an answer key, reviewed by the same agents the app uses (`gemini-3.5-flash-lite`).

**What does RAG add?** 20 pull requests: 15 with planted bugs (19 bugs) and 5 clean ones, one run per mode:

| The agents get | Bugs found | visible in the diff | needs other code | Missing tests found | Precision | Tokens per PR |
|---|---|---|---|---|---|---|
| only the diff | 63% (12/19) | 82% (9/11) | 38% (3/8) | 40% (6/15) | 100% (18/18) | 3,288 |
| + related code (RAG) | **84% (16/19)** | 82% (9/11) | **88% (7/8)** | 53% (8/15) | 100% (24/24) | 6,154 |

**How good is the whole app?** (RAG + the agents' own searches, two runs)

| Pull requests | Bugs found | visible in the diff | needs other code | Missing tests found | Precision | Tokens per PR |
|---|---|---|---|---|---|---|
| the same 20 | 87% (33/38) | 82% (18/22) | 94% (15/16) | 83% (25/30) | 97% (58/60) | 11,635 |
| 10 harder, unseen ones (14 bugs) | 54% (15/28) | 86% (12/14) | 21% (3/14) | 75% (12/16) | 87% (26/30) | 12,723 |

The unseen set was written separately, to check that changes don't only fit the first 20. It shows the weak spot: bugs that need
several steps through other files, like a changed password hash that locks out existing users. Both sets are small and answers vary
between runs, so small differences are noise.

```powershell
cd backend
python -m evals.run --name my-run                 # on the free Gemini tier, continues where it stopped
python -m evals.run --name my-run --set holdout   # the unseen pull requests
python -m evals.score my-run --details            # the table, missed bugs and false alarms
```

## Project layout
```
backend/app/     FastAPI app
  auth.py, repos.py          sign-in, repo and PR lists
  webhooks.py, reviews.py    start reviews (GitHub webhook or dashboard button), post the results
  graph.py, reviewer.py      LangGraph workflow, agent prompts and agent loop
  indexer.py, search.py      RAG: Tree-sitter chunks, embeddings, hybrid search
  diff.py, github.py         diff filtering, GitHub API calls
backend/evals/   Test pull requests with answer keys, runner and scorer
backend/alembic/ Database migrations
frontend/        Next.js dashboard (TypeScript + Tailwind)
db/init/         SQL run once when the database is first created (enables pgvector)
docs/            Design docs
docker-compose.yml, .env.example
```
