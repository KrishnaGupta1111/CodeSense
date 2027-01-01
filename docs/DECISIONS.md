# Decisions — CodeSense

**Last updated:** 2026-12-23
Each record answers: **what we chose, over what, why, and what we gave up.**
The one-line version of each lives in the Decisions log in `CLAUDE.md`. Add a record whenever a real decision is made (template at the end).

| # | Decision | Area |
|---|---|---|
| D-01 | GitHub App over OAuth App | Integration |
| D-02 | Bot only comments, never approves/merges | Integration |
| D-03 | FastAPI (Python) backend | Stack |
| D-04 | Next.js + TypeScript dashboard | Stack |
| D-05 | Gemini, model names from `.env` | Stack |
| D-06 | LangGraph for orchestration | Agents |
| D-07 | Thin LangChain only | Agents |
| D-08 | 3 specialist agents: Security, Correctness, Testing | Agents |
| D-09 | Plain-function coordinator and merger | Agents |
| D-10 | Postgres + pgvector over a separate vector DB | RAG |
| D-11 | Tree-sitter chunks over fixed-size chunks | RAG |
| D-12 | Hybrid search + RRF over vector-only | RAG |
| D-13 | Normal RAG first, then capped Agentic RAG | RAG |
| D-14 | Index on first review, re-index when the branch moves | RAG |
| D-15 | Token optimizations from production reviewers | Cost |
| D-16 | Background task + polling over queue/WebSockets | Infra |
| D-17 | Server-side sessions | Security |
| D-18 | Repo access check with the user's token | Security |
| D-19 | One review per commit (unique constraint) | Data |
| D-20 | Never execute reviewed code | Security |
| D-21 | Postpone Redis, MCP, evals, etc. | Scope |
| D-22 | venv + requirements.txt | Stack |
| D-23 | SQLAlchemy 2.0 async + asyncpg | Stack |
| D-24 | Only Postgres in Docker, backend runs locally | Infra |
| D-25 | pydantic-settings for config | Stack |
| D-26 | Alembic for database migrations | Data |
| D-27 | httpx for GitHub API calls | Stack |
| D-28 | 8-hour sessions, no token refresh yet | Security |
| D-29 | Browser calls the API directly (CORS), no Next.js proxy | Infra |
| D-30 | Bot reads code with an installation token | Integration |
| D-31 | Estimate tokens as characters ÷ 4 | Cost |
| D-32 | Number diff lines before sending them to the LLM | Agents |
| D-33 | Free-tier Gemini, Flash Lite for development | Cost |
| D-34 | Structured output with Gemini's JSON schema mode | Agents |
| D-35 | Failed reviews can be retried, stuck ones are failed at startup | Infra |
| D-36 | Download the repo as one archive to index it | RAG |
| D-37 | `gemini-embedding-2` with 768 dimensions | RAG |
| D-38 | Chunk by function and class, split big classes | RAG |
| D-39 | Hybrid search merged with RRF (k = 60) | RAG |
| D-40 | Precise RAG first, hybrid search fills the rest | RAG |
| D-41 | RAG never fails a review | RAG |
| D-42 | Parallel agents in one LangGraph run; one failure fails the review | Agents |
| D-43 | Shared prompt first, the agent's task last | Cost |
| D-44 | merge_results rules for duplicates | Agents |
| D-45 | Skip the Testing agent when no code changed | Cost |
| D-46 | Our own agent loop, with the final answer as a tool | Agents |
| D-47 | The search tool only returns code the agent doesn't have yet | RAG |
| D-48 | No search tool for small pull requests | Cost |
| D-49 | One GitHub review with inline comments, posted automatically | Integration |
| D-50 | Fixes as normal code blocks, not one-click suggestions | Integration |
| D-51 | Webhooks verified with HMAC on the raw body | Security |
| D-52 | Webhook and dashboard button share one function | Integration |
| D-53 | Testing prompt chosen by measuring, not by reading one result | Agents |

---

## Integration

### D-01 · GitHub App over OAuth App
- **Chose:** a GitHub App, used for user login, webhooks and posting comments.
- **Over:** an OAuth App + personal access token, or a separate bot account.
- **Why:** one registration covers login, webhooks and bot comments. Its permissions are fine-grained (Contents read,
  PRs read/write, Metadata read). Comments appear as the app (`codesense[bot]`), not as a person.
- **Gave up:** more setup (private key, JWT → installation tokens). Users must install the App on their repos.

### D-02 · Bot only comments
- **Chose:** post PR reviews with `event: "COMMENT"` only.
- **Over:** letting the bot request changes or approve.
- **Why:** AI findings can be wrong. A human must stay in charge of merge decisions. This is also a safer permission story.
- **Gave up:** can't block a PR automatically on a high-severity finding.

## Stack

### D-03 · FastAPI (Python) backend
- **Chose:** FastAPI.
- **Over:** Node/Express (which I already know from MERN), or Django.
- **Why:** the AI ecosystem (LangGraph, Tree-sitter bindings, Gemini SDK) is Python-first. FastAPI is async, light and
  uses Pydantic, the same library we use for the agents' structured output.
