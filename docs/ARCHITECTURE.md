# Architecture — CodeSense

**Status:** Prototype design · **Last updated:** 2026-12-22
See [PRD.md](PRD.md) for what we're building and why. This doc explains **how**.

## 1. Overview
CodeSense has three parts:
1. **Next.js dashboard:** sign in, browse repos/PRs, trigger reviews, view findings.
2. **FastAPI backend:** talks to GitHub, runs the review workflow in a background task, stores results.
3. **Postgres + pgvector:** one database for app data (users, reviews, findings) **and** code embeddings.

The review itself is a **LangGraph workflow**. Two plain Python nodes (`prepare_context`, `merge_results`) surround
**three LLM agents** (Security, Correctness, Testing) that run in parallel.

## 2. System diagram
```mermaid
flowchart LR
    subgraph GitHub
        GH[Repos & PRs]
        APP[GitHub App]
    end

    UI[Next.js Dashboard] -- REST + polling --> API[FastAPI Backend]
    GH -- "webhook (pull_request)" --> SMEE[smee.io<br/>local dev only] --> API
    API -- "GitHub API: diff, files, post review" --> GH
    API -- "user login (OAuth via GitHub App)" --> APP

    subgraph Backend
        API --> BG[Background task]
        BG --> GRAPH[LangGraph review workflow]
        GRAPH --> RAG[RAG: hybrid search]
        IDX[Indexer: Tree-sitter → embeddings]
    end

    GRAPH -- "LLM calls" --> GEM[Gemini API]
    IDX -- "embeddings" --> GEM
    RAG --> DB[(Postgres + pgvector)]
    IDX --> DB
    BG --> DB
```

### Components
| Component | Responsibility |
|---|---|
| **Dashboard** (Next.js + TS + Tailwind) | Sign in, list repos/PRs, start review, poll status, show findings |
| **API layer** (FastAPI) | Auth endpoints, repo/PR endpoints, review endpoints, webhook endpoint |
| **GitHub client** | Fetch PR diffs and file contents, list repos, post PR reviews (as the App) |
| **Indexer** | Download repo files → Tree-sitter chunks → Gemini embeddings → store in DB |
| **Retriever** | Precise lookup (definitions/callers) + hybrid search (keyword + vector, RRF) |
| **Review workflow** (LangGraph) | `prepare_context` → 3 agents in parallel → `merge_results` |
| **Database** (Postgres + pgvector) | Users, repos, reviews, findings, code chunks + vectors |

## 3. Review flow (sequence)
The same background job runs whether a review is started by a **webhook** (automatic) or by the **dashboard** (manual).

```mermaid
sequenceDiagram
    autonumber
    participant GH as GitHub
    participant UI as Dashboard
    participant API as FastAPI
    participant BG as Background task
    participant DB as Postgres
    participant LLM as Gemini

    alt Automatic (Step 7)
        GH->>API: POST /webhooks/github (pull_request opened/synchronize)
        API->>API: Verify X-Hub-Signature-256 on raw body
    else Manual (Step 3+)
        UI->>API: POST start review for PR
    end
    API->>DB: Create review (status = pending)
    API-->>GH: 202 Accepted (fast, < 10s)
    API->>BG: Start review job

    BG->>GH: Fetch PR diff + changed files
    BG->>DB: Ensure repo is indexed (Step 4)
    BG->>BG: prepare_context (filter files, budget, RAG)
    par Security / Correctness / Testing
        BG->>LLM: Agent prompt (+ search_codebase tool calls)
    end
    BG->>BG: merge_results (dedupe, sort)
    BG->>GH: Post PR review (event = COMMENT, inline comments) (Step 6)
    BG->>DB: Save findings + github_review_id, status = completed

    loop Every few seconds
        UI->>API: GET review status
        API->>DB: Read review + findings
        API-->>UI: status / findings
    end
```
If any step fails, the review is saved with `status = failed` and an error message, so the dashboard can show it.
Posting is the exception: if GitHub refuses the comments, the review still completes and the error is logged.

## 4. LangGraph review workflow
```mermaid
flowchart LR
    START((start)) --> PC[prepare_context<br/>plain Python]
    PC --> SEC[Security agent<br/>LLM]
    PC -.->|skipped if no code changed| TST[Testing agent<br/>LLM]
    PC --> COR[Correctness agent<br/>LLM]
    SEC --> MR[merge_results<br/>plain Python]
    COR --> MR
    TST --> MR
    MR --> END((end))
```

### Shared state (one object passed through the graph)
| Field | Written by | Content |
|---|---|---|
| `repository_id`, `repo_full_name`, `installation_id`, `pr_number`, `pr_title` | input | which PR to review |
| `diff` | `prepare_context` | filtered diff hunks within the token budget + list of skipped files |
| `related` | `prepare_context` | retrieved code chunks (definitions, callers, hybrid results) |
| `findings` | each agent | findings tagged with the agent. Uses an **append reducer** (`operator.add`) so parallel agents don't overwrite each other |
| `tokens` | each agent | summed with the same kind of reducer |
| `merged` | `merge_results` | deduplicated list, sorted by severity |

