"""jeopardy

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-30 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# etap 8: uklad planszy Jeopardy w quizie (kategorie i wartosci pol, osobno od punktow pytan)
def upgrade() -> None:
    op.add_column("quizzes", sa.Column("jeopardy_board", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("quizzes", "jeopardy_board")