- **Gave up:** two languages in the project (Python backend, TypeScript frontend).

### D-04 · Next.js + TypeScript + Tailwind dashboard
- **Chose:** Next.js with TypeScript and Tailwind.
- **Over:** plain React (Vite), or server-rendered templates from FastAPI.
- **Why:** industry standard. It builds on my React knowledge, and TypeScript catches API-shape mistakes.
- **Gave up:** a separate frontend server and CORS/cookie setup between ports 3000 and 8000.

### D-05 · Gemini, with model names from `.env`
- **Chose:** Gemini for both the LLM and the embeddings. Model names are read from `.env`, never hardcoded.
- **Over:** mixing providers, or hardcoding a model.
- **Why:** one paid key and one provider. Long context fits diffs + RAG context. Changing the model is a config change, which helps when trying cheaper models later.
- **Gave up:** tied to one provider's quality and pricing. Changing the embedding model means re-indexing, because vector dimensions differ.

## Agents

### D-06 · LangGraph for orchestration
- **Chose:** LangGraph.
- **Over:** hand-written `asyncio` code, LangChain `AgentExecutor`, or CrewAI.
- **Why:** an explicit graph with typed shared state and built-in parallel branches (fan-out / fan-in). The control
  flow is visible, so it is easy to debug and explain. A reducer lets parallel agents append findings safely.
- **Gave up:** a framework dependency and a learning curve, compared with plain code.

### D-07 · Thin LangChain only
- **Chose:** only `langchain-core` + `langchain-google-genai`, for the model wrapper, `@tool` and structured output.
- **Over:** full LangChain (chains, retrievers, vector store wrappers).
- **Why:** we write the RAG ourselves, so we understand and control every step (chunking, SQL, RRF). Fewer hidden abstractions.
- **Gave up:** more code to write ourselves than with ready-made retrievers.

### D-08 · 3 specialist agents: Security, Correctness, Testing
- **Chose:** three focused agents running in parallel.
- **Over:** one general reviewer agent, or adding a Maintainability/Style agent.
- **Why:** narrow prompts give sharper findings and can be tuned separately. Running them in parallel means no extra
  wait. Testing issues are concrete and measurable. Style/maintainability comments are subjective, noisy, and linters already cover them.
- **Gave up:** about 3× the prompt tokens of a single agent. This is partly reduced by the shared, cache-friendly context (D-15).

### D-09 · Plain-function coordinator and merger
- **Chose:** `prepare_context` and `merge_results` as plain Python graph nodes.
- **Over:** an LLM "supervisor" agent that routes work and merges results.
- **Why:** routing and dedupe are rule-based. An LLM would add cost, latency and randomness for no benefit. RAG runs
  **once** and is shared by all agents. Dedupe rules: see D-44.
- **Gave up:** can't route on meaning (e.g. "this looks like auth code"). We use file-path rules instead.

## RAG

### D-10 · Postgres + pgvector over a separate vector DB
- **Chose:** one Postgres database with the pgvector extension.
- **Over:** Pinecone, Chroma, Weaviate or Qdrant next to Postgres.
- **Why:** one database for app data, vectors **and** full-text search, so hybrid search runs in SQL and stays
  consistent with app data. One fewer service to run.
- **Gave up:** specialised vector DBs scale and tune better at very large sizes. That isn't needed at prototype scale.

### D-11 · Tree-sitter chunks over fixed-size chunks
- **Chose:** split code into functions, classes and methods with Tree-sitter, keeping file path + line numbers.
- **Over:** fixed-size text chunks (e.g. 500 tokens with overlap).
- **Why:** each chunk is a meaningful unit, never half a function. Line numbers let us cite locations precisely. Symbol
  names allow exact lookup of definitions and callers (precise RAG).
- **Gave up:** one grammar per language (Python, JS, TS), and more parsing code. Very large functions may need splitting.

### D-12 · Hybrid search + RRF over vector-only
- **Chose:** Postgres full-text (keyword) search + pgvector similarity search, merged with Reciprocal Rank Fusion (`k = 60`).
- **Over:** vector search only, or a weighted sum of scores.
- **Why:** code is full of exact identifiers (`get_user_by_id`), which embeddings match poorly. Keyword search catches
  them, and vectors catch similar meaning. RRF merges by **rank**, so the two very different score scales never need normalizing.
- **Gave up:** two queries per search, and some extra code.

### D-13 · Normal RAG first, then capped Agentic RAG
- **Chose:** fixed retrieval in `prepare_context` (Step 4), then add a `search_codebase` tool per agent (Step 5), with a **max of 3 calls**.
- **Over:** agentic-only retrieval from the start, or no agentic retrieval.
- **Why:** a reliable baseline comes first, and it can be measured. Good up-front context means fewer agent searches. The cap
  bounds cost and latency, and stops search loops.
- **Gave up:** an agent may occasionally need a 4th search it can't make.

