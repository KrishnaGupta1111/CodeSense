"""Sign in with GitHub (OAuth via our GitHub App) + server-side sessions.

Flow (see docs/API.md §4):
  1. GET /auth/login     -> redirect the browser to GitHub, with a random `state`
  2. GitHub              -> user approves, GitHub redirects back with a one-time `code`
  3. GET /auth/callback  -> check `state`, trade `code` for a token, save user + session, set cookie
  4. Later requests      -> the `session_id` cookie identifies the user (get_current_session)
"""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.github import GITHUB_AUTHORIZE_URL, GitHubError, exchange_code_for_token, get_authenticated_user
from app.models import User, UserSession

logger = logging.getLogger(__name__)
router = APIRouter(tags=["auth"])

SESSION_COOKIE = "session_id"
STATE_COOKIE = "oauth_state"
STATE_MAX_AGE_SECONDS = 10 * 60          # the user has 10 minutes to finish logging in on GitHub
DEFAULT_SESSION_SECONDS = 8 * 60 * 60    # fallback; normally we use GitHub's token lifetime (also 8 hours)


def _callback_url() -> str:
    # Must exactly match the Redirect URI registered in the GitHub App settings.
    return f"{settings.backend_url}/auth/callback"


def _set_cookie(response: Response, key: str, value: str, max_age: int) -> None:
    response.set_cookie(
        key,
        value,
        max_age=max_age,
        httponly=True,                  # JavaScript in the page can't read it, so XSS can't steal it
        samesite="lax",                 # not sent on cross-site form posts, which blocks most CSRF tricks
        secure=settings.cookie_secure,  # HTTPS-only in production
    )


async def get_current_session(
    session_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> UserSession:
    """Dependency for protected endpoints: returns the signed-in user's session, or answers 401."""
    if not session_id:
        raise HTTPException(status_code=401, detail="Not signed in")
    session = await db.get(UserSession, session_id)
    if session is None or session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Not signed in")
    return session


@router.get("/auth/login")
async def login() -> RedirectResponse:
    """Step 1: send the browser to GitHub's 'Authorize' page."""
    # `state` is a random value we also keep in a cookie. When GitHub sends the user back, both must match.
    # This proves the login was started by *this* browser (protects against login CSRF).
    state = secrets.token_urlsafe(16)
    params = urlencode({"client_id": settings.github_client_id, "redirect_uri": _callback_url(), "state": state})
    response = RedirectResponse(f"{GITHUB_AUTHORIZE_URL}?{params}", status_code=302)
    _set_cookie(response, STATE_COOKIE, state, STATE_MAX_AGE_SECONDS)
    return response


@router.get("/auth/callback")
async def callback(
    code: str | None = None,
    state: str | None = None,
    oauth_state: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    """Step 3: GitHub sent the user back. Verify, create the session, set the cookie."""
    # No code (e.g. the user clicked Cancel on GitHub) or state mismatch: stop here.
    # compare_digest takes the same time whether the values match or not, so timing leaks nothing.
    if not code or not state or not oauth_state or not secrets.compare_digest(state.encode(), oauth_state.encode()):
        raise HTTPException(status_code=400, detail="Login failed: invalid or missing state/code. Please sign in again.")

    try:
        token_data = await exchange_code_for_token(code, _callback_url())
        github_user = await get_authenticated_user(token_data["access_token"])
    except (GitHubError, httpx.HTTPError) as exc:
        logger.warning("GitHub login failed: %s", exc)
        raise HTTPException(status_code=400, detail="Login failed while talking to GitHub. Please try again.")

    # "Upsert": insert the user, or update login/avatar if this GitHub account already exists.
    upsert = (
        insert(User)
        .values(github_user_id=github_user["id"], login=github_user["login"], avatar_url=github_user.get("avatar_url"))
        .on_conflict_do_update(
            index_elements=[User.github_user_id],
            set_={"login": github_user["login"], "avatar_url": github_user.get("avatar_url")},
        )
        .returning(User.id)
    )
    user_id = (await db.execute(upsert)).scalar_one()

    # The session lives as long as GitHub's token (8 hours); after that the user signs in again.
    lifetime = int(token_data.get("expires_in") or DEFAULT_SESSION_SECONDS)
    session_id = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            id=session_id,
            user_id=user_id,
            github_access_token=token_data["access_token"],
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=lifetime),
        )
    )
    await db.commit()

    response = RedirectResponse(settings.frontend_url, status_code=302)
    _set_cookie(response, SESSION_COOKIE, session_id, lifetime)
    response.delete_cookie(STATE_COOKIE)  # one-time use
    return response


@router.post("/auth/logout", status_code=204)
async def logout(
    session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete the session on the server and clear the cookie in the browser."""
    await db.delete(session)
    await db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.get("/me")
async def me(session: UserSession = Depends(get_current_session)) -> dict:
    """The signed-in user. The dashboard calls this to show 'Hi, <login>'."""
    user = session.user
    return {"id": user.id, "login": user.login, "avatar_url": user.avatar_url}
