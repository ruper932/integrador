"""Repositorio de las políticas de respaldo y de sus ejecuciones."""

from collections.abc import Sequence

from sqlalchemy import func, select

from app.data.models.backups import BackupPolicy, BackupRun
from app.data.repositories.base import Repository


class BackupPolicyRepository(Repository[BackupPolicy]):
    model = BackupPolicy

    def get_by_code(self, code: str) -> BackupPolicy | None:
        return self.session.get(BackupPolicy, code)

    def all(self) -> Sequence[BackupPolicy]:
        return self.session.scalars(select(BackupPolicy).order_by(BackupPolicy.interval_hours)).all()


class BackupRunRepository(Repository[BackupRun]):
    model = BackupRun

    def recent(self, limit: int) -> Sequence[BackupRun]:
        return self.session.scalars(select(BackupRun).order_by(BackupRun.started_at.desc()).limit(limit)).all()

    def last_per_policy(self, status: str | None = None) -> dict[str, BackupRun]:
        """Última ejecución de cada política (opcionalmente, solo las de un estado)."""
        latest = select(BackupRun.policy_code, func.max(BackupRun.started_at).label("at")).group_by(
            BackupRun.policy_code
        )
        if status:
            latest = latest.where(BackupRun.status == status)
        sub = latest.subquery()
        stmt = select(BackupRun).join(
            sub, (BackupRun.policy_code == sub.c.policy_code) & (BackupRun.started_at == sub.c.at)
        )
        if status:
            stmt = stmt.where(BackupRun.status == status)
        return {r.policy_code: r for r in self.session.scalars(stmt)}

    def stored_per_policy(self) -> dict[str, tuple[int, int, int]]:
        """Archivos que siguen en el servidor por política: (cantidad, comprimidos, bytes)."""
        rows = self.session.execute(
            select(
                BackupRun.policy_code,
                func.count(),
                func.count().filter(BackupRun.compressed),
                func.coalesce(func.sum(BackupRun.size_bytes), 0),
            )
            .where(BackupRun.status == "ok", BackupRun.removed_at.is_(None))
            .group_by(BackupRun.policy_code)
        )
        return {code: (int(n), int(c), int(size)) for code, n, c, size in rows}
