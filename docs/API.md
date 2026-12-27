# API — CodeSense Backend

**Status:** Prototype design · **Last updated:** 2026-12-23
FastAPI backend at `http://localhost:8000`. The dashboard runs at `http://localhost:3000`.
See [ARCHITECTURE.md](ARCHITECTURE.md) for the flows and [DATABASE.md](DATABASE.md) for the tables.

## 1. Conventions
- **Format:** JSON in and out. Errors use FastAPI's default shape: `{"detail": "message"}`.
- **Auth:** a session cookie (`session_id`, `HttpOnly`, `SameSite=Lax`) set at login. Endpoints marked 🔒 return `401` without a valid session.
- **Repo access check:** every 🔒 repo/PR/review endpoint first confirms **with the user's own GitHub token** that the user can
  see that repo. Only then does the backend use the GitHub App's installation token. This stops a signed-in user from
  reviewing, or reading reviews of, a repo they don't have access to. If the check fails, the endpoint returns `404`, so it doesn't reveal that the repo exists.
- **CORS:** only the dashboard origin is allowed, with credentials (cookies).
- **Repo identity in URLs:** `{owner}/{repo}`, the same as GitHub.

## 2. Endpoint summary
| Method | Path | Auth | Purpose | Step |
|---|---|---|---|---|
| GET | `/health` | — | Liveness check (API + DB reachable) | 1 |
| GET | `/auth/login` | — | Redirect to GitHub "Sign in" | 2 |
| GET | `/auth/callback` | — | GitHub redirects back here; creates session | 2 |
| POST | `/auth/logout` | 🔒 | End session | 2 |
| GET | `/me` | 🔒 | Current user | 2 |
| GET | `/repos` | 🔒 | Repos the user can access where the App is installed | 2 |
| GET | `/repos/{owner}/{repo}/pulls` | 🔒 | Open PRs of a repo | 2 |
| POST | `/repos/{owner}/{repo}/pulls/{number}/reviews` | 🔒 | Start a review | 3 |
| GET | `/repos/{owner}/{repo}/pulls/{number}/reviews` | 🔒 | Review history for a PR | later |
| GET | `/reviews` | 🔒 | Review history of all visible repos, with finding counts | dashboard |
| GET | `/reviews/{review_id}` | 🔒 | Review status + findings (polled) | 3 |
| GET | `/reviews/{review_id}/files` | 🔒 | Diff of the reviewed commit + skipped files | dashboard |
| POST | `/webhooks/github` | HMAC | GitHub webhook receiver | 7 |

## 3. Health (Step 1)
### `GET /health`
`200 {"status": "ok", "database": "ok"}`. Returns `503` if the database is unreachable.

## 4. Auth (Step 2)
Uses the **GitHub App user authorization flow** (OAuth-style "Sign in with GitHub").

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant API as FastAPI
    participant GH as GitHub
    B->>API: GET /auth/login
    API-->>B: 302 to github.com/login/oauth/authorize?client_id&state (state also in short-lived cookie)
    B->>GH: User approves
    GH-->>B: 302 to /auth/callback?code&state
    B->>API: GET /auth/callback?code&state
    API->>API: Check state matches cookie (CSRF protection)
    API->>GH: Exchange code (+ client secret) for user access token
    API->>GH: GET /user
    API->>API: Upsert user, create session (token stored server-side)
    API-->>B: Set-Cookie session_id, 302 to dashboard
