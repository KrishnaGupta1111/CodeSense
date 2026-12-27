import logging
from collections import Counter
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from langchain_core.exceptions import ModelAPIError, ModelConnectionError, ModelRateLimitError, ModelTimeoutError
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_session
from app.db import SessionLocal, get_db
from app.diff import PreparedDiff, prepare_diff
from app.github import (
    compare_commits,
    create_pull_review,
    get_installation_token,
    get_pull,
    get_repo,
    get_repo_installation_id,
    list_user_repos,
)
from app.graph import AGENTS, SEVERITY_ORDER, AgentFinding, review_graph
from app.models import AgentRun, Finding, Repository, Review, UserSession
from app.repos import github_error

logger = logging.getLogger(__name__)
router = APIRouter(tags=["reviews"])

HISTORY_LIMIT = 200  # no paging yet, plenty for the dashboard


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

    review, is_new = await create_review(db, pr, installation_id, trigger="manual", user_id=session.user_id)
    if is_new:
        # runs after the response is sent, the dashboard polls GET /reviews/{id} meanwhile
        background_tasks.add_task(run_review, review.id)
    else:
        response.status_code = 200
    return {"id": review.id, "status": review.status, "head_sha": review.head_sha}


async def create_review(
    db: AsyncSession, pr: dict, installation_id: int, trigger: str, user_id: int | None = None
) -> tuple[Review, bool]:
    # used by the dashboard button and the webhook. False means this commit already has a review, so don't run it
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
            Review.pr_number == pr["number"],
            Review.head_sha == head_sha,
        )
    )

    # this commit was already reviewed (or is being reviewed), return that one
    if review is not None and review.status != "failed":
        await db.commit()
        return review, False

    if review is None:
        review = Review(
            repository_id=repository.id,
            pr_number=pr["number"],
            pr_title=pr["title"],
            head_sha=head_sha,
            trigger=trigger,
            triggered_by_user_id=user_id,
        )
        db.add(review)
    else:
        # the last try failed (e.g. gemini rate limit), so run it again.
        # new start time too, or the dashboard counts the time since the first try
        review.status = "pending"
        review.error = None
        review.created_at = datetime.now(timezone.utc)
        review.completed_at = None
    await db.commit()
    return review, True


@router.get("/reviews")
async def get_reviews(session: UserSession = Depends(get_current_session), db: AsyncSession = Depends(get_db)):
    # only reviews of repos the user can see on github. up to a minute old, so a refresh is instant
    try:
        repos = await list_user_repos(session.github_access_token, max_age=60)
    except httpx.HTTPError as e:
        raise github_error(e)

    rows = await db.execute(
        select(Review, Repository.full_name)
        .join(Repository)
        .where(Repository.github_repo_id.in_([repo["id"] for repo in repos]))
        .order_by(Review.created_at.desc())
        .limit(HISTORY_LIMIT)
    )
    reviews = [
        {
            "id": review.id,
            "repo": full_name,
            "pr_number": review.pr_number,
            "pr_title": review.pr_title,
            "trigger": review.trigger,
            "status": review.status,
            "created_at": review.created_at,
            "completed_at": review.completed_at,
            "severities": {"high": 0, "medium": 0, "low": 0},
            "agents": {"security": 0, "correctness": 0, "testing": 0},
        }
        for review, full_name in rows
    ]

    # one query for all the counts instead of one per review
    by_id = {review["id"]: review for review in reviews}
    counts = await db.execute(
        select(Finding.review_id, Finding.severity, Finding.agent, func.count())
        .where(Finding.review_id.in_(by_id))
        .group_by(Finding.review_id, Finding.severity, Finding.agent)
    )
    for review_id, severity, agent, count in counts:
        by_id[review_id]["severities"][severity] += count
        by_id[review_id]["agents"][agent] += count
    return reviews


async def get_visible_review(db: AsyncSession, session: UserSession, review_id: int) -> tuple[Review, Repository]:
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
    return review, repository


@router.get("/reviews/{review_id}")
async def get_review(
    review_id: int,
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    review, repository = await get_visible_review(db, session, review_id)
    findings = list(await db.scalars(select(Finding).where(Finding.review_id == review.id)))
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.file_path, f.line))
    # empty for reviews from before we saved this
    runs = list(await db.scalars(select(AgentRun).where(AgentRun.review_id == review.id)))
    runs.sort(key=lambda run: AGENTS.index(run.agent))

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
        "github_review_id": review.github_review_id,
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
        "agents": [
            {
                "agent": run.agent,
                "status": run.status,
                "searches": run.searches,
                "findings_count": run.findings_count,
            }
            for run in runs
        ],
    }


