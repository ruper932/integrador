"""Rango de fechas con registros de cada fuente, para limitar los filtros de fecha de los listados y reportes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.business.services.context import RequestContext
from app.core.config import get_settings
from app.core.permissions import Permission
from app.data.models.incidents import IncidentReport
from app.data.models.inventory import InventoryMovement, MaintenanceRecord
from app.data.models.iot import SensorReading
from app.data.models.ml import Prediction
from app.data.models.security import AuditLog
from app.data.repositories.incidents import IncidentReportRepository
from app.data.repositories.inventory import InventoryMovementRepository, MaintenanceRecordRepository
from app.data.repositories.iot import SensorReadingRepository
from app.data.repositories.ml import PredictionRepository
from app.data.repositories.security import AuditLogRepository

DateSource = Literal["lecturas", "incidencias", "mantenimientos", "movimientos", "auditoria", "predicciones"]


@dataclass(frozen=True)
class DateBounds:
    first: datetime | None
    last: datetime | None


class DateBoundsService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.tz = ZoneInfo(get_settings().local_timezone)

    def bounds(self, ctx: RequestContext, sources: list[DateSource]) -> DateBounds:
        """Primer y último registro entre las fuentes pedidas que el usuario puede consultar.

        Una fuente sin permiso se omite (no se informa ni su existencia); sin fuentes visibles, el rango es vacío.
        """
        codes = ctx.user.permission_codes if ctx.user else set()
        firsts: list[datetime] = []
        lasts: list[datetime] = []
        for source in dict.fromkeys(sources):
            first, last = self._source(source, codes, ctx)
            if first is not None:
                firsts.append(self._aware(first, end=False))
            if last is not None:
                lasts.append(self._aware(last, end=True))
        return DateBounds(first=min(firsts) if firsts else None, last=max(lasts) if lasts else None)

    def _source(self, source: DateSource, codes: set[str], ctx: RequestContext) -> tuple[Any, Any]:
        s = self.session
        if source == "lecturas" and Permission.MEASUREMENTS_READ.value in codes:
            return SensorReadingRepository(s).bounds(SensorReading.measured_at)
        if source == "mantenimientos" and Permission.MAINTENANCE_READ.value in codes:
            return MaintenanceRecordRepository(s).bounds(MaintenanceRecord.performed_at)
        if source == "movimientos" and Permission.INVENTORY_READ.value in codes:
            return InventoryMovementRepository(s).bounds(InventoryMovement.occurred_at)
        if source == "auditoria" and Permission.AUDIT_READ.value in codes:
            return AuditLogRepository(s).bounds(AuditLog.created_at)
        if source == "predicciones" and Permission.PREDICTIONS_READ.value in codes:
            return PredictionRepository(s).bounds(Prediction.target_date)
        if source == "incidencias":
            repo = IncidentReportRepository(s)
            if {Permission.INCIDENTS_ATTEND.value, Permission.INCIDENTS_SUPERVISE.value} & codes:
                return repo.bounds(IncidentReport.created_at)
            if Permission.INCIDENTS_REPORT.value in codes and ctx.user:
                # Quien solo reporta ve sus propios reportes: el rango es el de ellos.
                return repo.bounds(IncidentReport.created_at, IncidentReport.reported_by_id == ctx.user.id)
        return None, None

    def _aware(self, value: datetime | date, *, end: bool) -> datetime:
        """Las predicciones guardan días: el rango cubre el día completo en hora de Bolivia."""
        if isinstance(value, datetime):
            return value
        start = datetime.combine(value, time(), self.tz)
        return start + timedelta(days=1) - timedelta(minutes=1) if end else start
