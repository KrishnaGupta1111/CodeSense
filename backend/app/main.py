"""CodeSense API entry point.

Run from the backend/ folder:  uvicorn app.main:app --reload
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.auth import router as auth_router
from app.db import check_database, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Code before `yield` runs at startup; code after it runs at shutdown.
    yield
    await engine.dispose()  # close pooled database connections cleanly


app = FastAPI(title="CodeSense API", lifespan=lifespan)
app.include_router(auth_router)


@app.get("/health")
async def health():
    """Liveness check: is the API up, and can it reach the database? (docs/API.md §3)"""
    if await check_database():
        return {"status": "ok", "database": "ok"}
    return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
