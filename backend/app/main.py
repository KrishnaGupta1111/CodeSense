from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import router as auth_router
from app.config import settings
from app.db import check_database, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # close db connections on shutdown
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


@app.get("/health")
async def health():
    if await check_database():
        return {"status": "ok", "database": "ok"}
    return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
