import httpx

from app.config import settings

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
API_URL = "https://api.github.com"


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
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.get(f"{API_URL}/user", headers=github_headers(token))
    res.raise_for_status()
    return res.json()


async def list_user_repos(token: str) -> list[dict]:
    # with a user token, github only returns repos where our app is installed AND the user has access
    repos = []
    async with httpx.AsyncClient(timeout=10) as client:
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
    return repos


async def list_open_pulls(token: str, owner: str, repo: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.get(
            f"{API_URL}/repos/{owner}/{repo}/pulls",
            headers=github_headers(token),
            params={"state": "open", "per_page": 50},
        )
    res.raise_for_status()
    return res.json()