### D-14 · Index on first review, re-index when the branch moves
- **Chose:** index a repo on its first review. Store the indexed commit SHA, and re-index only if the default branch has moved.
- **Over:** indexing every repo at install time, or re-indexing on every review.
- **Why:** no embedding calls for repos nobody reviews, and none for unchanged code.
- **Gave up:** the first review of a repo is slower. A re-index is all-or-nothing (incremental indexing is Later).

## Cost

### D-15 · Token optimizations from production reviewers
- **Chose:**
  - File filtering (lockfiles, binaries, generated files, deletion-only hunks)
  - Diff hunks with about 3 lines of context, within a token budget
  - Cache-friendly prompt order (fixed → shared → agent-specific)
  - Precise RAG first
  - Rule-based risk tiers
- **Over:** sending whole files and full context to every agent.
- **Why:** these are patterns used by production AI reviewers. Target: **~25K–45K tokens per typical PR**, tracked in `reviews.tokens_used`.
- **Gave up:** with very large PRs, some files are listed by name only and not reviewed in depth.

## Infra

### D-16 · Background task + polling over a queue or WebSockets
- **Chose:** FastAPI `BackgroundTasks`, with the dashboard polling `GET /reviews/{id}` every few seconds.
- **Over:** Redis + Celery/RQ, or WebSockets / server-sent events.
- **Why:** reviews take 30–60 s. This keeps the API and webhook responsive with no extra infrastructure.
- **Gave up:** jobs are lost if the server restarts mid-review, and there are no retries or concurrency limits. A queue is listed under Later.

## Security & data

### D-17 · Server-side sessions
- **Chose:** the cookie holds only a random `session_id` (`HttpOnly`). The user's GitHub token is stored server-side in `sessions`.
- **Over:** storing the GitHub token, or a JWT containing it, in the browser.
- **Why:** the token never reaches the browser, so page scripts can't steal it. Logout truly ends the session.
- **Gave up:** a database lookup on every authenticated request.

### D-18 · Repo access check with the user's token
- **Chose:** before using the App's installation token for a repo, confirm with the **user's** token that they can see that repo.
  If not, return `404`.
- **Over:** trusting any signed-in user for any repo where the App is installed.
- **Why:** the installation token can read every repo in the installation. Without this check, a user could review, or
  read reviews of, a private repo they don't have access to. `404` instead of `403` doesn't reveal that the repo exists.
- **Gave up:** one extra GitHub API call per request.

### D-19 · One review per commit
- **Chose:** a unique `(repository_id, pr_number, head_sha)` constraint on `reviews`.
- **Over:** application-level checks only.
- **Why:** GitHub can deliver the same webhook more than once, and users double-click. The database rule guarantees no
  duplicate reviews or duplicate PR comments. A new push gives a new SHA, so it gets a new review.
- **Gave up:** to re-run a review of the same commit, you have to delete the old review first.

### D-20 · Never execute reviewed code
- **Chose:** reviewed code is only parsed (Tree-sitter) and sent to the LLM as text. It is never run, installed or tested.
- **Over:** running the repo's tests or linters to support findings.
- **Why:** PR code is untrusted. Running it would need a sandbox, which is a big security and infrastructure cost.
- **Gave up:** findings can't be confirmed by running the code.

## Scope

### D-21 · Postpone Redis, MCP, evals and similar
- **Chose:** build the 7-step prototype first. These come later: evals, LangSmith, guardrails, human-in-the-loop, feedback
  memory, verifier agent, Redis queue, MCP server, BYOK, deployment and CI.
- **Why:** end-to-end value first. Each later item is easier to add, and to measure, on a working baseline.
- **Gave up:** the prototype lacks production hardening. This is stated openly in the [PRD](PRD.md).

## Setup (Step 1)

### D-22 · venv + requirements.txt
- **Chose:** Python's built-in `venv` and a `requirements.txt` with minimum versions.
- **Over:** Poetry or uv.
- **Why:** nothing extra to install or learn, and everyone knows it.
- **Gave up:** no lockfile, so exact versions can drift between installs. We can pin with `pip freeze` if that becomes a problem.

### D-23 · SQLAlchemy 2.0 (async) + asyncpg
- **Chose:** SQLAlchemy's async engine with the `asyncpg` driver.
- **Over:** raw `asyncpg`, or the sync `psycopg` driver.
- **Why:** async matches FastAPI, so the server isn't blocked while it waits on the database. SQLAlchemy gives a connection pool and
  works with Alembic (migrations, from Step 2) and `pgvector` (Step 4).
- **Gave up:** an extra library layer to learn, compared with raw SQL.

### D-24 · Only Postgres in Docker, backend runs locally
- **Chose:** Docker Compose runs only the database. The backend runs with `uvicorn --reload` on the host.
  The host port is **5435**, because 5432–5434 are already used by other Postgres instances on this machine.
- **Over:** containerising the backend too.
- **Why:** instant reload on code changes, simple debugging, and nothing to rebuild.
- **Gave up:** "works on my machine" risk, because the backend environment isn't containerised. That's fine until deployment (Later).