@router.get("/reviews/{review_id}/files")
async def get_review_files(
    review_id: int,
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    review, repository = await get_visible_review(db, session, review_id)
    owner, name = repository.full_name.split("/")
    token = session.github_access_token
    try:
        pr = await get_pull(token, owner, name, review.pr_number)
        # the reviewed commit, not the newest one, or the findings would point at the wrong lines after a push
        files = await compare_commits(token, owner, name, pr["base"]["sha"], review.head_sha)
    except httpx.HTTPError as e:
        raise github_error(e)

    # same filter as the review itself, so this is what the agents really saw
    diff = prepare_diff(files)
    skipped = {**diff.skipped, **{path: "too large for this review" for path in diff.over_budget}}
    return {
        "outdated": pr["head"]["sha"] != review.head_sha,
        "files": [
            {
                "path": file["filename"],
                "status": file["status"],
                "additions": file["additions"],
                "deletions": file["deletions"],
                "patch": None if file["filename"] in skipped else file["patch"],
                "skipped": skipped.get(file["filename"]),
            }
            for file in files
        ],
    }


async def run_review(review_id: int):
    # background job, so it opens its own db session (the request's one is already closed)
    async with SessionLocal() as db:
        review = await db.get(Review, review_id)
        repository = await db.get(Repository, review.repository_id)
        review.status = "running"
        # one row per agent, the graph keeps them up to date. a retry starts with new ones
        await db.execute(delete(AgentRun).where(AgentRun.review_id == review.id))
        db.add_all([AgentRun(review_id=review.id, agent=agent) for agent in AGENTS])
        await db.commit()

        try:
            # prepare_context -> security, correctness, testing in parallel -> merge_results
            result = await review_graph.ainvoke({
                "review_id": review.id,
                "repository_id": repository.id,
                "repo_full_name": repository.full_name,
                "installation_id": repository.installation_id,
                "pr_number": review.pr_number,
                "pr_title": review.pr_title,
            })
        except Exception as e:
            logger.exception("review %s failed", review_id)
            review.status = "failed"
            review.error = failure_message(e)
            review.completed_at = datetime.now(timezone.utc)
            await db.execute(
                update(AgentRun)
                .where(AgentRun.review_id == review.id, AgentRun.status.in_(["pending", "running"]))
                .values(status="stopped")
            )
            await db.commit()
            return

        # posted before the status changes, so the dashboard has the github link when it stops polling
        if result["diff"].included:
            review.github_review_id = await post_to_github(repository, review, result["merged"], result["diff"])

        for f in result["merged"]:
            db.add(
                Finding(
                    review_id=review.id,
                    agent=f.agent,
                    file_path=f.file,
                    line=f.line,
                    severity=f.severity,
                    title=f.title,
                    explanation=f.explanation,
                    suggested_fix=f.suggested_fix,
                )
            )
        review.status = "completed"
        review.tokens_used = result["tokens"]
        review.completed_at = datetime.now(timezone.utc)
        await db.commit()


async def post_to_github(
    repository: Repository, review: Review, findings: list[AgentFinding], diff: PreparedDiff
) -> int | None:
    owner, name = repository.full_name.split("/")
    # if posting fails the findings are still on the dashboard, so the review itself doesn't fail
    try:
        body, comments = build_github_review(findings, diff)
        token = await get_installation_token(repository.installation_id)
        review_id = await create_pull_review(token, owner, name, review.pr_number, review.head_sha, body, comments)
    except httpx.HTTPStatusError as e:
        logger.error("github refused review %s: %s %s", review.id, e.response.status_code, e.response.text)
        return None
    except Exception:
        logger.exception("could not post review %s to github", review.id)
        return None
    logger.info("review %s posted to github with %d inline comments", review.id, len(comments))
    return review_id


def build_github_review(findings: list[AgentFinding], diff: PreparedDiff) -> tuple[str, list[dict]]:
    # one comment on a line outside the diff makes github reject the whole review, so those go in the summary
    comments = []
    outside_diff = []
    for f in findings:
        if f.line in diff.diff_lines.get(f.file, set()):
            comments.append({"path": f.file, "line": f.line, "side": "RIGHT", "body": comment_text(f)})
        else:
            outside_diff.append(f"`{f.file}:{f.line}`\n\n{comment_text(f)}")

    if not findings:
        summary = "No problems found in this pull request."
    else:
        counts = Counter(f.severity for f in findings)
        by_severity = ", ".join(f"{counts[s]} {s}" for s in SEVERITY_ORDER if counts[s])
        summary = f"Found {len(findings)} {'problem' if len(findings) == 1 else 'problems'}: {by_severity}."
    return "\n\n---\n\n".join([f"### CodeSense review\n\n{summary}", *outside_diff]), comments


def comment_text(f: AgentFinding) -> str:
    text = f"**{f.severity.capitalize()}: {f.title}**\n\n{f.explanation}"
    # "@app.get" in the model's text would notify the github user "app", an invisible space stops that
    text = text.replace("@", "@\u200b")
    if f.suggested_fix.strip():
        # a normal code block, not a github "suggestion": that one replaces only the commented line,
        # and our fixes are often a whole function. 4 backticks because the fix can contain 3
        language = f.file.rsplit(".", 1)[-1]
        text += f"\n\nSuggested fix:\n\n````{language}\n{f.suggested_fix}\n````"
    return f"{text}\n\n<sub>{f.agent} agent</sub>"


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
            await db.execute(
                update(AgentRun).where(AgentRun.status.in_(["pending", "running"])).values(status="stopped")
            )
            await db.commit()
    except Exception as e:
        logger.warning("could not clean up unfinished reviews: %s", e)
