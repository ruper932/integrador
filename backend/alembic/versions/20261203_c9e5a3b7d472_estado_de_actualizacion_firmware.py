"""estado de la actualización de firmware

- `devices.firmware_download_started_at`: cuándo la estación descargó la versión asignada.
- `devices.firmware_updated_at`: cuándo informó por primera vez la versión asignada.
Con ellas el sistema muestra si la actualización está en espera, en curso, por reintentarse o terminada.
Solo agrega columnas opcionales; no modifica datos.

Revision ID: c9e5a3b7d472
Revises: b8d4f2a6c361
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c9e5a3b7d472"
down_revision: str | Sequence[str] | None = "b8d4f2a6c361"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("firmware_download_started_at", "firmware_updated_at")


def upgrade() -> None:
    for column in COLUMNS:
        op.add_column("devices", sa.Column(column, sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for column in reversed(COLUMNS):
        op.drop_column("devices", column)