### D-25 · pydantic-settings for config
- **Chose:** a typed `Settings` class that loads `.env`. Each setting is declared only when a step needs it.
- **Over:** reading `os.environ` all over the code.
- **Why:** one place for config, with types checked. A missing required value stops the app at startup with a clear error.
- **Gave up:** nothing significant. It's one more dependency, but it's part of the Pydantic ecosystem we already use.

## Login (Step 2)

### D-26 · Alembic for database migrations
- **Chose:** Alembic. Every schema change is a numbered script with `upgrade()` and `downgrade()`.
- **Over:** `Base.metadata.create_all()` at app startup, or hand-written SQL files.
- **Why:** version control for the database. Anyone can rebuild the exact schema with `alembic upgrade head`, and changes can be undone.
  `create_all` can only create missing tables. It can't change existing ones, which we'll need in Steps 3–4.
- **Gave up:** one more tool, and a migration file for every schema change.

### D-27 · httpx for GitHub API calls
- **Chose:** `httpx.AsyncClient`.
- **Over:** `requests`, or a GitHub SDK such as PyGithub.
- **Why:** it's async, so it doesn't block the server while waiting on GitHub (`requests` would). Plain HTTP calls also keep it clear exactly
  which GitHub endpoints we use.
- **Gave up:** we write the small request helpers ourselves.

### D-28 · 8-hour sessions, no token refresh yet
- **Chose:** a session lasts as long as GitHub's user token (8 hours). After that, the user clicks "Sign in" again.
- **Over:** silently renewing the token with GitHub's `refresh_token`.
- **Why:** simplest correct behaviour. It's also safer, because expired tokens just stop working.
- **Gave up:** users must sign in again every 8 hours. Refresh logic can be added later.
  In the prototype, tokens are also stored in plain text in `sessions`. Encrypting them is a later hardening item.

### D-29 · Browser calls the API directly (CORS), no Next.js proxy
- **Chose:** dashboard components `fetch()` the FastAPI backend directly with `credentials: "include"`. The backend allows
  only the dashboard's origin through CORS.
- **Over:** routing calls through Next.js (route handlers or rewrites) as a "backend-for-frontend", or server-side fetching in Next.js.
- **Why:** one backend owns all logic. On `localhost`, ports 3000 and 8000 count as the same *site*, so the `SameSite=Lax`
  session cookie is sent. It's the least code.
- **Gave up:** in production, the dashboard and API must share a site (e.g. `app.example.com` + `api.example.com`), or we'd add a proxy.
  Pages also fetch data after load, so there's a brief "Loading…", instead of the page arriving already filled in from the server.

## First review (Step 3)

### D-30 · Bot reads code with an installation token
- **Chose:** sign a short JWT with the App's private key (PyJWT, RS256), exchange it for a 1-hour installation token, and use that to read PR files.
- **Over:** reusing the signed-in user's token.
- **Why:** reviews must also run with nobody signed in (webhooks, Step 7). It's the same identity that will post comments as the bot (Step 6).
- **Gave up:** a few extra API calls per review. We get a fresh token each time, with no caching yet.

### D-31 · Estimate tokens as characters ÷ 4
- **Chose:** `len(text) // 4` to enforce the diff budget (20K tokens).
- **Over:** an exact tokenizer, or Gemini's `countTokens` API.
- **Why:** a budget only needs to be roughly right. There's no extra dependency and no extra API call.
- **Gave up:** precision. Code with many symbols can be off by about 20–30%, which the budget's headroom absorbs.

### D-32 · Number diff lines before sending them to the LLM
- **Chose:** prefix every added and context line with its line number in the new file (`  12 + code`).
- **Over:** sending the raw diff and letting the model count from the `@@` headers.
- **Why:** LLMs are bad at counting lines. Findings need exact line numbers for inline PR comments (Step 6).
- **Gave up:** a few extra tokens per line.

### D-33 · Free-tier Gemini, Flash Lite for development
- **Chose:** a free-tier API key with `gemini-3.5-flash-lite` while building (15 requests/min, 500/day).
- **Over:** a paid key, or a stronger free model like Gemini 3.8 Flash (5/min, 20/day).
- **Why:** development means many test reviews per day. A multi-agent review (Step 5) makes about 4–12 calls, so 20/day would
  run out fast. The model name lives in `.env`, so switching to a stronger model for demos is a one-line change.
- **Gave up:** some review quality during development. On the free tier, Google may use prompts to improve its products,
  so we only review test repos (`codesense-playground`), never private code.

### D-34 · Structured output with Gemini's JSON schema mode
- **Chose:** `llm.with_structured_output(ReviewResult, include_raw=True)`. LangChain passes our Pydantic schema to Gemini's
  native JSON schema mode and parses the answer into `Finding` objects. `include_raw` also gives us the token usage.
- **Over:** asking for JSON in the prompt and parsing the text ourselves, or the older function-calling method.
- **Why:** Gemini is held to the schema while it writes, so every finding has file, line, severity, title, explanation and fix,
  and severity can only be high, medium or low. If parsing still fails, the review is marked failed instead of saving bad data.
- **Gave up:** the schema costs a few prompt tokens, and the model can't add anything outside it.

