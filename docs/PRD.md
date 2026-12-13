# PRD — CodeSense: AI Pull Request Reviewer

**Status:** Prototype · **Owner:** Krishna Gupta · **Last updated:** 2026-12-12

## 1. Summary
CodeSense is an AI code reviewer for GitHub pull requests (PRs) in Python, JavaScript and TypeScript.
When a PR is opened or updated, three specialist AI agents (**Security**, **Correctness**, **Testing**) review the
changed code. They use RAG over the whole repository to understand context. Their findings, each with a suggested fix,
appear on a web dashboard and as inline comments on the GitHub PR.

## 2. Problem
- **Reviews are slow.** PRs often wait hours or days for a human reviewer, which blocks the author.
- **Reviewers miss things.** Under time pressure, humans skim. Security holes, unhandled edge cases and missing tests slip through.
- **Diff-only tools lack context.** A reviewer that sees only the changed lines can't tell if a function change breaks
  its callers elsewhere, or if tests already exist.

## 3. Target users
| User | Need |
|---|---|
| **PR author** (developer) | Fast, specific feedback with ready-to-apply fixes before a human looks at the PR. |
| **Human reviewer** / maintainer | The obvious issues are already flagged, so their time goes to design and logic. |
| **Small team / solo maintainer** | A "second pair of eyes" when there is no dedicated reviewer. |

## 4. Goals
1. Review a typical PR automatically within **~60 seconds** of it being opened or updated.
2. Find **concrete, actionable** issues in three areas: security, correctness and testing.
3. Use **codebase context** (RAG), not just the diff, so findings are accurate.
4. Give every finding a **location** (file + line), **severity** and **suggested fix**.
5. Keep cost low: **~25K–45K tokens** per typical PR.

## 5. Non-goals
- Replacing human reviewers. The bot only **comments**. It never approves, requests changes or merges.
- Style, formatting or subjective "maintainability" feedback. Linters already do this, and it adds noise.
- Running or testing the reviewed code. We **never execute** code from the reviewed repository.

## 6. User flow
```mermaid
flowchart LR
    A[Developer opens / updates PR] --> B[GitHub sends webhook]
    B --> C[CodeSense reviews in background]
    C --> D[Inline comments on the PR]
    C --> E[Findings on dashboard]
    F[User signs in with GitHub] --> G[Picks repo → PR] --> E
    G -->|Manual trigger| C
```

## 7. Prototype features
| # | Feature | Build step |
|---|---|---|
| F1 | **Sign in with GitHub** (GitHub App user authorization) | 2 |
| F2 | **Dashboard:** list the user's repos and each repo's open PRs | 2 |
| F3 | **Manual review:** click "Review" on a PR; status updates by polling; findings shown grouped by severity | 3 |
| F4 | **Smart input:** skip lockfiles, binaries and generated files; send changed hunks only, within a token budget | 3 |
| F5 | **Codebase RAG:** Tree-sitter function/class chunks, hybrid search (keyword + vector, merged with RRF) | 4 |
| F6 | **3 parallel specialist agents** (LangGraph), each able to search the codebase (max 3 searches) | 5 |
| F7 | **Merge & dedupe:** combine findings, remove duplicates, sort by severity (no LLM) | 5 |
| F8 | **Rule-based risk tiers:** e.g. skip the Testing agent for docs-only PRs | 5 |
| F9 | **GitHub PR comments:** inline review comments with suggested-fix code blocks | 6 |
| F10 | **Automatic reviews** on PR opened / synchronize via webhook | 7 |

### Finding format (every agent)
| Field | Example |
|---|---|
| `file` | `app/routes/users.py` |
| `line` | `42` |
| `severity` | `high` / `medium` / `low` |
| `title` | SQL injection in user search |
| `explanation` | User input is formatted directly into the SQL string… |
| `suggested_fix` | Code using a parameterized query |

## 8. Out of scope (prototype)
Evals and benchmarks, LangSmith observability, prompt-injection guardrails and secret redaction, human-in-the-loop
approval, 👍/👎 feedback memory, a verifier agent, Redis job queue, MCP server, bring-your-own-key, deployment, CI,
and languages other than Python/JS/TS. These are listed in CLAUDE.md under **Later**.

## 9. Success criteria
The prototype is done when:
1. **End-to-end works:** opening a PR on a test repo leads to inline comments on GitHub and findings on the dashboard, with no manual steps.
2. **It finds planted bugs:** on a small set of test PRs with known issues (e.g. a SQL injection, a missing null/None check,
   a new function with no tests), the matching agent flags each one at the correct file and line.
3. **Context helps:** at least one test PR includes an issue that can only be found with RAG (e.g. a changed function signature that breaks a caller in another file), and it is caught.
4. **Fast:** a typical PR (< ~10 changed files) is reviewed in **≤ 60 s**. The webhook is acknowledged in **< 10 s**, as GitHub requires.
5. **Efficient:** a typical PR uses **~25K–45K tokens** in total (logged per review).
6. **Safe:** the webhook signature is verified, secrets live only in `.env`, and the bot only ever posts `COMMENT` reviews.

## 10. Risks & mitigations
| Risk | Mitigation |
|---|---|
| Noisy or false-positive findings | Narrow agent scopes; structured output; dedupe; no style comments |
| Large PRs exceed token budget | Diff hunks only + budget; remaining files listed by name |
| LLM returns malformed output | Pydantic structured output with validation |
| Reviews too slow for webhook timeout | Acknowledge immediately, review in a background task |
| Agents loop on tool calls | Hard limit of 3 `search_codebase` calls per agent |
