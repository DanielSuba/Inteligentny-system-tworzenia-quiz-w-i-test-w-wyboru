"""model embeddingow

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-30 16:10:40.505742
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# model embeddingow przy fragmencie; stare wektory bez nazwy modelu nie sa uzywane (sciezka tekstowa)
def upgrade() -> None:
    op.add_column("source_chunks", sa.Column("embed_model", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("source_chunks", "embed_model")