### D-35 · Failed reviews can be retried, stuck ones are failed at startup
- **Chose:** starting a review on a commit whose last review failed runs that same review again. On startup, reviews still
  `pending` or `running` are marked `failed`.
- **Over:** a job queue with built-in retries (Redis), or treating a failed review as final.
- **Why:** free-tier rate limits make failures common, and the one-review-per-commit rule (D-19) would otherwise block a second try.
  Background tasks die with the server (`uvicorn --reload` restarts on every save), so a review still "running" after a restart never finishes.
- **Gave up:** with several server processes, one restarting would also fail the others' running reviews. Fine for a
  one-process prototype; a real queue fixes it later.

## RAG (Step 4)

### D-36 · Download the repo as one archive to index it
- **Chose:** one `GET /repos/{owner}/{repo}/tarball/{sha}` request, read in memory with Python's `tarfile`.
- **Over:** listing the tree and fetching every file through the contents API.
- **Why:** 1 request instead of hundreds, so it's faster and uses less of the GitHub rate limit. Files are read in memory only,
  never written to disk or run (D-20).
- **Gave up:** we download files we then skip (README, images). Fine for normal repos; very large repos would need a size limit.

### D-37 · `gemini-embedding-2` with 768 dimensions
- **Chose:** `gemini-embedding-2` (8,192 input tokens), shortened to 768 numbers per chunk. Chunks are embedded as
  `RETRIEVAL_DOCUMENT`, search questions as `CODE_RETRIEVAL_QUERY`.
- **Over:** `gemini-embedding-001` (2,048 input tokens), or the full 3,072 dimensions.
- **Why:** both models worked in a test, and embedding-2 separated the right code from the wrong code slightly better and takes 4× bigger chunks.
  pgvector's HNSW index supports at most 2,000 dimensions, and 768 is 4× smaller to store and compare, with little quality loss.
- **Gave up:** a little accuracy. Changing the model later means re-indexing, because vectors from different models can't be compared.

### D-38 · Chunk by function and class, split big classes
- **Chose:** one chunk per function or class (with its decorators). Classes over 150 lines become one chunk per method
  (`Class.method`). Nested functions stay inside their parent. A file with no functions or classes becomes one `module` chunk.
- **Over:** fixed-size chunks (e.g. every 50 lines), or always splitting classes into methods.
- **Why:** a chunk is a complete, meaningful unit with a name, so search results make sense and can be looked up by name.
  Small classes stay whole because the class and its methods only make sense together.
- **Gave up:** anonymous functions (e.g. inline callbacks) aren't their own chunks; they stay inside whatever contains them.

### D-39 · Hybrid search merged with RRF (k = 60)
- **Chose:** Postgres full-text search (`tsvector` with the `simple` config + GIN index) and pgvector cosine search, 20 results each,
  merged with Reciprocal Rank Fusion: every list gives a chunk `1 / (60 + rank)` points.
- **Over:** vector search only, or adding the two raw scores together.
- **Why:** vectors miss exact names (`require_admin`), keywords miss similar code with other names. The two scores are on different
  scales, so RRF uses only the ranks. `simple` keeps code words as they are (no English stemming), and `websearch_to_tsquery`
  matches `delete_user` as the two words next to each other, not scattered.
- **Gave up:** a re-ranking model would order results better, but it's another model call per review.

### D-40 · Precise RAG first, hybrid search fills the rest
- **Chose:** related code is picked in this order, until about 8K tokens or 10 chunks: (1) definitions of names used in the added
  lines (exact `symbol_name` match), (2) callers of the functions the PR changes (keyword search for their names),
  (3) hybrid search over the PR title + added code. The changed functions' old versions aren't sent.
  "Changed" means a removed line or an insert *inside* the function (an insert between old lines 12 and 13 is 12.5).
- **Over:** only hybrid search, or sending whole changed files.
- **Why:** definitions and callers are the context a human reviewer opens first, and exact lookups are free (no embedding call).
  Search only fills the space that's left. The budget keeps a review within the 25K–45K token target.
- **Gave up:** a name can match an unrelated function with the same name in another file; the budget limits the damage.

### D-41 · RAG never fails a review
- **Chose:** indexing and retrieval run in their own DB session inside a try/except. On any error, the review runs on the diff only.
- **Over:** failing the whole review when indexing or the embedding API fails.
- **Why:** related code makes a review better but isn't required. On the free tier, the embedding quota can run out.
- **Gave up:** a review can silently be "diff only"; the server log says so.

## Multi-agent review (Step 5)

### D-42 · Agents run in parallel in one LangGraph run; one failing agent fails the review
- **Chose:** `prepare_context` fans out to the agents in one LangGraph graph. Each agent returns its findings and tokens.
  `operator.add` reducers join them in the shared state, and `merge_results` runs once all of them are done.
  If one agent errors (e.g. Gemini 503), the whole review fails and can be retried.
- **Over:** calling the agents one after another, or saving partial results when an agent fails.
- **Why:** parallel calls keep a review at about the time of one call (~7–9s instead of ~25s). A review marked "completed"
  with one agent silently missing would be misleading; retry already exists (D-35).
