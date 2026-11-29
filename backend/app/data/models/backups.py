"""Respaldos automáticos de la base de datos.

Tres políticas, cada una en su propio archivo y con su propia frecuencia: datos de usuarios y
administración, lecturas de las estaciones y datos del sistema. El administrador las ajusta desde el
panel; el servicio `backup` (deployment/scripts/backup-loop.sh) las lee, genera los archivos, comprime
los antiguos, elimina los vencidos y registra cada ejecución en `backup_runs`.
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.data.database import Base

BACKUP_CODES = ("usuarios", "lecturas", "sistema")
BACKUP_RUN_STATUSES = ("ok", "error")
MAX_INTERVAL_HOURS = 720  # 30 días
MAX_COMPRESS_AFTER_DAYS = 365
MAX_RETENTION_DAYS = 3650


class BackupPolicy(Base):
    __tablename__ = "backup_policies"
    __table_args__ = (
        CheckConstraint(f"code IN {BACKUP_CODES}", name="code"),
        CheckConstraint(f"interval_hours BETWEEN 1 AND {MAX_INTERVAL_HOURS}", name="interval_hours"),
        CheckConstraint(f"compress_after_days BETWEEN 1 AND {MAX_COMPRESS_AFTER_DAYS}", name="compress_after_days"),
        CheckConstraint(
            "retention_days IS NULL OR "
            f"(retention_days > compress_after_days AND retention_days <= {MAX_RETENTION_DAYS})",
            name="retention_days",
        ),
    )

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    # Tablas del respaldo separadas por comas; «*» = todas las que no pertenecen a otra política.
    tables: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    interval_hours: Mapped[int] = mapped_column(Integer)
    compress_after_days: Mapped[int] = mapped_column(Integer)
    retention_days: Mapped[int | None] = mapped_column(Integer)  # vacío: se conservan siempre
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # «Respaldar ahora»
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class BackupRun(Base):
    """Cada ejecución del servicio de respaldo (la registra el propio servicio)."""

    __tablename__ = "backup_runs"
    __table_args__ = (
        CheckConstraint(f"status IN {BACKUP_RUN_STATUSES}", name="status"),
        Index("ix_backup_runs_policy_started", "policy_code", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    policy_code: Mapped[str] = mapped_column(ForeignKey("backup_policies.code"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10))
    file_name: Mapped[str | None] = mapped_column(String(255))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    compressed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # archivo eliminado por retención
    detail: Mapped[str | None] = mapped_column(Text)
