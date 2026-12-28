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
20 test pull requests with an answer key: 15 with planted bugs (19 bugs in total) and 5 clean ones. The same agents review each one
in three ways. First baseline, one run, with `gemini-3.5-flash-lite`:

| The agents get | Bugs found | visible in the diff | needs other code | Missing tests found | Precision | Tokens per PR |
|---|---|---|---|---|---|---|
| only the diff | 58% (11/19) | 73% (8/11) | 38% (3/8) | 40% (6/15) | 100% (17/17) | 3,288 |
| + related code (RAG) | **84% (16/19)** | 82% (9/11) | **88% (7/8)** | 53% (8/15) | 100% (24/24) | 6,154 |
| + their own searches | **84% (16/19)** | 82% (9/11) | **88% (7/8)** | **87% (13/15)** | 94% (29/31) | 12,454 |

RAG finds the bugs you can only see by knowing the rest of the repo. Letting the agents search found no extra bugs here, but it found
more missing tests, for twice the tokens. It's a small set and the answers vary between runs, so treat small differences as noise.

```powershell
cd backend
python -m evals.run --name my-run      # about 25 minutes on the free Gemini tier, continues where it stopped
python -m evals.score my-run --details # the table, missed bugs and false alarms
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
