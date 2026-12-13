"""Database connection.

The *engine* manages a pool of reusable connections to Postgres.
`asyncpg` is the async driver: while one request waits on the database,
FastAPI can serve other requests.
"""
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,             # test a pooled connection before using it
    connect_args={"timeout": 5},    # fail fast (seconds) if the database is down
)


async def check_database() -> bool:
    """Return True if Postgres answers a trivial query."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # any failure means "not healthy"
        logger.warning("Database health check failed: %s", exc)
        return False
