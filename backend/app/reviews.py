import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from langchain_core.exceptions import ModelAPIError, ModelConnectionError, ModelRateLimitError, ModelTimeoutError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_session
from app.db import SessionLocal, get_db
from app.diff import PreparedDiff, prepare_diff
from app.github import get_installation_token, get_pull, get_repo, get_repo_installation_id, list_pull_files
from app.indexer import index_repository
from app.models import CodeChunk, Finding, Repository, Review, UserSession
from app.repos import github_error
from app.reviewer import review_diff
from app.search import find_related_code

logger = logging.getLogger(__name__)
router = APIRouter(tags=["reviews"])

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@router.post("/repos/{owner}/{repo}/pulls/{number}/reviews", status_code=202)
async def start_review(
    owner: str,
    repo: str,
    number: int,
    response: Response,
    background_tasks: BackgroundTasks,
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    # read the pr with the user's own token first, if they can't see it they can't review it
    try:
        pr = await get_pull(session.github_access_token, owner, repo, number)
        installation_id = await get_repo_installation_id(owner, repo)
    except httpx.HTTPError as e:
        raise github_error(e)

    gh_repo = pr["base"]["repo"]
    repository = await db.scalar(select(Repository).where(Repository.github_repo_id == gh_repo["id"]))
    if repository is None:
        repository = Repository(github_repo_id=gh_repo["id"])
        db.add(repository)
    repository.full_name = gh_repo["full_name"]
    repository.default_branch = gh_repo["default_branch"]
    repository.installation_id = installation_id
    await db.flush()  # so repository.id is set

    head_sha = pr["head"]["sha"]
    review = await db.scalar(
        select(Review).where(
            Review.repository_id == repository.id,
            Review.pr_number == number,
            Review.head_sha == head_sha,
        )
    )

    # this commit was already reviewed (or is being reviewed), return that one
    if review is not None and review.status != "failed":
        await db.commit()
        response.status_code = 200
        return {"id": review.id, "status": review.status, "head_sha": review.head_sha}

    if review is None:
        review = Review(
            repository_id=repository.id,
            pr_number=number,
            pr_title=pr["title"],
            head_sha=head_sha,
            triggered_by_user_id=session.user_id,
        )
        db.add(review)
    else:
        # the last try failed (e.g. gemini rate limit), so run it again
        review.status = "pending"
        review.error = None
        review.completed_at = None
    await db.commit()

    # runs after the response is sent, the dashboard polls GET /reviews/{id} meanwhile
    background_tasks.add_task(run_review, review.id)
    return {"id": review.id, "status": review.status, "head_sha": review.head_sha}


@router.get("/reviews/{review_id}")
async def get_review(
    review_id: int,
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    review = await db.get(Review, review_id)
    if review is None:
        raise HTTPException(404, "Review not found")

    # only show it if the user can still see the repo on github
    repository = await db.get(Repository, review.repository_id)
    owner, name = repository.full_name.split("/")
    try:
        await get_repo(session.github_access_token, owner, name)
    except httpx.HTTPError as e:
        raise github_error(e)

    findings = list(await db.scalars(select(Finding).where(Finding.review_id == review.id)))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.file_path, f.line))

    return {
        "id": review.id,
        "repo": repository.full_name,
        "pr_number": review.pr_number,
        "pr_title": review.pr_title,
        "head_sha": review.head_sha,
        "trigger": review.trigger,
        "status": review.status,
        "error": review.error,
        "tokens_used": review.tokens_used,
        "created_at": review.created_at,
        "completed_at": review.completed_at,
        "findings": [
            {
                "agent": f.agent,
                "file_path": f.file_path,
                "line": f.line,
                "severity": f.severity,
                "title": f.title,
                "explanation": f.explanation,
                "suggested_fix": f.suggested_fix,
            }
            for f in findings
        ],
    }


async def run_review(review_id: int):
    # background job, so it opens its own db session (the request's one is already closed)
    async with SessionLocal() as db:
        review = await db.get(Review, review_id)
        repository = await db.get(Repository, review.repository_id)
        review.status = "running"
        await db.commit()

        try:
            owner, name = repository.full_name.split("/")
            token = await get_installation_token(repository.installation_id)
            files = await list_pull_files(token, owner, name, review.pr_number)
            diff = prepare_diff(files)

            findings, tokens = [], 0
            if diff.included:  # every file was skipped (lockfiles, images...), nothing to send
                related = await get_related_code(repository.id, files, diff, review.pr_title)
                logger.info(
                    "review %s: %d related chunks: %s",
                    review_id,
                    len(related),
                    ", ".join(f"{chunk.file_path}:{chunk.symbol_name}" for chunk in related),
                )
                findings, tokens = await review_diff(review.pr_title, diff.text, related)
        except Exception as e:
            logger.exception("review %s failed", review_id)
            review.status = "failed"
            review.error = failure_message(e)
            review.completed_at = datetime.now(timezone.utc)
            await db.commit()
            return

        for f in findings:
            db.add(
                Finding(
                    review_id=review.id,
                    agent="correctness",  # only one agent for now, the other two come with langgraph
                    file_path=f.file,
                    line=f.line,
                    severity=f.severity,
                    title=f.title,
                    explanation=f.explanation,
                    suggested_fix=f.suggested_fix,
                )
            )
        review.status = "completed"
        review.tokens_used = tokens
        review.completed_at = datetime.now(timezone.utc)
        await db.commit()


async def get_related_code(repository_id: int, files: list[dict], diff: PreparedDiff, pr_title: str) -> list[CodeChunk]:
    # rag makes reviews better but must never break them, so on any error we review the diff only.
    # it gets its own db session, so a failure here can't leave the review's session broken
    try:
        async with SessionLocal() as db:
            repository = await db.get(Repository, repository_id)
            await index_repository(db, repository)  # skipped if the default branch didn't move
            return await find_related_code(db, repository_id, files, diff, pr_title)
    except Exception:
        logger.exception("could not get related code, reviewing the diff only")
        return []


def failure_message(e: Exception) -> str:
    # short text for the dashboard, the full error is in the server log
    if isinstance(e, ModelRateLimitError):
        return "Gemini rate limit reached, please try again in a minute"
    if isinstance(e, (ModelAPIError, ModelConnectionError, ModelTimeoutError)):
        return "Gemini is busy or unreachable right now, please try again in a minute"
    return "Review failed, please try again"


async def fail_unfinished_reviews():
    # background jobs die when the server stops, so anything still pending or running at startup is stuck
    try:
        async with SessionLocal() as db:
            await db.execute(
                update(Review)
                .where(Review.status.in_(["pending", "running"]))
                .values(status="failed", error="Server restarted during the review, please try again")
            )
            await db.commit()
    except Exception as e:
        logger.warning("could not clean up unfinished reviews: %s", e)
