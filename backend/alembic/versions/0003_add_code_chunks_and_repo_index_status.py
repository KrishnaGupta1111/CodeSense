"""add code_chunks table and repository index status

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("repositories", sa.Column("indexed_commit_sha", sa.Text(), nullable=True))
    op.add_column("repositories", sa.Column("index_status", sa.Text(), server_default="none", nullable=False))
    op.add_column("repositories", sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "code_chunks",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "repository_id", sa.BigInteger(), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("symbol_name", sa.Text(), nullable=False),
        sa.Column("symbol_type", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768), nullable=False),
    )
    op.create_index(
        "ix_code_chunks_embedding",
        "code_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("ix_code_chunks_repo_symbol", "code_chunks", ["repository_id", "symbol_name"])


def downgrade() -> None:
    op.drop_index("ix_code_chunks_repo_symbol", table_name="code_chunks")
    op.drop_index("ix_code_chunks_embedding", table_name="code_chunks")
    op.drop_table("code_chunks")
    op.drop_column("repositories", "indexed_at")
    op.drop_column("repositories", "index_status")
    op.drop_column("repositories", "indexed_commit_sha")
