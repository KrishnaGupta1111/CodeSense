import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import router as auth_router
from app.config import settings
from app.db import check_database, engine
from app.github import client as github_client
from app.repos import router as repos_router
from app.reviews import fail_unfinished_reviews
from app.reviews import router as reviews_router
from app.webhooks import router as webhooks_router

# show our own info logs (indexing, related code) in the terminal, but not every http call the libraries make
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
logging.getLogger("google_genai").setLevel(logging.WARNING)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await fail_unfinished_reviews()
    yield
    # close open connections on shutdown
    await github_client.aclose()
    await engine.dispose()


app = FastAPI(title="CodeSense API", lifespan=lifespan)

# the dashboard runs on a different port, so the browser needs CORS to call us.
# allow_credentials lets it send the session cookie
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(repos_router)
app.include_router(reviews_router)
app.include_router(webhooks_router)


@app.get("/health")
async def health():
    if await check_database():
        return {"status": "ok", "database": "ok"}
    return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
