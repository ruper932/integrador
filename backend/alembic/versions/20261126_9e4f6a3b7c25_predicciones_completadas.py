"""predicciones completadas con la climatología

- `predictions.filled`: variables que la estación no midió y se completaron con la climatología de
  Titicachi (NASA POWER 2015–2025) guardada en el artefacto del modelo.

Revision ID: 9e4f6a3b7c25
Revises: 8d3e5f2a6b14
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9e4f6a3b7c25"
down_revision: str | Sequence[str] | None = "8d3e5f2a6b14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("predictions", sa.Column("filled", sa.JSON(), server_default="[]", nullable=False))


def downgrade() -> None:
    op.drop_column("predictions", "filled")