### Nodes
- **`prepare_context`** (no LLM): filters files, builds the diff within the budget, and runs RAG **once** so all agents share it.
- **`choose_agents`** (router, no LLM): picks which agents run from the risk-tier rules below.
- **Agents** (LLM): same shared prompt, with each agent's task added at the end (cache-friendly). Each runs a small
  agent loop with two tools: `SearchCodebase(query)` (hybrid search, only code it doesn't have yet, **max 3 calls**) and
  `SubmitFindings(findings)`, which ends the loop with a Pydantic `list[Finding]`. Every turn must call one of the two.
- **`merge_results`** (no LLM): merges the lists, removes duplicates (two different agents, same file, at most 3 lines
  apart and 45% of the words in common; a missing test never duplicates a bug) and sorts high → low.

### Rule-based risk tiers (Step 5, no LLM)
| Condition | Effect |
|---|---|
| Fewer than 5 added lines of code (small or docs-only PR) | Agents run **without** the search tool |
| No code files changed | **Skip** the Testing agent |
| Anything reviewable changed | **Always** run Security and Correctness |
| Nothing reviewable (only lockfiles, images…) | No agent runs |

## 5. RAG pipeline

### 5.1 Indexing (offline, per repo)
```mermaid
flowchart LR
    A[Repo files via GitHub API] --> B[Filter: .py .js .ts .tsx .jsx<br/>skip vendored / generated]
    B --> C[Tree-sitter parse]
    C --> D[Chunks = functions / classes<br/>+ file path + start/end lines]
    D --> E[Gemini embeddings]
    D --> F[Postgres full-text tsvector]
    E --> G[(pgvector column)]
    F --> G2[(same table)]
```
- A repo is indexed on its first review. We store the commit SHA we indexed. If the default branch has moved since then, we re-index.
- Files are **only read and parsed, never executed.**

### 5.2 Retrieval (in `prepare_context`)
```mermaid
flowchart LR
    D[Changed functions<br/>from diff] --> P[1. Precise: definitions<br/>+ callers by name]
    D --> Q[2. Build search queries]
    Q --> K[Keyword search<br/>Postgres full-text]
    Q --> V[Vector search<br/>pgvector]
    K --> R[RRF merge]
    V --> R
    P --> CTX[Context for agents<br/>within token budget]
    R -->|top few chunks| CTX
```
1. **Precise first:** Tree-sitter finds the changed functions. We pull their definitions and callers by exact name.
2. **Hybrid fill:** keyword search finds exact identifiers. Vector search finds code with similar meaning.
3. **Reciprocal Rank Fusion:** `score(chunk) = Σ 1 / (k + rank_in_list)` with `k = 60`. It merges the two ranked lists
   without having to normalize their very different score scales.

### 5.3 Agentic RAG (Step 5)
Each agent can call `search_codebase(query)`, which runs the same hybrid search. Example: the Testing agent searches
for existing tests of a changed function. There is a hard cap of **3 calls per agent** to bound cost and latency.

## 6. Prompt structure and token budget
Prompts are ordered for **cache-friendliness**: stable parts first, changing parts last.
```
[1] Fixed system instructions (role, rules, output schema)    ← identical across reviews
[2] Shared PR context (diff hunks, RAG context)               ← identical across the 3 agents
[3] Agent-specific instructions (Security / Correctness / …)  ← differs per agent
```
- No dates, IDs or other changing values at the start of prompts.
- Diff hunks with about 3 lines of context, not whole files. Files are added until the token budget is reached, and the rest are listed by name.
- Skipped: lockfiles, binaries/images, minified or generated files, deletion-only hunks.
- Target: **~25K–45K tokens** per typical PR.

## 7. GitHub integration
| Need | How |
|---|---|
| User login | GitHub App **user authorization** flow ("Sign in with GitHub") → user access token |
| Read repos / PRs / files | **Installation access token** (App JWT signed with the private key → token per installation) |
| Post comments | `POST` a PR review with `event: "COMMENT"` and inline comments (fixes as normal code blocks). Never approve, request changes or merge |
| Webhooks | `pull_request` (opened, synchronize). smee.io forwards them to localhost during development |
| Permissions | Contents: read · Pull requests: read & write · Metadata: read |

## 8. Security (prototype baseline)
- Secrets (Gemini key, App private key, client secret, webhook secret) live in `.env` (gitignored). `.env.example` is committed.
- Webhook HMAC (`X-Hub-Signature-256`) is verified on the **raw body** with a constant-time compare before parsing.
- Reviewed code is **never executed**. It is only parsed (Tree-sitter) and sent to the LLM as text.
- Webhooks are acknowledged immediately, and the work happens in a background task.
- The bot can only comment (enforced by the review `event` and the minimal App permissions).

## 9. Tech trade-offs
| Choice | Over | Why |
|---|---|---|
| LangGraph | Plain loops / LangChain AgentExecutor / CrewAI | Explicit graph, shared typed state, built-in parallel branches; easy to explain and debug |
| Thin LangChain (`langchain-core` + `langchain-google-genai`) | Full LangChain chains/retrievers | We only need the model wrapper, `@tool` and structured output. RAG is our own code, so we understand it |
| Postgres + pgvector | Pinecone / Chroma / Weaviate | One database for app data + vectors + full-text search. Hybrid search can run in SQL |
| Hybrid search + RRF | Vector-only search | Code is full of exact identifiers that embeddings match poorly. Keyword search catches them |
| Tree-sitter chunks | Fixed-size text chunks | Chunks are whole functions/classes with line numbers, so they are meaningful units and can be cited precisely |
| 3 specialist agents | 1 general agent | Focused prompts give better findings. They run in parallel, so it isn't slower. Each can be tuned separately |
| Plain-function coordinator/merger | LLM supervisor agent | Deterministic, free and fast. No reason to spend tokens on routing or dedup |
| GitHub App | OAuth App + personal token | Login, webhooks and bot comments in one, with fine-grained permissions |
| FastAPI background task + polling | Redis/Celery queue, WebSockets | Enough for a prototype with no extra infrastructure. A queue is listed under Later |
| Gemini (model from `.env`) | Hardcoded model | Long context, one key for LLM + embeddings. Swapping models is a config change |
