"""respaldos automáticos por política

- `backup_policies`: tres respaldos en archivos distintos (usuarios y administración, lecturas, sistema),
  con frecuencia, compresión de los antiguos y retención configurables desde el panel.
- `backup_runs`: cada ejecución del servicio de respaldo.
Reemplaza el respaldo único de toda la base (BACKUP_INTERVAL_SECONDS / BACKUP_RETENTION_DAYS).

Revision ID: 7c2d4e8f1a93
Revises: 5b1e9c3d2a47
Create Date: 2026-11-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7c2d4e8f1a93"
down_revision: str | Sequence[str] | None = "5b1e9c3d2a47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

USERS_TABLES = (
    "users,user_profiles,user_degrees,user_roles,user_sessions,roles,role_permissions,permissions,"
    "account_recovery_requests,audit_logs,notifications,positions,institutions,academic_levels"
)
POLICIES = [
    {
        "code": "lecturas",
        "name": "Lecturas de las estaciones",
        "description": "Mediciones recibidas de los ESP32 y sus lotes de envío.",
        "tables": "sensor_readings,measurement_batches",
        "interval_hours": 6,
        "compress_after_days": 7,
        "retention_days": 90,
    },
    {
        "code": "sistema",
        "name": "Datos del sistema",
        "description": "Atrapanieblas, estaciones y sensores, inventario, mantenimientos, incidencias, "
        "reubicaciones, firmware y configuración.",
        "tables": "*",
        "interval_hours": 12,
        "compress_after_days": 7,
        "retention_days": 180,
    },
    {
        "code": "usuarios",
        "name": "Usuarios y administración",
        "description": "Usuarios, perfiles, roles y permisos, sesiones, recuperaciones de cuenta, auditoría "
        "y notificaciones.",
        "tables": USERS_TABLES,
        "interval_hours": 24,
        "compress_after_days": 7,
        "retention_days": 180,
    },
]


def upgrade() -> None:
    policies = op.create_table(
        "backup_policies",
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tables", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("interval_hours", sa.Integer(), nullable=False),
        sa.Column("compress_after_days", sa.Integer(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", name=op.f("fk_backup_policies_updated_by_id_users")),
        ),
        sa.CheckConstraint("code IN ('usuarios', 'lecturas', 'sistema')", name=op.f("ck_backup_policies_code")),
        sa.CheckConstraint("interval_hours BETWEEN 1 AND 720", name=op.f("ck_backup_policies_interval_hours")),
        sa.CheckConstraint(
            "compress_after_days BETWEEN 1 AND 365", name=op.f("ck_backup_policies_compress_after_days")
        ),
        sa.CheckConstraint(
            "retention_days IS NULL OR (retention_days > compress_after_days AND retention_days <= 3650)",
            name=op.f("ck_backup_policies_retention_days"),
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_backup_policies")),
    )
    op.create_table(
        "backup_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "policy_code",
            sa.String(20),
            sa.ForeignKey("backup_policies.code", name=op.f("fk_backup_runs_policy_code_backup_policies")),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("compressed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('ok', 'error')", name=op.f("ck_backup_runs_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backup_runs")),
    )
    op.create_index("ix_backup_runs_policy_started", "backup_runs", ["policy_code", "started_at"])
    op.bulk_insert(policies, POLICIES)


def downgrade() -> None:
    op.drop_index("ix_backup_runs_policy_started", table_name="backup_runs")
    op.drop_table("backup_runs")
    op.drop_table("backup_policies")
