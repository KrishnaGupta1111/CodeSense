# Database — CodeSense

**Status:** Prototype design · **Last updated:** 2026-12-27
One **PostgreSQL** database with the **pgvector** extension holds both app data and code embeddings
(see [ARCHITECTURE.md](ARCHITECTURE.md)).

## 1. ER diagram
```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "has"
    USERS ||--o{ REVIEWS : "triggers (manual)"
    REPOSITORIES ||--o{ REVIEWS : "has"
    REPOSITORIES ||--o{ CODE_CHUNKS : "indexed into"
    REVIEWS ||--o{ FINDINGS : "produces"
    REVIEWS ||--o{ AGENT_RUNS : "one per agent"

    USERS {
        bigint id PK
        bigint github_user_id UK
        text login
        text avatar_url
        timestamptz created_at
    }
    SESSIONS {
        text id PK "random token, sent as cookie"
        bigint user_id FK
        text github_access_token "user token, server-side only"
        timestamptz expires_at
        timestamptz created_at
    }
    REPOSITORIES {
        bigint id PK
        bigint github_repo_id UK
        text full_name "owner/name"
        text default_branch
        bigint installation_id "GitHub App installation"
        text indexed_commit_sha "null = not indexed"
        text index_status "none | indexing | ready | failed"
        timestamptz indexed_at
    }
    REVIEWS {
        bigint id PK
        bigint repository_id FK
        int pr_number
        text pr_title
        text head_sha
        text trigger "manual | webhook"
        bigint triggered_by_user_id FK "null for webhook"
        text status "pending | running | completed | failed"
        text error
        int tokens_used
        bigint github_review_id "set after posting"
        timestamptz created_at
        timestamptz completed_at
    }
    FINDINGS {
        bigint id PK
        bigint review_id FK
        text agent "security | correctness | testing"
        text file_path
        int line
        text severity "high | medium | low"
        text title
        text explanation
        text suggested_fix
    }
    AGENT_RUNS {
        bigint id PK
        bigint review_id FK
        text agent "security | correctness | testing"
        text status "pending | running | completed | failed | skipped | stopped"
        jsonb searches "query + names of the code it found"
        int findings_count "before duplicates are removed"
        int input_tokens
        int output_tokens
        timestamptz started_at
        timestamptz completed_at
    }
    CODE_CHUNKS {
        bigint id PK
        bigint repository_id FK
        text file_path
        text symbol_name "e.g. get_user"
        text symbol_type "function | class | method | module"
        text language "python | javascript | typescript"
        int start_line
        int end_line
        text content
        vector embedding "pgvector"
        tsvector content_tsv "generated, for full-text"
    }
```

## 2. Tables
Each table is created in the build step that first needs it. Nothing is built ahead of time.

### `users` (Step 2)
One row per person who signed in with GitHub. `github_user_id` is unique, so signing in again updates the same row.

### `sessions` (Step 2)
Dashboard login sessions. The browser cookie holds only the random session `id`. The user's GitHub access token stays
**on the server** and is never sent to the frontend. We use this token to list the repos and PRs the user can see.
A session is deleted on logout or when it expires.

### `repositories` (Step 3)
Repos that CodeSense has reviewed. We store a repo the first time it is reviewed. We don't mirror the user's whole repo list, because that is read live from GitHub.
- `installation_id` tells us which GitHub App installation token to use for this repo.
- `indexed_commit_sha` + `index_status` drive re-indexing: if the default branch's SHA ≠ `indexed_commit_sha`, re-index (Step 4).
  These three `indexed_*`/`index_status` columns are added by a Step 4 migration, when indexing is built.

### `reviews` (Step 3)
One row per review run. The dashboard polls this row for progress.
- `status` lifecycle: `pending` → `running` → `completed` | `failed` (with `error`).
- `tokens_used` lets us check the ~25K–45K token target from the PRD.
- **Unique `(repository_id, pr_number, head_sha)`:** the same commit isn't reviewed twice. This protects against duplicate
  webhook deliveries and double clicks. A new push gives a new `head_sha`, so it gets a new review.
- `github_review_id` is GitHub's id of the posted PR review (Step 6), used for the dashboard's "View on GitHub" link.
  It stays null if nothing was posted (nothing reviewable, or GitHub refused it).

### `findings` (Step 3)
One row per issue found. The fields match the Pydantic `Finding` model that every agent returns. `agent` records which
specialist found it. In Step 3 there is a single agent, so it is stored as `correctness`.

### `agent_runs`
What each agent did during a review: three rows per review, one per agent. Each agent updates its own row while it works, so the
dashboard can show it live. A retry deletes the rows and starts over. Reviews from before this table have none.
- `status`: `skipped` = the agent had nothing to review (e.g. Testing when no code changed). `stopped` = the review ended before
  this agent was done, because another agent failed or the server restarted.
- `searches` has the agent's search queries and the names of the functions they returned, never the code itself.
- Tokens and times are for our evals. The API doesn't return them.

### `code_chunks` (Step 4)
The RAG index. Each row is **one function, class or method** cut out by Tree-sitter, with its location.
A class longer than 150 lines is stored as its methods (`Class.method`). A file with no functions or classes is stored
as one `module` row.
| Column | Used for |
|---|---|
| `embedding` | Vector (semantic) search. 768 numbers per chunk (`gemini-embedding-2`, shortened from 3072, see D-37) |
| `content_tsv` | Keyword search. It is a generated column using the `simple` config, which doesn't stem English words. That is important for code identifiers (`delete_user` is stored as `delete` + `user`, `getUserById` as one word) |
| `symbol_name` | **Precise RAG**: exact lookup of a changed function's definition and callers |
| `file_path`, `start_line`, `end_line` | Citing the exact location in context and findings |

On re-index, a repo's old chunks are deleted and replaced in one transaction.

## 3. Indexes
| Table | Index | Why |
|---|---|---|
| `code_chunks` | **HNSW** on `embedding` (cosine distance) | Fast approximate nearest-neighbour search |
| `code_chunks` | **GIN** on `content_tsv` | Fast full-text keyword search |
| `code_chunks` | B-tree on `(repository_id, symbol_name)` | Exact symbol lookup for precise RAG |
| `reviews` | Unique `(repository_id, pr_number, head_sha)` | Dedupe reviews per commit |
| `reviews` | (none extra) for `(repository_id, pr_number)` | The unique index above starts with these two columns, so it already serves "a PR's reviews" |
| `findings` | B-tree on `review_id` | Load findings for a review |
| `agent_runs` | Unique `(review_id, agent)` | One row per agent, and loads the runs of a review |

## 4. What we deliberately don't store
- **Reviewed source code outside `code_chunks`.** No full-file copies.
- **Secrets** (Gemini key, App private key, webhook secret) live in `.env`, never in the database.
- **Installation access tokens.** They expire after about an hour and are cheap to create, so we generate them when needed.
