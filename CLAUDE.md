# AI PR Reviewer — Project Context

This file is the single source of truth for the project. Read it fully before doing anything.

## About the developer
- Fresher with 2–3 software internships (MERN stack, Python/FastAPI).
- Targeting **AI Engineer, GenAI Engineer and Agentic AI Engineer** roles. This is the main resume project.
- Main goal: **understand how to build multi-agent systems and RAG**, well enough to explain every decision to a recruiter.
- Machine: Windows 11, Python 3.13, Node 24, Docker 29, Git. Editor: Antigravity + Claude Code.

## How to work with me (important)
1. **One step at a time.** Build only the current step. Do not jump ahead or scaffold future steps.
2. **Explain before coding.** Before each step, explain in simple language what we are building, the key concept, and why. Keep it concise.
3. **Wait for my approval** before starting each new step.
4. **Keep it simple.** No technology, abstraction or file that the current step doesn't need. Don't add anything outside this plan without asking.
5. **Explain decisions** so I can answer "why this over that?" in interviews. When a real decision is made, add one line to the Decisions log below.
6. **Tell me how to run and test** what was built at the end of each step.
7. The plan is locked. Don't redesign it. If something truly doesn't work, explain the problem and propose the smallest fix.
8. Teach While Building: I want to learn AI Engineering through this project. Whenever we introduce a new concept, library, design pattern, or AI technique, explain what it is, how it works, and why we are using it. Don't assume I already understand the underlying concepts.

## What we're building
An **AI code reviewer for GitHub pull requests** (similar to CodeRabbit), for Python, JavaScript and TypeScript code.
When a PR is opened, 3 specialist AI agents review the changed code using RAG over the whole codebase,
find problems, and suggest fixes. Results appear **on our dashboard** and **as comments on the GitHub PR**.

## Architecture
```
GitHub (PR opened) ──webhook──► FastAPI backend ◄──── Next.js dashboard
                                     │
                                     ├─ GitHub API (repos, PRs, diffs, files, post comments)
                                     ├─ RAG index: Tree-sitter chunks → Gemini embeddings → Postgres + pgvector
                                     └─ LangGraph review workflow:

   prepare_context ──► Security agent     ┐
   (PR diff +          Correctness agent   ├─ run in parallel ──► merge_results ──► save to DB
    hybrid RAG)        Testing agent       ┘                                       ├─► dashboard
                       (each has a search_codebase tool = Agentic RAG)            └─► GitHub PR comments
```

- `prepare_context` and `merge_results` are **plain Python functions (graph nodes), not LLM agents**.
  - `prepare_context`: fetches the PR diff and runs RAG retrieval **once**, shared by all agents.
  - `merge_results`: combines the 3 findings lists, removes duplicates, sorts by severity. No LLM call.
- Only the 3 agents use the LLM.

## The 3 agents
| Agent | Finds |
|---|---|
| Security | Injection (SQL/command), auth/authorization gaps, exposed secrets, unsafe input handling |
| Correctness | Bugs, logic errors, edge cases, missing error handling, broken callers, obvious performance bugs |
| Testing | Missing tests for changed code, missing edge-case tests, weak assertions |

Each agent returns **structured output (Pydantic)**: a list of findings, each with
`file`, `line`, `severity` (high/medium/low), `title`, `explanation`, `suggested_fix` (code).

## RAG design
1. **Normal RAG (Step 4):** index the repo. Tree-sitter splits code into functions/classes (chunks with file path +
   line numbers) → Gemini embeddings → stored in Postgres with pgvector. In `prepare_context`, retrieve code related to
   the changed functions and pass it to the agents along with the diff.
2. **Hybrid search (Step 4):** combine Postgres full-text keyword search + pgvector similarity search, merged with
   Reciprocal Rank Fusion (RRF). Keyword search finds exact names; vectors find similar meaning.
3. **Agentic RAG (Step 5):** each agent also gets a `search_codebase(query)` tool to fetch more context when it
   needs it (e.g. the Testing agent searching for existing tests). Limit: max 3 tool calls per agent.

