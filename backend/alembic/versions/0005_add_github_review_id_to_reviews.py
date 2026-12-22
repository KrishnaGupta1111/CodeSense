"""add github_review_id to reviews

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("reviews", sa.Column("github_review_id", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("reviews", "github_review_id")