```

### `GET /auth/login`
Generates a random `state`, stores it in a short-lived cookie and redirects (`302`) to GitHub.

### `GET /auth/callback?code=…&state=…`
Verifies `state` and exchanges `code` for a user access token. Then it upserts `users`, creates a `sessions` row, sets the
`session_id` cookie and redirects to the dashboard. If `state` doesn't match or the exchange fails, it returns `400`.

### `POST /auth/logout` 🔒
Deletes the session row and clears the cookie. Returns `204`.

### `GET /me` 🔒
```json
{ "id": 1, "login": "octocat", "avatar_url": "https://avatars.githubusercontent.com/u/1" }
```

## 5. Repos & PRs (Step 2)
### `GET /repos` 🔒
Repos the user can access **and** where the CodeSense App is installed. This is read live from GitHub
(`GET /user/installations` → each installation's repositories) and not stored.
```json
[
  { "github_repo_id": 123, "full_name": "octocat/shop-api", "private": true,
    "default_branch": "main", "installation_id": 456 }
]
```

### `GET /repos/{owner}/{repo}/pulls` 🔒
Open PRs (up to 50), read with the user's own token. If GitHub returns 403 or 404, we return `404`. If the user's GitHub token
expired, we return `401`. If GitHub can't be reached, we return `502`.
```json
[
  { "number": 42, "title": "Add user search", "author": "octocat",
    "head_sha": "a1b2c3d", "updated_at": "2026-12-13T10:00:00Z",
    "url": "https://github.com/octocat/shop-api/pull/42" }
]
```
From Step 3, each PR also has `latest_review`: `{ "id", "status", "head_sha" }` of its newest review, or `null`.

## 6. Reviews (Step 3)
### `POST /repos/{owner}/{repo}/pulls/{number}/reviews` 🔒
Starts a review of the PR's **current head commit** in a background task.
- `202 Accepted`: new review created.
- `200 OK`: a review for this exact `head_sha` already exists. It is returned instead of starting a duplicate (see the unique constraint in DATABASE.md).
- If that earlier review `failed` (e.g. Gemini rate limit), it is run again and `202` is returned with the same `id`.
```json
{ "id": 7, "status": "pending", "head_sha": "a1b2c3d" }
```

### `GET /repos/{owner}/{repo}/pulls/{number}/reviews` 🔒 (later)
Review history for the PR, newest first. Returns `id`, `status`, `head_sha`, `trigger`, `created_at` and `completed_at`, without findings.
Not built yet: the dashboard only needs each PR's `latest_review`, which `GET /repos/{owner}/{repo}/pulls` already returns.

### `GET /reviews` 🔒
The newest 200 reviews in repos the user can see on GitHub (checked at most a minute ago), newest first. Counts instead of the
findings themselves.
```json
[
  { "id": 7, "repo": "octocat/shop-api", "pr_number": 42, "pr_title": "Add user search", "trigger": "webhook",
    "status": "completed", "created_at": "2026-12-13T10:01:00Z", "completed_at": "2026-12-13T10:01:48Z",
    "severities": { "high": 1, "medium": 0, "low": 2 },
    "agents": { "security": 1, "correctness": 1, "testing": 1 } }
]
```

### `GET /reviews/{review_id}` 🔒
The dashboard **polls** this every few seconds until `status` is `completed` or `failed`.
```json
{
  "id": 7,
  "repo": "octocat/shop-api",
  "pr_number": 42,
  "pr_title": "Add user search",
  "head_sha": "a1b2c3d",
  "trigger": "manual",
  "status": "completed",
  "error": null,
  "tokens_used": 31250,
  "github_review_id": 6465553448,
  "created_at": "2026-12-13T10:01:00Z",
  "completed_at": "2026-12-13T10:01:48Z",
  "findings": [
    {
      "agent": "security",
      "file_path": "app/routes/users.py",
      "line": 42,
      "severity": "high",
      "title": "SQL injection in user search",
      "explanation": "The `q` query parameter is formatted directly into the SQL string, so an attacker can run arbitrary SQL.",
      "suggested_fix": "cur.execute(\"SELECT * FROM users WHERE name = %s\", (q,))"
    }
  ],
  "agents": [
    {
      "agent": "security",
      "status": "completed",
      "searches": [{ "query": "callers of require_admin", "found": ["delete_user", "update_price"] }],
      "findings_count": 2
    }
  ]
}
```
`findings` is empty until the review is `completed`. They are sorted by severity (high → low).
`agents` is updated while the review runs, always in the order security, correctness, testing. `status` is `pending`, `running`,
`completed`, `failed`, `skipped` or `stopped`. `findings_count` can be higher than the agent's findings in the list, because a
problem two agents found is listed once. It is empty for reviews from before this was saved.
`github_review_id` is the PR review the bot posted, or `null` if nothing was posted.
When `status` is `failed`, `error` holds a short message for the dashboard (the full error is only in the server log).

### `GET /reviews/{review_id}/files` 🔒
The changed files at the **reviewed** commit, read live from GitHub with the user's own token.
```json
{
  "outdated": false,
  "files": [
    { "path": "app/users.py", "status": "modified", "additions": 8, "deletions": 0,
      "patch": "@@ -24,3 +24,11 @@ …", "skipped": null },
    { "path": "package-lock.json", "status": "modified", "additions": 900, "deletions": 20,
      "patch": null, "skipped": "lockfile" }
  ]
}
```
`outdated` is `true` when the PR has newer commits than the reviewed one. Files the agents didn't see have `skipped` (the reason)
and no `patch`.

## 7. Webhook (Step 7)
### `POST /webhooks/github`
Called by GitHub. In local development, smee.io forwards it. It has no session; it is authenticated by an **HMAC signature**.

| Header | Use |
|---|---|
| `X-Hub-Signature-256` | `sha256=<HMAC of raw body with webhook secret>` |
| `X-GitHub-Event` | Only `pull_request` is handled |
| `X-GitHub-Delivery` | Unique delivery id, used for logging |

**Processing order:**
1. Read the **raw body** bytes (before JSON parsing). Compute the HMAC-SHA256 with the webhook secret and compare it with the header
   using a **constant-time** compare. If it doesn't match, return `401`, and nothing else runs.
2. If the event isn't `pull_request`, or the action isn't `opened` / `synchronize`, return `204` (ignored).
3. Upsert the repo (with `installation_id` from the payload) and create a review (`trigger = webhook`) for `pull_request.head.sha`.
   If that commit already has a review, it isn't run again and that review is returned. A failed one is run again, so
   "Redeliver" in the GitHub App settings works as a retry.
4. Return `202` **immediately** (GitHub expects a reply within 10 s). The review runs in a background task. At the end it posts
   the findings to the PR as a review with `event: "COMMENT"` (Step 6).

## 8. Status codes used
| Code | Meaning here |
|---|---|
| `200` | OK / existing review returned |
| `202` | Review accepted, running in background |
| `204` | Success with no body (logout, ignored webhook event) |
| `302` | Login redirects |
| `400` | Bad OAuth `state` or code |
| `401` | Not signed in / bad webhook signature |
| `404` | Not found **or** the user has no access to the repo |
| `503` | Database unreachable (`/health`) |
