"""tryby i ustawienia nauki

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-12 20:18:27.743349
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# tryby gry wylaczone przez autora, ustawienia nauki (pudelka, szansa), tokeny szacunkowe
def upgrade() -> None:
    op.create_table(
        "learn_settings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("quiz_id", sa.Uuid(), nullable=False),
        sa.Column("boxes", sa.SmallInteger(), nullable=False),
        sa.Column("chance", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["quiz_id"], ["quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "quiz_id"),
    )
    op.add_column(
        "generation_jobs", sa.Column("tokens_estimated", sa.Boolean(), server_default="false", nullable=False)
    )
    op.add_column(
        "learning_sessions", sa.Column("boxes", sa.SmallInteger(), server_default="5", nullable=False)
    )
    op.add_column("learning_sessions", sa.Column("chance", sa.Float(), server_default="0.5", nullable=False))
    op.add_column(
        "quizzes",
        sa.Column("disabled_modes", sa.ARRAY(sa.String(length=20)), server_default="{}", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("quizzes", "disabled_modes")
    op.drop_column("learning_sessions", "chance")
    op.drop_column("learning_sessions", "boxes")
    op.drop_column("generation_jobs", "tokens_estimated")
    op.drop_table("learn_settings")
