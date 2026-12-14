"""Small helpers for calling GitHub over HTTP (with httpx, an async HTTP client)."""
import httpx

from app.config import settings

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API_URL = "https://api.github.com"

TIMEOUT_SECONDS = 10


class GitHubError(Exception):
    """GitHub answered, but with an error (e.g. an expired or already-used login code)."""


def api_headers(token: str) -> dict[str, str]:
    """Headers GitHub's REST API expects on every call."""
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def exchange_code_for_token(code: str, redirect_uri: str) -> dict:
    """Trade the one-time login `code` for a user access token.

    Returns GitHub's JSON: access_token, expires_in (seconds), refresh_token, ...
    """
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        resp = await client.post(
            GITHUB_TOKEN_URL,
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
    resp.raise_for_status()
    data = resp.json()
    # GitHub reports a bad code with HTTP 200 and an "error" field, so check the body too.
    if "access_token" not in data:
        raise GitHubError(data.get("error_description") or data.get("error") or "token exchange failed")
    return data


async def get_authenticated_user(token: str) -> dict:
    """Return the GitHub profile (id, login, avatar_url, ...) of the user who owns `token`."""
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        resp = await client.get(f"{GITHUB_API_URL}/user", headers=api_headers(token))
    resp.raise_for_status()
    return resp.json()
