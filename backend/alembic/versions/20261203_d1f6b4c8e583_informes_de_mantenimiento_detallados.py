"""informes de mantenimiento más descriptivos

`maintenance_reports` gana un asunto, secciones opcionales (problemas encontrados, recomendaciones y
pendientes) y los filtros con que se eligieron los mantenimientos. Los informes ya enviados conservan su
contenido: reciben el asunto «Informe de mantenimiento» y filtros vacíos.

Revision ID: d1f6b4c8e583
Revises: c9e5a3b7d472
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d1f6b4c8e583"
down_revision: str | Sequence[str] | None = "c9e5a3b7d472"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TEXT_COLUMNS = ("findings", "recommendations", "pending_work")


def upgrade() -> None:
    op.add_column(
        "maintenance_reports",
        sa.Column("title", sa.String(length=150), server_default="Informe de mantenimiento", nullable=False),
    )
    for column in TEXT_COLUMNS:
        op.add_column("maintenance_reports", sa.Column(column, sa.Text(), nullable=True))
    op.add_column("maintenance_reports", sa.Column("filters", sa.JSON(), server_default="{}", nullable=False))


def downgrade() -> None:
    conn = op.get_bind()
    detailed = conn.scalar(
        sa.text(
            "SELECT count(*) FROM maintenance_reports WHERE findings IS NOT NULL OR recommendations IS NOT NULL"
            " OR pending_work IS NOT NULL OR title <> 'Informe de mantenimiento'"
        )
    )
    if detailed:
        raise RuntimeError("Hay informes con asunto o secciones propias; revertir esta migración los perdería.")
    op.drop_column("maintenance_reports", "filters")
    for column in reversed(TEXT_COLUMNS):
        op.drop_column("maintenance_reports", column)
    op.drop_column("maintenance_reports", "title")