## Tech stack
| Part | Choice | Why |
|---|---|---|
| Frontend | Next.js + TypeScript + Tailwind | Industry standard; builds on my React knowledge |
| Backend | FastAPI (Python) | AI ecosystem is Python; async; quick to build |
| LLM | Gemini (free-tier key) via `langchain-google-genai` | Key I have; long context. Model name comes from `.env`, never hardcoded. Dev model: `gemini-3.5-flash-lite` |
| Embeddings | Gemini embedding model | Same provider, one key. Model name from `.env` |
| Orchestration | LangGraph | Shared state, parallel agents, explicit control flow |
| LLM integration | LangChain (only `langchain-core` + `langchain-google-genai`: model wrapper, `@tool`, structured output) | Thin layer; no chains, AgentExecutor or LangChain retrievers. RAG code is written by us |
| Code parsing | Tree-sitter | Chunks by function/class instead of random text |
| Database | PostgreSQL + pgvector (Docker locally) | One DB for app data and vectors |
| GitHub integration | **GitHub App** (not a plain OAuth app) | One app does user login, webhooks and posting comments as a bot |
| Long tasks | FastAPI background task + status polling from the dashboard | Reviews take 30–60s; UI stays responsive |
| Local webhooks | smee.io | Forwards GitHub webhooks to localhost |

## GitHub App setup
- Permissions: Contents **read**, Pull requests **read & write**, Metadata **read**. Nothing else.
- Subscribe to the `pull_request` event (opened, synchronize).
- Dashboard login uses the GitHub App's user authorization flow ("Sign in with GitHub").
- Comments are posted as a PR review with event **"COMMENT" only**. The bot must never approve, request changes or merge.

## Basic safety rules (even in the prototype)
- All secrets (Gemini key, GitHub App private key, client secret, webhook secret) go in `.env`, which is in `.gitignore`. Provide `.env.example`.
- Verify the webhook HMAC signature (`X-Hub-Signature-256`) on the raw body before processing.
- Never execute code from the reviewed repository.
- Reply to webhooks quickly; do the review in the background.

## Code style (the repo is read by recruiters)
- Write plain, simple, readable Python/FastAPI and TypeScript. Prefer the obvious version over clever tricks
  (e.g. select → if None → create, not dialect-specific upserts). Keep industry practices (Alembic, typed models, etc.).
- Comments: few, short, lowercase, written like a developer's own notes. Only explain *why* something non-obvious is done.
  No long docstrings, no tutorial-style explanations, no references like "see docs §4" in code. Teaching goes in chat, not in code.
- No new file, folder or tool without saying why it's needed first.
- Before writing frontend code, check `frontend/node_modules/next/dist/docs/` (Next.js 16 has breaking changes).

