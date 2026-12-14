import logging
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.github import AUTHORIZE_URL, GitHubError, exchange_code_for_token, get_github_user
from app.models import User, UserSession

logger = logging.getLogger(__name__)
router = APIRouter(tags=["auth"])

SESSION_COOKIE = "session_id"
STATE_COOKIE = "oauth_state"
SESSION_HOURS = 8  # same as github's user token lifetime


def callback_url() -> str:
    # must match the redirect URI in the github app settings
    return f"{settings.backend_url}/auth/callback"


def set_cookie(response: Response, name: str, value: str, max_age: int):
    # httponly: page js can't read it, samesite=lax: not sent on cross-site posts
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, samesite="lax", secure=settings.cookie_secure
    )


async def get_current_session(
    session_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> UserSession:
    if not session_id:
        raise HTTPException(401, "Not signed in")

    session = await db.get(UserSession, session_id)
    if session is None or session.expires_at < datetime.now(timezone.utc):
        raise HTTPException(401, "Not signed in")
    return session


@router.get("/auth/login")
async def login():
    # random value we check again in the callback, so a login can't be started by another site
    state = secrets.token_urlsafe(16)
    params = urlencode({"client_id": settings.github_client_id, "redirect_uri": callback_url(), "state": state})

    response = RedirectResponse(f"{AUTHORIZE_URL}?{params}")
    set_cookie(response, STATE_COOKIE, state, max_age=600)
    return response


@router.get("/auth/callback")
async def callback(
    code: str | None = None,
    state: str | None = None,
    oauth_state: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    # state has to match the cookie from /auth/login (compare_digest avoids timing attacks)
    if not code or not state or not oauth_state or not secrets.compare_digest(state.encode(), oauth_state.encode()):
        raise HTTPException(400, "Login failed, please try again")

    try:
        token_data = await exchange_code_for_token(code, callback_url())
        gh_user = await get_github_user(token_data["access_token"])
    except (GitHubError, httpx.HTTPError) as e:
        logger.warning("github login failed: %s", e)
        raise HTTPException(400, "Login failed, please try again")

    # first login creates the user, after that we just update name and avatar
    user = await db.scalar(select(User).where(User.github_user_id == gh_user["id"]))
    if user is None:
        user = User(github_user_id=gh_user["id"])
        db.add(user)
    user.login = gh_user["login"]
    user.avatar_url = gh_user.get("avatar_url")
    await db.flush()  # so user.id is set

    session = UserSession(
        id=secrets.token_urlsafe(32),
        user_id=user.id,
        github_access_token=token_data["access_token"],
        expires_at=datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS),
    )
    db.add(session)
    await db.commit()

    response = RedirectResponse(settings.frontend_url)
    set_cookie(response, SESSION_COOKIE, session.id, max_age=SESSION_HOURS * 3600)
    response.delete_cookie(STATE_COOKIE)
    return response


@router.post("/auth/logout", status_code=204)
async def logout(
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    await db.delete(session)
    await db.commit()

    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.get("/me")
async def me(
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, session.user_id)
    return {"id": user.id, "login": user.login, "avatar_url": user.avatar_url}
