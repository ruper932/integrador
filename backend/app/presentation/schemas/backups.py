"""Esquemas del módulo de respaldos automáticos."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.data.models.backups import MAX_COMPRESS_AFTER_DAYS, MAX_INTERVAL_HOURS, MAX_RETENTION_DAYS
from app.presentation.schemas.common import ORMModel


class BackupRunOut(ORMModel):
    id: int
    policy_code: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    file_name: str | None
    size_bytes: int | None
    compressed: bool
    removed_at: datetime | None
    detail: str | None


class BackupPolicyOut(BaseModel):
    code: str
    name: str
    description: str
    enabled: bool
    interval_hours: int
    compress_after_days: int
    retention_days: int | None = Field(description="Vacío: los respaldos se conservan siempre")
    requested_at: datetime | None
    updated_at: datetime
    last_ok: BackupRunOut | None
    last_error: BackupRunOut | None = Field(description="Solo si la última ejecución falló")
    next_due: datetime | None = Field(description="Próximo respaldo estimado; vacío si está desactivado")
    files: int = Field(description="Archivos que siguen en el servidor")
    compressed_files: int
    stored_bytes: int


class BackupsOverviewOut(BaseModel):
    policies: list[BackupPolicyOut]
    recent_runs: list[BackupRunOut]


class BackupPolicyUpdate(BaseModel):
    enabled: bool
    interval_hours: int = Field(ge=1, le=MAX_INTERVAL_HOURS, description="Cada cuántas horas se respalda")
    compress_after_days: int = Field(ge=1, le=MAX_COMPRESS_AFTER_DAYS, description="Comprimir los de más de N días")
    retention_days: int | None = Field(
        default=None, ge=2, le=MAX_RETENTION_DAYS, description="Eliminar los de más de N días; vacío = nunca"
    )