## Git workflow
- `main` always works. Every change goes on a short-lived branch → Pull Request → merge into `main`.
- The user runs git commands themselves; Claude suggests the exact commands.
- Small CLAUDE.md/docs-only changes are not pushed on their own: they ride along in the next feature branch as a separate `docs:` commit.
- **Branch names:** `type/short-description`, lowercase, hyphens. Types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`.
  One feature per branch (bigger steps are split into 2–3 PRs). Never use "step-N" in branch names, commit messages or PR titles.
- **Commit messages (Conventional Commits):** `type: what changed`, present tense, imperative
  (e.g. `feat: add GitHub sign-in with server-side sessions`). No "Step 2 done" or "updated files".
- Planned branches:
  | Step | Branches (one PR each, in order) |
  |---|---|
  | 2 | `feat/github-oauth-login` → `feat/repo-and-pr-listing` |
  | 3 | `feat/diff-fetching-and-filtering` → `feat/single-agent-review` |
  | 4 | `feat/treesitter-code-indexing` → `feat/hybrid-search-rrf` |
  | 5 | `feat/langgraph-review-workflow` → `feat/agentic-codebase-search` |
  | 6 | `feat/post-inline-review-comments` |
  | 7 | `feat/pr-webhook-auto-review` |

## Prototype build steps
0. **Design docs (before any code):** create lightweight docs in `docs/` (a few pages each, diagrams in Mermaid):
   `PRD.md` (problem, users, goals, prototype features, out of scope, success criteria),
   `ARCHITECTURE.md` (system diagram, review-flow sequence diagram, LangGraph graph, RAG pipeline, tech trade-offs),
   `DATABASE.md` (ER diagram + table descriptions), `API.md` (backend endpoints + webhook),
   `DECISIONS.md` (decision records: chose X over Y because…). Keep them updated as the code changes.
1. **Setup:** project structure, FastAPI app, Postgres + pgvector via Docker Compose, `.env`, register the GitHub App (guide me through it).
2. **Dashboard:** Sign in with GitHub → list repos → list a repo's open PRs.
3. **First working review:** a single LLM agent reviews the PR diff only; results are saved and shown on the dashboard. (End-to-end works here.)
4. **RAG:** Tree-sitter chunking → embeddings → pgvector + full-text → hybrid search; add retrieved context to the review.
5. **Multi-agent + Agentic RAG:** LangGraph with `prepare_context` → Security, Correctness, Testing (parallel, each with `search_codebase`) → `merge_results`.
6. **Post to GitHub:** findings appear as inline PR review comments with suggested fixes.
7. **Webhooks:** new or updated PRs are reviewed automatically.

## Token optimization (build each item in its step, not earlier)
Based on how real reviewers (Cloudflare, PR-Agent, CodeRabbit, Greptile) keep costs low. Target: ~25K–45K tokens per typical PR.
1. **File filtering (Step 3):** skip lockfiles, binaries/images, generated/minified files, and deletion-only hunks.
2. **Diff hunks only + token budget (Step 3):** send changed hunks with ~3 lines of context, not whole files. Add files
   until a token budget is reached; list remaining files by name only.
3. **Cache-friendly prompt order (Step 3):** fixed instructions first → shared PR context → agent-specific part last.
   No dates, IDs or other changing values at the start of prompts.
4. **Precise RAG (Step 4):** first include definitions and callers of the changed functions (Tree-sitter), then fill the
   rest with hybrid search results (top few chunks only). Better first context means fewer agentic searches.
5. **Simple rule-based risk tiers (Step 5), no LLM:** small/docs-only PRs → agents run without the search tool;
   skip the Testing agent if no code changed; always run Security when sensitive files (auth, DB, config) change.
- Later: model routing (cheaper Gemini model for easy checks), incremental reviews on new commits, measure with LangSmith.

## Later (NOT in the prototype; don't build until asked)
Evals (benchmark PRs, precision/recall), observability (LangSmith), guardrails (prompt-injection defence,
secret redaction), human-in-the-loop approval, feedback memory (👍/👎), verifier agent, job queue (Redis),
MCP server, BYOK, deployment, CI, demo video.

## Decisions log
- GitHub App instead of OAuth App: login + webhooks + bot comments in one; fine-grained permissions.
- 3 agents (Security, Correctness, Testing): testing issues are concrete and measurable; maintainability comments are subjective and noisy.
- prepare_context / merge_results are plain functions: no repeated retrieval, no extra LLM calls.
- Normal RAG first, then Agentic RAG: reliable baseline before letting agents search on their own.
- Postgres + pgvector instead of a separate vector DB: one database, simpler.
- Redis, queues, MCP postponed until the prototype works.
- Token optimizations copied from production reviewers (file filtering, diff-only, token budget, cache-friendly prompts,
  precise RAG, rule-based risk tiers). Our coordinator → specialists → dedupe design matches Cloudflare's production reviewer.
- Index a repo on its first review; store the indexed commit SHA and re-index only if the default branch moved: no wasted embedding calls.
- merge_results dedupes findings of different agents: same file, ≤3 lines apart, ≥45% shared words (the old "same line" rule deleted
  real bugs, found by the evals); a Testing finding never duplicates a bug; most severe kept, ties → security > correctness > testing. Deterministic and free, no LLM needed.
- Server-side sessions: cookie holds only a random session id; the user's GitHub token never reaches the browser.
- Unique (repo, PR, head_sha) on reviews: duplicate webhook deliveries or double clicks don't trigger a second review of the same commit.
- Check repo access with the user's own GitHub token before using the App's installation token; return 404 (not 403) so private repos aren't revealed.
- venv + requirements.txt over Poetry/uv: simplest, no extra tool to learn.
- SQLAlchemy 2.0 async + asyncpg: async fits FastAPI; pgvector has SQLAlchemy support; Alembic plugs in when tables arrive.
- Only Postgres runs in Docker; backend runs locally with uvicorn --reload: fast edit-reload loop. Host port 5435 (5432–5434 are taken by other Postgres instances on this machine).
- pydantic-settings loads .env into a typed Settings object; a missing required value stops the app at startup. Settings are declared only when a step needs them.
- Feature branches + PRs (`type/short-description`, Conventional Commits) instead of committing to main: main stays working, and the history reads like real team work.
- Alembic for migrations (instead of create_all at startup): every schema change is a versioned, reversible script.
- httpx for GitHub API calls: async, like the rest of the backend (requests would block the event loop).
- Session lifetime = GitHub user-token lifetime (8h), no refresh-token logic yet: simplest; user signs in again after 8h.
- Dashboard calls the API directly from the browser (CORS for the dashboard origin + credentials) instead of proxying through Next.js: one backend, simple, and the cookie is same-site on localhost.
- Bot reads code with an installation token (App JWT signed with the .pem via PyJWT → 1h token), not the user's token: works without a signed-in user (webhooks in Step 7).
- Token estimate = characters / 4 instead of a tokenizer library: good enough for a budget, no extra dependency.
- Diff lines are prefixed with new-file line numbers before going to the LLM: the model can point at exact lines instead of counting from hunk headers.
- Free-tier Gemini key with `gemini-3.5-flash-lite` for development (15 RPM / 500 requests per day vs 5 / 20 for 3.8 Flash); switch GEMINI_MODEL to a stronger Flash for demos. Free tier may use prompts to improve Google products, so only review test repos.
- Structured output via `with_structured_output(..., include_raw=True)` (Gemini's native JSON schema mode): findings always
  match the Pydantic shape, and we still get token usage. No temperature set: flash-lite models only allow default sampling.
- A failed review is re-run on the next click (same row, unique per commit stays); reviews still pending/running at startup are
  marked failed, because background tasks die with the server (`--reload` restarts on every save).
- Repo downloaded as one tarball (1 request, read in memory, never written to disk or run) instead of one API call per file.
- `gemini-embedding-2` at 768 dimensions (pgvector HNSW max is 2000; 4x smaller, little quality loss); chunks embedded as
  RETRIEVAL_DOCUMENT with the file path in front, questions as CODE_RETRIEVAL_QUERY. Changing the model means re-indexing.
- Chunks = one function/class (with decorators); classes over 150 lines become method chunks; files with no symbols become
  one `module` chunk. Meaningful, named units instead of fixed-size text blocks.
- Hybrid search = Postgres full-text (`simple` config, GIN, `websearch_to_tsquery` so `delete_user` matches as adjacent words)
  + pgvector cosine, 20 each, merged with RRF (1/(60+rank)): ranks, because the two scores are on different scales.
- Related code order: definitions of names in added lines → callers of changed functions → hybrid search fill, until ~8K tokens
  / 10 chunks. Changed functions' old versions aren't sent; an insert between old lines 12 and 13 counts as 12.5, so a new
  function added below another doesn't mark that one as changed.
- RAG never fails a review: indexing + retrieval run in their own DB session in try/except; on error the review is diff-only.
- Agents run in parallel in one LangGraph run (operator.add reducers join findings + tokens); one failing agent fails the
  whole review (retry exists) instead of showing a "completed" review with an agent missing. Each Gemini call makes up to
  5 attempts with backoff (max_retries=5 = attempts in total, the client's default; 2 made 503s fail reviews).
- Shared system prompt + PR text first, each agent's task last: same prefix for all 3 calls (cacheable), rules in one place.
- Testing agent is skipped when no .py/.js/.jsx/.ts/.tsx file is in the diff (router rule, no LLM).
- Own agent loop with the final answer as a tool (SearchCodebase + SubmitFindings, tool_choice "any", only SubmitFindings
  after 3 searches) over loop + extra structured-output call or LangGraph's prebuilt ReAct agent: no-search agents still
  finish in 1 call, and the 3-search limit is explicit. Searches go back to the model as plain chat text, not
  function-call/function-response messages: Flash Lite fake-503s on a forced tool call after function-call history
  (measured 2/6 ok vs 6/6 for the plain-text version).
- search_codebase returns only chunks the agent doesn't have yet (max 5 / ~3K tokens per search), own DB session per
  search (agents run in parallel), a failed search returns nothing instead of failing the review.
- No search tool when fewer than 5 lines of code are added: each search round re-sends the whole prompt
  (live test: ~4.7K → ~15.5K tokens with searches).
- Findings are posted automatically as one PR review (event always COMMENT): one notification, and webhooks have nobody to
  click a button. Lines outside the diff go in the summary, because one bad line makes GitHub reject the whole review.
  A failed post is logged and never fails the review.
- Fixes on GitHub are normal code blocks, not one-click `suggestion` blocks: those replace only the commented line, and our
  fixes are often a whole function.
- Webhook signature = HMAC-SHA256 over the raw body, checked with compare_digest before parsing; an empty secret stops the app.
- Webhook and dashboard button share create_review: "one review per commit" also covers repeated deliveries. Only opened +
  synchronize are handled, so the bot's own comments can't start a loop.
- Prompt changes are measured over several runs, before and after. The Testing prompt went from 3/11 to 24/24 real tests, and
  removing a line that looked useless dropped it to 5/10.
- Dashboard redesign: light, white cards, blue gradient header, 15px text (the user rejected a dark, dense first version). Color only
  means severity (agents get icons). TanStack Query for API data, our own components on Radix (shadcn/ui style), three small charts
  of our own, no chart or animation library. Home page numbers are computed in the browser from `GET /reviews` (newest 200). Third agent stays Testing; no "verified" badges, there is no verifier.
  Show only what helps the person using it: no tokens, durations or how a review was started (those stay in the DB and logs).
- Review page diff = GitHub compare of the PR base with the reviewed commit, read live (not the PR's current files: findings would move
  after a push; not saved: no copy of private code). react-diff-view + refractor 5 (3 has a known vulnerability).
- One shared httpx client for GitHub (creating one costs ~0.3s and blocks the event loop) + `GET /reviews` may use a repo list up to
  60s old; `GET /repos` is always live. Home page data 1.5-1.8s -> 0.76s, refresh 0.02s for reviews (measured with a slow fake GitHub).
- `agent_runs` table: each agent saves its own status, searches, tokens and times while it works (live on the dashboard, and evals need
  them). A failed save never fails a review. Users see statuses and searches, not tokens or times.
- Evals (`backend/evals`): 20 test PRs with answer keys, scored by rules (file, line within 5, keywords), no LLM judge. Same exam in 3
  modes: diff, rag, search. Every prompt or merge change is measured with it, before and after, also on 10 unseen PRs (`--set holdout`).
- A longer correctness prompt was rejected: 33 -> 34 of 38 on known PRs, but 14 -> 12 of 28 on unseen ones.

## Current status
- Step 0 done: 5 design docs in `docs/`, pushed to GitHub.
- Step 1 (Setup) done and verified: backend/app (main.py with /health, config.py, db.py), docker-compose.yml (pgvector, port 5435),
  db/init (CREATE EXTENSION vector), .env.example, .gitignore, README. /health returns ok, and 503 when the DB is stopped.
  GitHub App `codesense-krishna-dev` registered (client secret + private key are under the App's **Credentials** tab in GitHub's UI),
  installed on test repo `codesense-playground`. All GitHub/DB values are in `.env`; key at `C:/CodeSense/github-app.pem` (gitignored).
  Gemini keys in `.env` still empty (needed in Step 3).
- Step 2 in progress on branch `feat/github-oauth-login`. Part A (backend login) written: models.py (users, sessions),
  Alembic + migration 0001, github.py (httpx), auth.py (/auth/login, /auth/callback, /auth/logout, /me). Tested ✅, committed.
  Part B written: Next.js 16.5 app in `frontend/` (create-next-app: TS, Tailwind, App Router, src/), `components/auth-panel.tsx`
  (client component: /me → sign in button or avatar + "Hi" + sign out), `lib/api.ts`, CORS in backend. Lint + build pass.
  Part B tested ✅. Then all code simplified (plain style, short comments, no upsert/relationship tricks, frontend/README.md removed);
  re-verified: alembic check clean, 16/16 automated login-flow checks pass, frontend lint + types OK.
  Merged to main as PR #1.
- Branch `feat/repo-and-pr-listing` written: github.py (list_user_repos via /user/installations, list_open_pulls),
  repos.py (GET /repos, GET /repos/{owner}/{repo}/pulls, GitHub errors → 401/404/502), frontend repo-list.tsx on the home page,
  pull-list.tsx + app/repos/[owner]/[repo]/page.tsx (useParams inside Suspense, required by cacheComponents).
  Uses only the user's token; installation tokens (.pem) come in Step 3. Verified: 7/7 repo checks + 16/16 login checks, lint + build OK.
  Tested in browser ✅, merged to main as PR #2. **Step 2 done.**
- Step 3, branch `feat/diff-fetching-and-filtering` written: github.py (create_app_jwt, get_repo_installation_id,
  get_installation_token, list_pull_files), diff.py (skip lockfiles/binary/minified/generated/deleted, drop delete-only hunks,
  number lines, 20K-token budget → PreparedDiff), config (github_app_id, github_private_key_path), pyjwt[crypto].
  Tested with scripts only (option A, no new endpoint): 15/15 offline filter checks, real PR #1 in codesense-playground read with
  the bot token ✅, login 16/16 + repos 7/7 still pass. Merged to main as PR #3.
  Gemini key + GEMINI_MODEL=gemini-3.5-flash-lite in .env, verified with one test call (200 OK).
- Step 3, branch `feat/single-agent-review`. Part A (backend) written: langchain-core + langchain-google-genai, gemini settings,
  models + migration 0002 (repositories, reviews, findings), reviewer.py (system prompt + Pydantic Finding + structured output),
  reviews.py (POST start review → BackgroundTasks job, GET /reviews/{id}, retry failed, fail stuck reviews at startup),
  pulls now include latest_review, github.py get_pull/get_repo. Verified: alembic check clean, 20/20 faked review checks,
  login 16/16, repos 7/7, diff 15/15, one real Gemini review of a planted-bug file (found SQL injection + divide-by-zero with
  exact lines, missed the missing permission check; ~790 tokens, ~7s).
  Part B (frontend) written: pull-list.tsx (Review button → POST → /reviews/{id}; "View review" if this commit already has one),
  app/reviews/[id]/page.tsx + components/review-view.tsx (polls every 3s while pending/running, findings grouped by severity,
  file:line links to GitHub at the reviewed commit). Lint + types + build OK.
  Browser-tested ✅ with planted-bug PR #2 in codesense-playground: SQL injection (line 10, high) + ZeroDivisionError (line 18, medium).
  First try hit Gemini 503 "high demand" → review failed cleanly; added a "Gemini is busy" message for 5xx/connection/timeout errors.
  Merged to main as PR #4. **Step 3 done.**
- Step 4, branch `feat/treesitter-code-indexing` written: indexer.py (tarball → Tree-sitter chunks for .py/.js/.jsx/.ts/.tsx →
  gemini-embedding-2 at 768 dims → code_chunks; skip if default branch sha unchanged; swap chunks in one transaction),
  github.py (get_branch_sha, download_repo_archive), models + migration 0003 (code_chunks with HNSW cosine index +
  (repository_id, symbol_name) index; repositories.indexed_commit_sha/index_status/indexed_at), GEMINI_EMBEDDING_MODEL setting,
  tree-sitter + grammars + pgvector. Not hooked into reviews yet (next branch). Tested with scripts only: 17/17 offline checks,
  real index of codesense-playground (4 chunks, exact lines; re-run skipped; "removes a user" → delete_user top at 0.715).
  content_tsv + GIN come with `feat/hybrid-search-rrf`. Merged to main as PR #5.
- Step 4, branch `feat/hybrid-search-rrf` written: migration 0004 (content_tsv generated column + GIN), search.py (keyword_search,
  vector_search, rrf_merge, search_code — becomes the agents' search_codebase tool in Step 5 — and find_related_code),
  diff.changed_old_lines, reviewer prompt gets a "Related code" section + rules, run_review indexes then retrieves
  (get_related_code, falls back to diff-only), info logging in main.py (shows indexing + related chunks in the terminal).
  Verified: 19/19 search checks, reviews 20/20, indexer 17/17, login 16/16, repos 7/7, diff 15/15, alembic check clean.
  Live test on codesense-playground PR #3 (main: auth.py/products.py/users.py, 8 chunks; PR adds ban_user without
  require_admin + makes require_admin return a bool). Retrieval: get_db (definition) + delete_product/update_price/delete_user
  (callers), old require_admin left out. First prompt ("never report problems in related code") made Gemini drop the
  broken-callers bug; rule changed to "report it on the changed line in the diff". After that, broken callers caught
  2/3 with RAG vs 1/4 diff-only; ban_user caught every time; ~1.45K vs ~0.83K tokens.
  Browser-tested ✅ on PR #3: high "missing admin check in ban_user", explanation cites delete_user and other functions
  that call require_admin (context only RAG provided); 1,414 tokens, 10s. Merged to main as PR #6. **Step 4 done.**
- Step 5, branch `feat/langgraph-review-workflow` written: langgraph 1.3, graph.py (ReviewState, prepare_context →
  choose_agents → security/correctness/testing in parallel → merge_results; get_related_code moved here), reviewer.py
  (shared SYSTEM_PROMPT + AGENT_TASKS, build_prompt/review_diff take the agent), reviews.py runs review_graph and saves
  each finding's agent, dashboard shows "<agent> agent" on each finding. Verified: reviews 22/22, search 20/20,
  indexer 17/17, login 16/16, repos 7/7, diff 15/15, alembic check clean, lint + types OK.
  Live graph runs on playground PR #3: 1st run showed 2 dedupe gaps + Testing agent reporting a bug → fixed (same-line rule,
  testing never duplicates a bug, stricter testing prompt). Final run: security high ban_user:30, correctness high
  require_admin auth.py:2, testing medium "missing test for ban_user"; 4.5K tokens, 7s.
  Browser-tested ✅ on PR #3: 5 raw → 3 findings (both correctness findings merged into security's), security high
  require_admin (auth.py:2) + security high ban_user (users.py:30) + testing medium missing ban_user test; 4,675 tokens, 12s.
  Merged to main as PR #7.
- Step 5 part 2, branch `feat/agentic-codebase-search` written: reviewer.py agent loop (SearchCodebase + SubmitFindings
  Pydantic tools, bind_tools, ToolMessage, MAX_SEARCHES=3, search instructions only when the tool is given),
  search.py search_new_code (skips seen chunks, 5 chunks / 3K tokens), graph.py can_search (≥5 added code lines) +
  make_search (per-agent seen set, own session, errors → []). No new files or libraries.
  Verified: agent loop 14/14 (scripted fake LLM), reviews 23/23, search 23/23, login 16/16, repos 7/7, diff 15/15,
  indexer 17/17. Live on PR #3 (after one Gemini 503 retry): security searched "callers of require_admin",
  correctness "require_admin", testing "test_ban_user"/"test_delete_user"; same 3 correct findings, 15.5K tokens, 14s.
  First browser test failed on a Gemini 503 in the testing agent's last call (dashboard showed the "busy" message);
  max_retries 2 → 5. Failed again → probes showed it's not load: turn after a search 2/6 ok vs first turn 6/6, tiny calls
  fine. Cause: forced tool_choice + function-call history. Fix: search history as plain text → 4/4 runs, 14/14 calls ok.
  Agent loop 15/15. Browser-tested ✅ on PR #3: all 3 agents searched (2–3 times each), no failures; security high
  require_admin + security high ban_user + testing medium missing ban_user test; 21,239 tokens.
  Page showed "took 5280s": a retried review kept its first created_at → retry now resets created_at (reviews 24/24).
  Merged to main as PR #8. **Step 5 done.**
- Step 6, branch `feat/post-inline-review-comments` written: github.py create_pull_review, diff.py new_file_lines +
  PreparedDiff.diff_lines, reviews.py post_to_github / build_github_review / comment_text ("@" gets an invisible space so
  model text can't notify real users), migration 0005 (reviews.github_review_id), "View on GitHub" link on the dashboard.
  Verified: reviews 37/37, agent loop 15/15, search 23/23, login 16/16, repos 7/7, diff 15/15, indexer 17/17,
  alembic check clean, lint + types OK. Live: review 49's saved findings posted on playground PR #3 by the bot
  (1 review, 3 inline comments, state COMMENTED). Browser-tested ✅ on PR #1 (README only):
  Review button -> bot posted "No problems found" by itself, 2 agents (testing skipped), 2,700 tokens, 13s.
  Merged to main as PR #9. **Step 6 done.**
- Step 7, branch `feat/pr-webhook-auto-review` written: webhooks.py (POST /webhooks/github: signature → event/action filter →
  create_review → 202 → run_review in the background), create_review split out of start_review in reviews.py,
  github_webhook_secret setting, README updated (smee command, layout). No migration.
  Verified: webhooks 17/17, reviews 37/37, agent loop 15/15, search 23/23, login 16/16, repos 7/7, diff 15/15,
  indexer 17/17, alembic check clean. Live: GitHub resent an old PR #3 push event → smee → signature ok → 202,
  skipped because 184f204 already has a review.
  Live-tested ✅ with a new playground PR #4, no clicks: webhook → review 81 → 4 inline comments in 24s, 9,480 tokens:
  security high SQL injection (line 29), correctness medium divide by zero (33), testing low missing tests (27, 32).
  Known weakness: the Testing agent often suggests an empty test (`pass`), on PR #3 and twice on PR #4.
  Merged to main as PR #10. **Step 7 done. The prototype is complete.**
- Branch `fix/empty-suggested-tests` written: reviewer.py Testing task + suggested_fix description only. Measured on playground
  PRs #3/#4, 4 runs each per version (numbers in D-53): empty tests 8/11 → 0/24. Still open: tests don't check that a
  non-admin is blocked. Free tier: running agents back to back hits 429 (15 requests/min). Agent loop 15/15, reviews 37/37.
  Merged to main as PR #11.
- **Dashboard redesign (approved 2026-12-24, before evals), one PR each, in order:**
  1. `feat/dashboard-design-system`: new look for all pages, overview home page with stats and charts, reviews list, `GET /reviews`
  2. `feat/review-workspace`: `GET /reviews/{id}/files` (diff at the reviewed commit, skipped files + why) + diff with inline findings
     (react-diff-view, check it with React 19 first), unified/split, J/K keys
  3. `feat/agent-run-tracking`: new table with each agent's status, time, tokens, searches + agent panel (old reviews: "not recorded")
  4. `feat/command-palette`: Ctrl+K, final polish
  Agents' prompts and logic don't change. After this: evals.
- Branch `feat/dashboard-design-system` written. Backend: only `GET /reviews` in reviews.py (no migration). Frontend: app-shell.tsx
  (decides sign-in / backend down / app), sidebar, hero.tsx, overview/, charts/, review/, ui/, lib/queries.ts, lib/stats.ts; new
  routes /reviews and /repos. Failed reviews can be retried from the review page. First version (dark) was rejected by the user,
  redone from their reference screenshots. Verified: reviews 41/41, 21/21 browser checks against a fake API, no overflow on
  phones, lint + types + build OK. Merged to main as PR #12. Next: `feat/review-workspace`.
- Branch `feat/review-workspace` written. Backend: `GET /reviews/{id}/files` + get_visible_review helper in reviews.py, compare_commits in
  github.py, no migration. Frontend: review/workspace.tsx (findings + files list, J/K, unified/split), review/diff-file.tsx (diff with
  findings under their line), lib/diff.ts, lib/highlight.ts. react-diff-view works with React 19. Verified: reviews 49/49, webhooks
  17/17, login 16/16, repos 7/7, diff 15/15, agent loop 15/15, search 23/23, indexer 17/17, alembic check clean; diff checked on the
  4 real reviews; browser checks on the new screen (real PR data) and the older pages pass, lint + types + build OK.
  User tested it with the real login and didn't like the alignment and the logo -> polish: new logo (round, two commits with a branch
  that turns into a check, app/icon.svg), one left edge per card and in the sidebar, findings shown like GitHub comments inside the file
  card (each in its own box, light code blocks), white sidebar that fades into the header's blue at
  the bottom, with an "Add another repo" button (fully blue sidebar and a blue card were
  rejected), +/- signs, stripes in the empty half of split view. All browser checks + build pass again.
  "Add another repo" opens our app's install page (CHOOSE_REPOS_URL, slug from NEXT_PUBLIC_GITHUB_APP).
  Then made the dashboard load faster (D-60); all backend tests + 8 cache checks pass.
  Sign-in page: how-it-works.tsx ("How a review works", four small SVG drawings that follow the same `ban_user` example as the finding
  above them) and a big outlined "CodeSense" at the bottom (user's idea, inspired by Greptile and CodeRabbit). Browser checks + build pass.
  Merged to main as PR #13.
- Branch `feat/agent-run-tracking` written. Backend: models.AgentRun + migration 0006, save_run + agents_for in graph.py, review_diff
  returns input and output tokens separately, `agents` in `GET /reviews/{id}`. Frontend: review/agent-runs.tsx (live while the review
  runs, afterwards the searches are behind a "Show what they searched for" button). Prompts unchanged. Verified: reviews 59/59, webhooks
  17/17, login 16/16, repos 7/7, diff 15/15, agent loop 15/15, search 23/23, indexer 17/17, repo cache 8/8, alembic check clean, one real
  Gemini run on playground PR #3 (17.9K tokens, all 3 agents searched), browser checks + build pass.
  User-tested ✅ on playground PR #5 (apply_discount: SQL injection, no admin check, no test): both security bugs + missing test found,
  10,093 tokens. Two fixes from that test: Gemini sometimes writes a fix on one line with a literal `\n` (now turned into real new
  lines, except inside quotes), and findings dropped as duplicates are logged.
  For the evals: the crash when the product doesn't exist wasn't listed in 3 of 3 runs; "same line = same problem" may drop different
  bugs on one line; the suggested test was broken (4 columns, 3 values, never calls the function).
  Merged to main as PR #14.
- Branch `feat/review-evals` written: evals/ (sample_app, cases.py, run.py, score.py, results/baseline.json), needs_search split out in
  graph.py and save_chunks in indexer.py, README section. No migration, no new library. The sample app is indexed as repository
  "evals/sample-app" (github id 0, never visible to users).
  Baseline (1 run): bugs found 58% diff -> 84% rag -> 84% search; bugs that need other code 38% -> 88% -> 88%; missing tests 40% -> 53%
  -> 87%; precision 100/100/94%; tokens 3.3K/6.2K/12.5K.
  Next branch, fix and measure: (1) merge_results dropped a real SQL injection, because its title was similar to another finding 2 lines
  away from the same agent; (2) the correctness agent repeats security's findings instead of its own (missing product crash, discount
  over 100, deleted product in cart_details are the 3 bugs still missed).
  Merged to main as PR #15.
- Branch `fix/missed-and-dropped-bugs` written: new duplicate rule in graph.py (D-63), evals/holdout.py (10 harder PRs, 14 bugs, written by a
  separate agent) + `--set`, 3 result files. The correctness prompt was changed, measured and put back (D-64). Scores of the current version
  (search mode, 2 runs): 33/38 bugs on the known PRs, 15/28 on the unseen ones (bugs that need other code only 3/14). Be honest with both
  numbers on the resume. Verified: reviews 59/59, merge rule 9/9, all other backend suites pass.
  Still missed every time: KeyError on item["product_id"] in checkout, password hash change locks out users, report ends at midnight.
  Ideas to measure next: a stronger Gemini model, better retrieval for the callees of changed code.
