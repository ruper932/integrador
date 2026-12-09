"""informes de mantenimiento

- `maintenance_reports`: el personal de mantenimiento envía al director un informe de los
  mantenimientos que finalizó en un periodo, con sus observaciones. Guarda los mantenimientos
  incluidos para que el informe no cambie después de enviado.
- `notifications.maintenance_report_id`: el aviso al director y al administrador enlaza con el informe.
- Permiso `mantenimiento.supervisar` (director y administrador): recibir y consultar los informes.

El downgrade no elimina información: se niega a continuar si ya existen informes.

Revision ID: a7c3e1f9b250
Revises: 9e4f6a3b7c25
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a7c3e1f9b250"
down_revision: str | Sequence[str] | None = "9e4f6a3b7c25"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISSION = "mantenimiento.supervisar"
DESCRIPTION = "Recibir y consultar los informes de mantenimiento del personal"
ROLES = ["administrador", "director"]


def upgrade() -> None:
    op.create_table(
        "maintenance_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("period_from", sa.Date(), nullable=False),
        sa.Column("period_to", sa.Date(), nullable=False),
        sa.Column("observations", sa.Text(), nullable=False),
        sa.Column("record_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("period_from <= period_to", name=op.f("ck_maintenance_reports_periodo_valido")),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name=op.f("fk_maintenance_reports_author_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_reports")),
    )
    op.create_index(op.f("ix_maintenance_reports_author_id"), "maintenance_reports", ["author_id"])
    op.create_index(op.f("ix_maintenance_reports_created_at"), "maintenance_reports", ["created_at"])

    op.add_column("notifications", sa.Column("maintenance_report_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_notifications_maintenance_report_id_maintenance_reports"),
        "notifications",
        "maintenance_reports",
        ["maintenance_report_id"],
        ["id"],
    )

    conn = op.get_bind()
    permissions = sa.table("permissions", sa.column("code"), sa.column("description"))
    op.bulk_insert(permissions, [{"code": PERMISSION, "description": DESCRIPTION}])
    conn.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r, permissions p "
            "WHERE r.name = ANY(:roles) AND p.code = :code "
            "AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"
        ),
        {"roles": ROLES, "code": PERMISSION},
    )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.scalar(sa.text("SELECT count(*) FROM maintenance_reports")):
        raise RuntimeError("Existen informes de mantenimiento; revertir esta migración los eliminaría.")

    conn.execute(
        sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code = :code)"),
        {"code": PERMISSION},
    )
    conn.execute(sa.text("DELETE FROM permissions WHERE code = :code"), {"code": PERMISSION})
    op.drop_constraint(
        op.f("fk_notifications_maintenance_report_id_maintenance_reports"), "notifications", type_="foreignkey"
    )
    op.drop_column("notifications", "maintenance_report_id")
    op.drop_index(op.f("ix_maintenance_reports_created_at"), table_name="maintenance_reports")
    op.drop_index(op.f("ix_maintenance_reports_author_id"), table_name="maintenance_reports")
    op.drop_table("maintenance_reports")
