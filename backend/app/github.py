import time
from pathlib import Path

import httpx
import jwt

from app.config import settings

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
API_URL = "https://api.github.com"

# one client for all api calls. creating one takes ~0.3s (it loads the ssl certificates) and blocks every other
# request meanwhile. it also keeps connections open, which saves a handshake per call
client = httpx.AsyncClient(timeout=10, limits=httpx.Limits(keepalive_expiry=30))

# token -> (when we asked, repos). github needs ~0.7s to answer
repo_cache: dict[str, tuple[float, list[dict]]] = {}


class GitHubError(Exception):
    pass


def github_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def exchange_code_for_token(code: str, redirect_uri: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.post(
            TOKEN_URL,
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
    res.raise_for_status()
    data = res.json()

    # github returns 200 even when the code is bad, the error is inside the body
    if "access_token" not in data:
        raise GitHubError(data.get("error_description", "could not get access token"))
    return data


async def get_github_user(token: str) -> dict:
    res = await client.get(f"{API_URL}/user", headers=github_headers(token))
    res.raise_for_status()
    return res.json()


async def list_user_repos(token: str, max_age: int = 0) -> list[dict]:
    # max_age: how many seconds old the answer may be. 0 always asks github
    now = time.monotonic()
    if token in repo_cache and now - repo_cache[token][0] < max_age:
        return repo_cache[token][1]

    # with a user token, github only returns repos where our app is installed AND the user has access
    repos = []
    res = await client.get(f"{API_URL}/user/installations", headers=github_headers(token))
    res.raise_for_status()

    for installation in res.json()["installations"]:
        res = await client.get(
            f"{API_URL}/user/installations/{installation['id']}/repositories",
            headers=github_headers(token),
            params={"per_page": 100},  # enough for now, no paging yet
        )
        res.raise_for_status()
        for repo in res.json()["repositories"]:
            repos.append({**repo, "installation_id": installation["id"]})

    # forget old tokens, so this doesn't grow forever
    for old in [t for t, (asked, _) in repo_cache.items() if now - asked > 3600]:
        del repo_cache[old]
    repo_cache[token] = (now, repos)
    return repos


async def list_open_pulls(token: str, owner: str, repo: str) -> list[dict]:
    res = await client.get(
        f"{API_URL}/repos/{owner}/{repo}/pulls",
        headers=github_headers(token),
        params={"state": "open", "per_page": 50},
    )
    res.raise_for_status()
    return res.json()


async def get_repo(token: str, owner: str, repo: str) -> dict:
    res = await client.get(f"{API_URL}/repos/{owner}/{repo}", headers=github_headers(token))
    res.raise_for_status()
    return res.json()


async def get_pull(token: str, owner: str, repo: str, number: int) -> dict:
    res = await client.get(f"{API_URL}/repos/{owner}/{repo}/pulls/{number}", headers=github_headers(token))
    res.raise_for_status()
    return res.json()


async def compare_commits(token: str, owner: str, repo: str, base: str, head: str) -> list[dict]:
    # the files changed between two commits, same format as list_pull_files. three dots: compare from where the
    # branch started, like the "files changed" tab of a pr
    res = await client.get(f"{API_URL}/repos/{owner}/{repo}/compare/{base}...{head}", headers=github_headers(token))
    res.raise_for_status()
    return res.json()["files"]


# --- calls made as the app itself (the bot), not as a user ---


def create_app_jwt() -> str:
    # short-lived token signed with the app's private key, proves to github that we are the app
    now = int(time.time())
    payload = {
        "iat": now - 60,  # a minute in the past in case our clock is a bit ahead of github's
        "exp": now + 9 * 60,  # github allows max 10 minutes
        "iss": settings.github_app_id,
    }
    private_key = Path(settings.github_private_key_path).read_text()
    return jwt.encode(payload, private_key, algorithm="RS256")


async def get_repo_installation_id(owner: str, repo: str) -> int:
    res = await client.get(f"{API_URL}/repos/{owner}/{repo}/installation", headers=github_headers(create_app_jwt()))
    res.raise_for_status()
    return res.json()["id"]


async def get_installation_token(installation_id: int) -> str:
    # this token lets the bot read the repos it's installed on, valid for 1 hour
    res = await client.post(
        f"{API_URL}/app/installations/{installation_id}/access_tokens",
        headers=github_headers(create_app_jwt()),
    )
    res.raise_for_status()
    return res.json()["token"]


async def get_branch_sha(token: str, owner: str, repo: str, branch: str) -> str:
    res = await client.get(f"{API_URL}/repos/{owner}/{repo}/branches/{branch}", headers=github_headers(token))
    res.raise_for_status()
    return res.json()["commit"]["sha"]


async def download_repo_archive(token: str, owner: str, repo: str, sha: str) -> bytes:
    # the whole repo at one commit as a .tar.gz, one request instead of one per file
    res = await client.get(
        f"{API_URL}/repos/{owner}/{repo}/tarball/{sha}",
        headers=github_headers(token),
        timeout=60,
        follow_redirects=True,
    )
    res.raise_for_status()
    return res.content


async def list_pull_files(token: str, owner: str, repo: str, number: int) -> list[dict]:
    # each file has filename, status (added/modified/removed/renamed) and patch (the diff text)
    res = await client.get(
        f"{API_URL}/repos/{owner}/{repo}/pulls/{number}/files",
        headers=github_headers(token),
        params={"per_page": 100},  # first 100 files is plenty for a prototype
    )
    res.raise_for_status()
    return res.json()


async def create_pull_review(
    token: str, owner: str, repo: str, number: int, commit_sha: str, body: str, comments: list[dict]
) -> int:
    # one review with all the inline comments, so the author gets a single notification
    res = await client.post(
        f"{API_URL}/repos/{owner}/{repo}/pulls/{number}/reviews",
        headers=github_headers(token),
        timeout=30,
        json={
            "commit_id": commit_sha,
            "event": "COMMENT",  # never APPROVE or REQUEST_CHANGES, the bot only comments
            "body": body,
            "comments": comments,
        },
    )
    res.raise_for_status()
    return res.json()["id"]