- **Gave up:** a review with several calls fails more often than one with 1 call. To soften that, each call makes up to
  5 attempts with backoff (~1, 2, 4, 8s), the Gemini client's default. We had set `max_retries=2`, which meant only
  2 attempts, and a live review failed on one 503 "high demand" at its last call.

### D-43 · Shared prompt first, the agent's task last
- **Chose:** all agents get the same system prompt (diff format, related code, rules) and the same PR text. Each agent's
  specialty ("Your task") is added at the very end of the message.
- **Over:** one separate system prompt per agent.
- **Why:** the three prompts start with the same text, so the provider can cache that prefix (prompt caching), and the
  rules only live in one place.
- **Gave up:** the specialty comes after the diff instead of at the top, where models pay the most attention.

### D-44 · merge_results rules for duplicates
- **Chose:** two findings are the same problem if they are in the same file and on the same line, or within 3 lines
  with similar titles (difflib ratio ≥ 0.6). A Testing finding never duplicates a bug finding. The most severe one is
  kept; on a tie, security → correctness → testing.
- **Over:** similar titles only, or an LLM call to compare findings.
- **Why:** in a live test, Security and Correctness reported the same bug on the same line with completely different
  titles ("Weakened authorization check…" vs "require_admin no longer enforces…"). A missing test on a function's line is
  a different problem from a bug on that line. Plain rules are free and deterministic.
- **Gave up:** two different bugs on exactly the same line show up as one.
- **Replaced by D-63:** the evals showed that this rule deleted real bugs.

### D-45 · Skip the Testing agent when no code changed
- **Chose:** a plain rule in the graph's router: if no `.py/.js/.jsx/.ts/.tsx` file is in the diff, the Testing agent
  doesn't run. If nothing reviewable is left, no agent runs.
- **Over:** always running all 3 agents, or letting an LLM decide.
- **Why:** docs or config changes have nothing to test; one less call saves tokens and free-tier requests.
- **Gave up:** nothing real; tests for config are rare.

### D-46 · Our own agent loop, with the final answer as a tool
- **Chose:** each agent gets two tools: `SearchCodebase(query)` and `SubmitFindings(findings)`. Every turn it must call
  one of them (`tool_choice="any"`). We run the searches and send the results back as tool messages. After 3 searches
  only `SubmitFindings` is allowed. The loop is about 30 lines in `reviewer.py`.
- **Over:** (a) a tool loop followed by one more call with structured output; (b) LangGraph's prebuilt ReAct agent.
- **Why:** an agent that doesn't need to search finishes in 1 call, like before, while (a) and (b)'s structured answer
  always cost one extra call that re-sends the whole prompt. Writing the loop ourselves keeps the limit (max 3
  searches) explicit and easy to explain.
- **Gave up:** findings come back as tool arguments instead of Gemini's JSON schema mode. They are still validated by
  the same Pydantic model, and an invalid answer fails the review (retry exists).
- **Found while testing:** reviews kept failing with Gemini "503 high demand", always on a call after a search. Sending
  the same requests repeatedly showed: the first turn 6/6 ok, the turn after a search only 2/6, failing in under 1.5s,
  so not real load. Gemini Flash Lite fails when a forced tool call (`tool_choice="any"`) follows function-call history.
  Fix: searches go back into the chat as plain text ("I searched for: …" + "Results for …") instead of function-call and
  function-response messages. After the fix: 4/4 agent runs and 14/14 calls ok. Same information for the model, and the
  forced choice still works.

### D-47 · The search tool only returns code the agent doesn't have yet
- **Chose:** `search_codebase` runs the same hybrid search as Step 4 and returns up to 5 chunks / ~3K tokens per call,
  skipping chunks already in the agent's related code or earlier results. Each search opens its own DB session.
  A failed search returns nothing instead of failing the review.
- **Over:** returning the top results as they are.
- **Why:** repeating code the agent already has wastes tokens and teaches it nothing. The agents search in parallel, and
  one database session can't be used by two tasks at once.
- **Gave up:** a repeated search gets "Nothing new found" even if an older result is the best match.

### D-48 · No search tool for small pull requests
- **Chose:** if fewer than 5 lines of code are added, agents run without `search_codebase` (rule, no LLM).
- **Over:** always giving the tool.
- **Why:** for a tiny change the related code is enough, and each search round re-sends the whole prompt. In the live
  test, searching raised a review from ~4.7K to ~15.5K tokens.
- **Gave up:** a one-line change that breaks something far away can only be caught through the related code.

## Posting to GitHub (Step 6)

### D-49 · One GitHub review with inline comments, posted automatically
- **Chose:** when a review finishes, the bot posts a single PR review (event always `COMMENT`) with a short summary and all
  inline comments. A finding on a line outside the diff goes in the summary. If posting fails, the review is still
  completed and the error is logged. `github_review_id` is saved in the same commit as the findings.
- **Over:** one API call per comment, or a "Post to GitHub" button.
- **Why:** one review means one notification. GitHub rejects the whole review if one comment is outside the diff, and LLMs
  sometimes get a line wrong, so lines are checked first. Webhook reviews run with nobody at the dashboard to click.
