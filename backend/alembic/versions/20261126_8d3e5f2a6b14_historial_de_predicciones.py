"""historial de predicciones

- `ml_models`: versiones del único modelo de ML que generaron predicciones (con sus metadatos).
- `predictions`: cada predicción con fecha base y predicha, variables usadas, resultado, versión del modelo,
  estado y origen (automática, solicitada o retrospectiva). Una por estación, día y versión.
- El rol docente recibe `predicciones.consultar` (AGENTS.md: director o docente consultan predicciones).

Revision ID: 8d3e5f2a6b14
Revises: 7c2d4e8f1a93
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8d3e5f2a6b14"
down_revision: str | Sequence[str] | None = "7c2d4e8f1a93"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ml_models",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("horizon", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ml_models")),
        sa.UniqueConstraint("version", name=op.f("uq_ml_models_version")),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("model_id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("base_date", sa.Date(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("origin", sa.String(15), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("result_liters", sa.Float(), nullable=True),
        sa.Column("mesh_area_m2", sa.Float(), nullable=True),
        sa.Column("variables", sa.JSON(), nullable=False),
        sa.Column("missing", sa.JSON(), nullable=False),
        sa.Column("requested_by_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("status IN ('generada', 'datos_insuficientes')", name=op.f("ck_predictions_status")),
        sa.CheckConstraint(
            "origin IN ('automatica', 'solicitada', 'retrospectiva')", name=op.f("ck_predictions_origin")
        ),
        sa.CheckConstraint("result_liters IS NULL OR result_liters >= 0", name=op.f("ck_predictions_result_liters")),
        sa.CheckConstraint(
            "status <> 'generada' OR result_liters IS NOT NULL", name=op.f("ck_predictions_generada_con_resultado")
        ),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], name=op.f("fk_predictions_model_id_ml_models")),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], name=op.f("fk_predictions_device_id_devices")),
        sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], name=op.f("fk_predictions_requested_by_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_predictions")),
        sa.UniqueConstraint("model_id", "device_id", "target_date", name="uq_predictions_model_device_target"),
    )
    op.create_index("ix_predictions_device_id", "predictions", ["device_id"])
    op.create_index("ix_predictions_target_date", "predictions", ["target_date"])
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.name = 'docente' AND p.code = 'predicciones.consultar'
          AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permissions WHERE role_id = (SELECT id FROM roles WHERE name = 'docente')
          AND permission_id = (SELECT id FROM permissions WHERE code = 'predicciones.consultar')
        """
    )
    op.drop_index("ix_predictions_target_date", table_name="predictions")
    op.drop_index("ix_predictions_device_id", table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("ml_models")
