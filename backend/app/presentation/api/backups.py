"""Respaldos automáticos: configuración por política y estado de las ejecuciones."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status

from app.business.services.backup_service import BackupService, PolicyStatus
from app.core.permissions import Permission
from app.presentation.api.deps import AuthContext, DbSession, require
from app.presentation.schemas.backups import BackupPolicyOut, BackupPolicyUpdate, BackupRunOut, BackupsOverviewOut

router = APIRouter(prefix="/admin/backups", tags=["Respaldos"])

BackupAdmin = Annotated[AuthContext, Depends(require(Permission.BACKUPS_MANAGE))]
PolicyCode = Literal["usuarios", "lecturas", "sistema"]


def to_policy_out(s: PolicyStatus) -> BackupPolicyOut:
    p = s.policy
    return BackupPolicyOut(
        code=p.code,
        name=p.name,
        description=p.description,
        enabled=p.enabled,
        interval_hours=p.interval_hours,
        compress_after_days=p.compress_after_days,
        retention_days=p.retention_days,
        requested_at=p.requested_at,
        updated_at=p.updated_at,
        last_ok=BackupRunOut.model_validate(s.last_ok) if s.last_ok else None,
        last_error=BackupRunOut.model_validate(s.last_error) if s.last_error else None,
        next_due=s.next_due,
        files=s.files,
        compressed_files=s.compressed_files,
        stored_bytes=s.stored_bytes,
    )


def _overview(db: DbSession) -> BackupsOverviewOut:
    statuses, runs = BackupService(db).overview()
    return BackupsOverviewOut(
        policies=[to_policy_out(s) for s in statuses], recent_runs=[BackupRunOut.model_validate(r) for r in runs]
    )


@router.get("", response_model=BackupsOverviewOut, summary="Políticas de respaldo y últimas ejecuciones")
def backups_overview(db: DbSession, _: BackupAdmin) -> BackupsOverviewOut:
    return _overview(db)


@router.put("/{code}", response_model=BackupsOverviewOut, summary="Cambiar la frecuencia, compresión o retención")
def update_policy(
    code: PolicyCode, payload: BackupPolicyUpdate, db: DbSession, auth: BackupAdmin
) -> BackupsOverviewOut:
    BackupService(db).update(auth.ctx, code, payload.model_dump())
    return _overview(db)


@router.post(
    "/{code}/run",
    response_model=BackupsOverviewOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Solicitar un respaldo inmediato (lo ejecuta el servicio de respaldo en menos de un minuto)",
)
def request_backup(code: PolicyCode, db: DbSession, auth: BackupAdmin) -> BackupsOverviewOut:
    BackupService(db).request_now(auth.ctx, code)
    return _overview(db)