- **Gave up:** no human check before comments appear (human approval is on the "later" list). If posting fails, there is no
  retry yet. If the server dies between posting and saving, a retry would post twice.

### D-50 · Fixes as normal code blocks, not one-click suggestions
- **Chose:** the suggested fix is shown as a normal code block.
- **Over:** GitHub's `suggestion` block with a "Commit suggestion" button.
- **Why:** a suggestion replaces exactly the commented line. Our fixes are often a whole function, so one click would
  leave broken code in the PR.
- **Gave up:** the author copies the fix by hand.

## Automatic reviews (Step 7)

### D-51 · Webhooks verified with HMAC on the raw body
- **Chose:** compute HMAC-SHA256 of the exact bytes received and compare it with `X-Hub-Signature-256` using
  `hmac.compare_digest`, before parsing the JSON. The app doesn't start with an empty webhook secret.
- **Over:** checking the sender's IP address, or a secret in the URL.
- **Why:** the URL is public, so anyone can send a fake event and use up our Gemini quota. Parsing and re-writing the JSON
  can change its bytes, and then the signature no longer matches. A normal `==` stops at the first wrong character, which
  leaks timing information.
- **Gave up:** nothing real; GitHub signs every delivery anyway.

### D-52 · Webhook and dashboard button share one function
- **Chose:** both call `create_review`, which returns the existing review if the commit already has one. We reply `202` and
  run the review in the background. Only `opened` and `synchronize` are handled.
- **Over:** a separate path for webhooks, or remembering delivery ids to spot repeats.
- **Why:** the "one review per commit" rule (D-19) already covers repeated deliveries and a click at the same time as a
  push. GitHub waits at most 10 seconds for a reply. The bot can't trigger itself, because comments are a different event.
- **Gave up:** every push is reviewed in full, even several quick pushes in a row (incremental reviews are on the "later"
  list). Webhooks sent while the backend is off are lost, unless redelivered from the GitHub App settings.

## Improvements after the prototype

### D-53 · Testing prompt chosen by measuring, not by reading one result
- **Problem:** the Testing agent often suggested an empty test (`pass`).
- **Chose:** the prompt asks for a complete test that calls the function and asserts the result, and says that similar
  functions' permission checks must be tested too. Each version ran 4 times on playground PRs #3 and #4:

  | Prompt | Tests with a real assertion |
  |---|---|
  | Old ("with a short test") | 3 of 11 |
  | Complete test + "if the function needs a permission check…" | 7 of 8 |
  | Complete test + "if similar functions check permissions…" (kept) | 24 of 24 (two rounds) |
  | Complete test, no permission line | 5 of 10 |

- **Why:** the permission line looked useless, because the tests still don't check that a non-admin is blocked (0 of 8).
  Removing it halved the number of real tests, so it stays. One run per version would have hidden this.
- **Gave up:** small sample: 2 PRs, one model. The suggested tests are not executed. The missing "non-admin is blocked"
  test stays open; the Security agent reports the missing check itself.

## Dashboard redesign

### D-54 · Light, card-based design where color has one meaning
- **Chose:** a light page with white cards, one blue gradient header per page, 15px text and big numbers. All colors are tokens in
  `globals.css`. Red, amber and light blue only mean severity, blue means links and the main action, and the agents get icons
  instead of colors.
- **Over:** a first version that was near-black, dense (13px) and had no numbers on the home page.
- **Why:** the dark version was correct but dull and hard to read. On a review page the reader looks for the serious problems
  first; if agents were colored too, red could mean "high" or "security". Text meets the 4.5:1 contrast ratio, and the severity
  colors were checked for color blindness.
- **Gave up:** a dark theme for now. The colors are all tokens, so it can be added later.

### D-55 · TanStack Query for API data
- **Chose:** TanStack Query, with all requests in `lib/api.ts` and all hooks in `lib/queries.ts`.
- **Over:** `useEffect` + `useState` + timers in every component.
- **Why:** the sidebar and the page need the same data (one request, shared cache), reviews need polling, and an expired
  session on any request has to show the sign-in page. By hand that is the same code in every component.
- **Gave up:** one more dependency to know.

### D-56 · Radix primitives and small charts of our own, no chart or animation library
- **Chose:** shadcn/ui's approach: our own components in `components/ui/`, built on Radix where behavior is hard (menu, dialog),
  plus Lucide icons and Sonner toasts.
- **Over:** a finished component library, Recharts, Framer Motion.
- **Why:** Radix handles keyboard and screen readers, and the look stays ours. The three charts (columns per day, severity gauge,
  agent meters) are a few divs and one SVG path, and CSS covers the few animations we need.
- **Gave up:** some components have to be written by hand.

### D-57 · The dashboard computes its numbers from the review history
- **Chose:** `GET /reviews` returns the newest 200 reviews with finding counts, and the browser adds them up per day, severity
  and agent.
- **Over:** a separate statistics endpoint.
- **Why:** one request feeds the home page, the reviews list and the repo cards, and changing the time range is instant. Only
  reviews of repos the user can see on GitHub right now are returned.
