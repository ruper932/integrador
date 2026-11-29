"""Configuración y estado de los respaldos automáticos.

Los archivos los genera el servicio `backup` (deployment/scripts/backup-loop.sh), que lee estas
políticas cada minuto; aquí solo se ajustan y se consulta lo que registró.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.business.services.audit_service import AuditService
from app.business.services.context import RequestContext
from app.core.clock import utcnow
from app.core.errors import BusinessRuleError, NotFoundError
from app.data.models.backups import BackupPolicy, BackupRun
from app.data.repositories.backups import BackupPolicyRepository, BackupRunRepository

RECENT_RUNS = 30
EDITABLE = ("enabled", "interval_hours", "compress_after_days", "retention_days")


@dataclass(frozen=True)
class PolicyStatus:
    policy: BackupPolicy
    last_ok: BackupRun | None
    last_error: BackupRun | None
    next_due: datetime | None  # None: desactivada
    files: int
    compressed_files: int
    stored_bytes: int


class BackupService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.policies = BackupPolicyRepository(session)
        self.runs = BackupRunRepository(session)
        self.audit = AuditService(session)

    def overview(self) -> tuple[list[PolicyStatus], Sequence[BackupRun]]:
        now = utcnow()
        last_ok = self.runs.last_per_policy(status="ok")
        last_any = self.runs.last_per_policy()
        stored = self.runs.stored_per_policy()
        statuses = []
        for p in self.policies.all():
            ok = last_ok.get(p.code)
            latest = last_any.get(p.code)
            error = latest if latest and latest.status == "error" else None
            if not p.enabled:
                due = None
            elif p.requested_at and (ok is None or p.requested_at > ok.started_at):
                due = now
            else:
                due = max(now, ok.started_at + timedelta(hours=p.interval_hours)) if ok else now
            files, compressed, size = stored.get(p.code, (0, 0, 0))
            statuses.append(PolicyStatus(p, ok, error, due, files, compressed, size))
        return statuses, self.runs.recent(RECENT_RUNS)

    def _get(self, code: str) -> BackupPolicy:
        policy = self.policies.get_by_code(code)
        if policy is None:
            raise NotFoundError("Política de respaldo no encontrada.")
        return policy

    def update(self, ctx: RequestContext, code: str, changes: dict[str, object]) -> BackupPolicy:
        policy = self._get(code)
        before = {k: getattr(policy, k) for k in EDITABLE}
        after = {**before, **{k: v for k, v in changes.items() if k in EDITABLE}}
        retention, compress = after["retention_days"], after["compress_after_days"]
        if retention is not None and retention <= compress:  # type: ignore[operator]
            raise BusinessRuleError(
                "La eliminación debe ser posterior a la compresión: los respaldos se comprimen antes de borrarse.",
                code="retencion_invalida",
            )
        for key, value in after.items():
            setattr(policy, key, value)
        policy.updated_at = utcnow()
        policy.updated_by_id = ctx.user_id
        diff = {k: {"antes": before[k], "despues": after[k]} for k in EDITABLE if before[k] != after[k]}
        self.audit.record(ctx, "respaldo.configurar", entity_type="backup_policy", entity_id=code, details=diff)
        self.session.commit()
        return policy

    def request_now(self, ctx: RequestContext, code: str) -> BackupPolicy:
        """«Respaldar ahora»: el servicio de respaldo lo atiende en su próxima revisión (≤ 1 min)."""
        policy = self._get(code)
        if not policy.enabled:
            raise BusinessRuleError("Active el respaldo antes de solicitarlo.", code="respaldo_desactivado")
        policy.requested_at = utcnow()
        self.audit.record(ctx, "respaldo.solicitar", entity_type="backup_policy", entity_id=code)
        self.session.commit()
        return policy
