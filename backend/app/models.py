"""Database tables, written as Python classes (SQLAlchemy "ORM models").

Each class = one table; each attribute = one column. Alembic migrations create the real tables
(see backend/alembic/versions/); these classes are how our code reads and writes rows.
See docs/DATABASE.md for the full design.
"""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Parent of all models. Alembic reads Base.metadata to know every table."""


class User(Base):
    """A person who signed in with GitHub."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    github_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)  # GitHub's id never changes; login names can
    login: Mapped[str] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserSession(Base):
    """A login session. The browser cookie holds only `id`; the GitHub token stays here, on the server.

    Named UserSession (not Session) so it isn't confused with a *database* session.
    """

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # long random string, sent as the cookie value
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    github_access_token: Mapped[str] = mapped_column(Text)  # prototype: plain text; encrypting it is a later hardening
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(lazy="joined")  # load the user together with the session (one query)
