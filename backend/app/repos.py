import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_session
from app.db import get_db
from app.github import list_open_pulls, list_user_repos
from app.models import Repository, Review, UserSession

router = APIRouter(tags=["repos"])


def github_error(e: httpx.HTTPError) -> HTTPException:
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        if status == 401:
            return HTTPException(401, "GitHub login expired, please sign in again")
        if status in (403, 404):
            # same as github: don't reveal whether a repo exists if you can't access it
            return HTTPException(404, "Repository not found")
    return HTTPException(502, "Could not reach GitHub")


@router.get("/repos")
async def get_repos(session: UserSession = Depends(get_current_session)):
    try:
        repos = await list_user_repos(session.github_access_token)
    except httpx.HTTPError as e:
        raise github_error(e)

    return [
        {
            "github_repo_id": repo["id"],
            "full_name": repo["full_name"],
            "private": repo["private"],
            "default_branch": repo["default_branch"],
            "installation_id": repo["installation_id"],
        }
        for repo in repos
    ]


@router.get("/repos/{owner}/{repo}/pulls")
async def get_pulls(
    owner: str,
    repo: str,
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    try:
        pulls = await list_open_pulls(session.github_access_token, owner, repo)
    except httpx.HTTPError as e:
        raise github_error(e)

    # newest review of each pr, so the dashboard can show its status
    latest_reviews = {}
    if pulls:
        reviews = await db.scalars(
            select(Review)
            .join(Repository)
            .where(Repository.github_repo_id == pulls[0]["base"]["repo"]["id"])
            .order_by(Review.id.desc())
        )
        for review in reviews:
            if review.pr_number not in latest_reviews:
                latest_reviews[review.pr_number] = {
                    "id": review.id,
                    "status": review.status,
                    "head_sha": review.head_sha,
                }

    return [
        {
            "number": pr["number"],
            "title": pr["title"],
            "author": pr["user"]["login"],
            "head_sha": pr["head"]["sha"],
            "updated_at": pr["updated_at"],
            "url": pr["html_url"],
            "latest_review": latest_reviews.get(pr["number"]),
        }
        for pr in pulls
    ]
