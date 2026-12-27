from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, Computed, DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# gemini embeddings can be 3072 long, but pgvector's hnsw index allows max 2000. 768 is 4x smaller and nearly as good
EMBEDDING_DIMENSIONS = 768


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    github_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    login: Mapped[str] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserSession(Base):
    # the browser only gets the session id, the github token stays in the db
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    github_access_token: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Repository(Base):
    # saved the first time one of its PRs is reviewed
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    github_repo_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    full_name: Mapped[str] = mapped_column(Text)
    default_branch: Mapped[str] = mapped_column(Text)
    installation_id: Mapped[int] = mapped_column(BigInteger)
    # we only re-index when the default branch has moved past this commit
    indexed_commit_sha: Mapped[str | None] = mapped_column(Text)
    index_status: Mapped[str] = mapped_column(Text, default="none", server_default="none")  # none | indexing | ready | failed
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Review(Base):
    __tablename__ = "reviews"
    # one review per commit, a double click or a repeated webhook can't start a second one
    __table_args__ = (UniqueConstraint("repository_id", "pr_number", "head_sha", name="uq_reviews_pr_commit"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"))
    pr_number: Mapped[int] = mapped_column(Integer)
    pr_title: Mapped[str] = mapped_column(Text)
    head_sha: Mapped[str] = mapped_column(Text)
    trigger: Mapped[str] = mapped_column(Text, default="manual")  # manual | webhook
    triggered_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(Text, default="pending")  # pending | running | completed | failed
    error: Mapped[str | None] = mapped_column(Text)
    tokens_used: Mapped[int | None] = mapped_column(Integer)
    github_review_id: Mapped[int | None] = mapped_column(BigInteger)  # set once it's posted on the pr
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    agent: Mapped[str] = mapped_column(Text)  # security | correctness | testing
    file_path: Mapped[str] = mapped_column(Text)
    line: Mapped[int] = mapped_column(Integer)
    severity: Mapped[str] = mapped_column(Text)  # high | medium | low
    title: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    suggested_fix: Mapped[str] = mapped_column(Text)


class AgentRun(Base):
    # what one agent did during a review. the dashboard shows the searches, tokens and times are for our own evals
    __tablename__ = "agent_runs"
    __table_args__ = (UniqueConstraint("review_id", "agent", name="uq_agent_runs_review_agent"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"))
    agent: Mapped[str] = mapped_column(Text)  # security | correctness | testing
    # pending | running | completed | failed | skipped | stopped (the review ended before this agent was done)
    status: Mapped[str] = mapped_column(Text, default="pending")
    searches: Mapped[list[dict]] = mapped_column(JSONB, default=list)  # [{"query": "...", "found": ["delete_user"]}]
    findings_count: Mapped[int | None] = mapped_column(Integer)  # before duplicates of other agents are removed
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CodeChunk(Base):
    # one function, class or method of a repo, with its embedding
    __tablename__ = "code_chunks"
    __table_args__ = (
        # hnsw makes "find the closest vectors" fast without comparing against every row
        Index(
            "ix_code_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_code_chunks_repo_symbol", "repository_id", "symbol_name"),
        # gin is like the index at the back of a book: word -> rows that contain it
        Index("ix_code_chunks_content_tsv", "content_tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"))
    file_path: Mapped[str] = mapped_column(Text)
    symbol_name: Mapped[str] = mapped_column(Text)
    symbol_type: Mapped[str] = mapped_column(Text)  # function | class | method | module
    language: Mapped[str] = mapped_column(Text)  # python | javascript | typescript
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    # the words of the code, filled in by postgres itself. 'simple' keeps words as they are (no english stemming),
    # which is what we want for code names. only used inside sql, so it's never loaded
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('simple', content)", persisted=True), deferred=True
    )