- **Gave up:** with more than 200 reviews the 90-day numbers would be too low. Then the sums belong in SQL.
- **Note:** only numbers that help the person using it. Tokens and review time are for us, so they stay in the database and logs.

### D-58 · The review page shows the diff of the reviewed commit, read live from GitHub
- **Chose:** `GET /reviews/{id}/files` compares the PR's base commit with the reviewed commit (`compare/base...head`), and runs the
  same file filter as the review, so skipped files come with the reason.
- **Over:** the PR's current files, or saving every diff in our database.
- **Why:** after a new push the current files have other line numbers, so findings would sit on the wrong lines. Checked on all 4
  saved reviews: same diff as GitHub's, and all 9 findings are on a line it shows, also for a closed PR. Not saving code means
  no copy of private repos in our database.
- **Gave up:** if GitHub is down there is no diff. The page then shows the findings without the code.

### D-59 · react-diff-view for the diff
- **Chose:** react-diff-view (unified and split view, any element under a line) with refractor 5 for the syntax colors.
- **Over:** our own diff renderer, or Monaco.
- **Why:** lining up old and new lines side by side is the hard part, and it already does that. Monaco is a full editor, far too
  big for reading a diff. refractor 3, which its docs ask for, has a known security problem; version 5 works too, we pass it a
  small function instead of the library itself.
- **Gave up:** in split view a finding on an added line gets only half the width by default, so a small CSS rule widens it.

### D-60 · One shared GitHub connection, and the repo list remembered for a minute
- **Chose:** one `httpx` client for all GitHub API calls, and `GET /reviews` may use a repo list that is up to 60 seconds old.
- **Over:** a new client per call, asking GitHub on every request, or saving the data in the browser.
- **Why:** measured, creating a client takes about 0.3s (it loads the SSL certificates) and blocks every other request meanwhile.
  With GitHub answering in 0.35s per call, the home page data went from 1.5–1.8s to 0.76s on the first open, and the reviews to
  0.02s on a refresh. `GET /repos` always asks GitHub, so a newly added repo shows up right away.
- **Gave up:** someone who loses access to a repo can still see its reviews in the list for up to a minute. Opening a review
  always checks with GitHub.

### D-61 · Save what each agent did in our own table
- **Chose:** an `agent_runs` table, one row per agent and review. Each agent updates its own row when it starts, after every search
  and when it ends.
- **Over:** saving everything once at the end, or only using a tracing tool like LangSmith.
- **Why:** the dashboard can show the agents while they work, with the polling it already does. When a review fails you can see
  which agent failed. Evals need tokens and time per agent. LangSmith is for developers, its data can't easily be shown to users.
- **Safe:** a failed save is only logged, it never fails a review. Only the names of found functions are saved, not their code.
- **Gave up:** a few more small database writes per review. If an agent fails, its tokens so far are not saved.

### D-62 · Evals: planted bugs, scored by simple rules
- **Chose:** 20 small pull requests against a sample shop in `backend/evals`, each with an answer key. A finding counts when the file is
  right, the line is within 5 and the text mentions the problem. Each case runs with the diff only, with RAG, and with RAG + search.
- **Over:** an LLM as the judge, or an eval framework.
- **Why:** rules are free and give the same score every time, and a judge model would need its own check. The runner calls the app's
  own functions (diff filter, search, agents, merge), so it measures the real thing. Results are saved as JSON, so they can be scored
  again without new Gemini calls.
- **Checked:** every finding of the baseline was read by hand, and the rules had scored them correctly.
- **Gave up:** the bugs are ones we thought of, and 19 is a small number. One run of one case can go either way.

### D-63 · Duplicates are found by shared words, not by line
- **Chose:** two findings are the same problem only if they come from different agents, are at most 3 lines apart and share at least 45%
  of their words (title + explanation, without filler words).
- **Over:** same line = same problem, and similar titles on nearby lines (D-44).
- **Why:** the old rule deleted a real SQL injection and a missing input check, because their titles looked like another finding of the
  same agent, or because they were on the same line. On all saved eval answers the new rule merges 41 of 42 real duplicates and no
  different bugs. It could be tested on saved answers, without new Gemini calls.
- **Gave up:** now and then a bug is listed twice. That is better than losing one. The 45% comes from the same answers it was checked on.

### D-64 · A longer correctness prompt was tried and rejected
- **Tried:** a checklist for the correctness agent (missing data, numbers, ignored errors, other code, loops) and "never report a
  security problem", because it often repeats the security agent.
- **Result:** 2 runs each. Known pull requests: 33 -> 34 of 38 bugs. Unseen ones: 14 -> 12 of 28. No real gain, so the old prompt stays.
- **Learned:** on the known pull requests alone it looked like a small improvement. The unseen set is what showed it wasn't one.
  Results are in `evals/results/correctness-checklist.json`.

---

## Template
```markdown
### D-XX · <Chose X over Y>
- **Chose:**
- **Over:**
- **Why:**
- **Gave up:**
```
