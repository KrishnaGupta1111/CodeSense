import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.reviews import create_review, run_review

logger = logging.getLogger(__name__)
router = APIRouter(tags=["webhooks"])

# opened = new pr, synchronize = new commits pushed to it
REVIEW_ACTIONS = {"opened", "synchronize"}


def is_valid_signature(body: bytes, signature: str) -> bool:
    digest = hmac.new(settings.github_webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    # compare_digest always takes the same time, so an attacker can't guess the signature character by character
    return hmac.compare_digest(f"sha256={digest}".encode(), signature.encode())


@router.post("/webhooks/github", status_code=202)
async def github_webhook(request: Request, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    # the signature is over the exact bytes github sent, so check it before parsing the json
    body = await request.body()
    if not is_valid_signature(body, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(401, "Invalid signature")

    if request.headers.get("X-GitHub-Event") != "pull_request":
        return Response(status_code=204)
    event = json.loads(body)
    if event["action"] not in REVIEW_ACTIONS:
        return Response(status_code=204)

    pr = event["pull_request"]
    review, is_new = await create_review(db, pr, event["installation"]["id"], trigger="webhook")
    logger.info(
        "%s#%s %s: %s",
        event["repository"]["full_name"],
        pr["number"],
        event["action"],
        f"starting review {review.id}" if is_new else f"commit already has review {review.id}",
    )

    # github waits max 10 seconds for an answer, so the review itself runs after we reply
    if is_new:
        background_tasks.add_task(run_review, review.id)
    return {"id": review.id, "status": review.status, "head_sha": review.head_sha}
