"""szkice i dopasowanie

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-01 23:56:24.098967
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# etap 7b: szkic pustego quizu, pytanie z dopasowaniem (wiadra, zasady oceny, wiadro elementu)
def upgrade() -> None:
    op.add_column("answer_options", sa.Column("bucket", sa.SmallInteger(), nullable=True))
    op.add_column(
        "questions",
        sa.Column("match_buckets", sa.ARRAY(sa.String(length=100)), server_default="{}", nullable=False),
    )
    op.add_column("questions", sa.Column("match_scoring", sa.String(length=8), nullable=True))
    op.add_column("questions", sa.Column("match_max_errors", sa.SmallInteger(), nullable=True))
    op.add_column("questions", sa.Column("match_penalty", sa.SmallInteger(), nullable=True))
    op.add_column("quizzes", sa.Column("is_draft", sa.Boolean(), server_default="false", nullable=False))


def downgrade() -> None:
    op.drop_column("quizzes", "is_draft")
    op.drop_column("questions", "match_penalty")
    op.drop_column("questions", "match_max_errors")
    op.drop_column("questions", "match_scoring")
    op.drop_column("questions", "match_buckets")
    op.drop_column("answer_options", "bucket")
