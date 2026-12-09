"""actualización de firmware programada

- `devices.firmware_scheduled_at`: desde cuándo la estación puede instalar la versión asignada por OTA
  (vacío: en la próxima consulta). Solo agrega una columna opcional; no modifica datos.

Revision ID: b8d4f2a6c361
Revises: a7c3e1f9b250
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b8d4f2a6c361"
down_revision: str | Sequence[str] | None = "a7c3e1f9b250"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("firmware_scheduled_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    # Al revertir, una actualización programada pasa a instalarse en la próxima consulta.
    op.drop_column("devices", "firmware_scheduled_at")
