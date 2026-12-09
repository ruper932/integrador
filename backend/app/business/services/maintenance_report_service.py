"""Informes de mantenimiento: el personal los envía al director; el administrador también los consulta.

El técnico elige el periodo y los filtros (dispositivo, tipo, estado final, origen), revisa los
mantenimientos que finalizó con esos filtros, marca los que incluye y describe el trabajo: resumen,
problemas encontrados, recomendaciones y pendientes.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.business.rules.dates import ensure_date_range
from app.business.services.audit_service import AuditService
from app.business.services.context import RequestContext
from app.business.services.notification_service import NotificationService
from app.business.services.report_charts import readable
from app.business.services.report_renderers import RenderedFile, render_pdf
from app.business.services.report_service import ORIGIN_LABELS, ReportService
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import BusinessRuleError, ForbiddenError, NotFoundError
from app.core.permissions import Permission
from app.data.models.inventory import MAINTENANCE_FINISHED, MaintenanceRecord, MaintenanceReport
from app.data.models.security import User
from app.data.repositories.inventory import MaintenanceRecordRepository, MaintenanceReportRepository
from app.data.repositories.iot import DeviceRepository
from app.data.repositories.security import UserRepository

# Igual que el registro directo de mantenimientos: un periodo de hace más de un año suele ser un error de año.
MAX_PAST_DAYS = 365
MAX_RECORDS = 2000


@dataclass(frozen=True)
class ReportScope:
    """Periodo y filtros con que se eligen los mantenimientos del informe."""

    date_from: date
    date_to: date
    device_id: int | None = None
    maintenance_type: str | None = None
    final_status: str | None = None
    origin: str | None = None  # incidencia o directo


@dataclass(frozen=True)
class ReportContent:
    title: str
    observations: str  # resumen del trabajo realizado
    findings: str | None = None
    recommendations: str | None = None
    pending_work: str | None = None


@dataclass(frozen=True)
class Candidate:
    record: MaintenanceRecord
    reported_in: list[int] = field(default_factory=list)  # informes anteriores que ya lo incluyeron


@dataclass(frozen=True)
class Preview:
    candidates: list[Candidate]
    first_date: date | None  # primer y último mantenimiento finalizado del técnico (para el selector de fechas)
    last_date: date | None
    min_date: date  # límites que acepta el periodo
    max_date: date


def _require_user(ctx: RequestContext) -> User:
    if ctx.user is None:
        raise ForbiddenError("Operación no permitida.")
    return ctx.user


def _supervises(user: User) -> bool:
    return Permission.MAINTENANCE_SUPERVISE.value in user.permission_codes


class MaintenanceReportService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.reports = MaintenanceReportRepository(session)
        self.records = MaintenanceRecordRepository(session)
        self.devices = DeviceRepository(session)
        self.users = UserRepository(session)
        self.notifications = NotificationService(session)
        self.audit = AuditService(session)
        self.tz = ZoneInfo(get_settings().local_timezone)

    # --- Periodo y mantenimientos que se pueden incluir ------------------------------------------

    def _today(self) -> date:
        return utcnow().astimezone(self.tz).date()

    def _validate_period(self, date_from: date, date_to: date) -> None:
        ensure_date_range(date_from, date_to, allow_equal=True)
        today = self._today()
        if date_to > today:
            raise BusinessRuleError("El periodo del informe no puede terminar en el futuro.", code="fecha_futura")
        if date_from < today - timedelta(days=MAX_PAST_DAYS):
            raise BusinessRuleError(
                f"El periodo puede empezar como máximo {MAX_PAST_DAYS} días atrás: revise el año ingresado.",
                code="periodo_muy_antiguo",
            )

    def _local_date(self, value: datetime | None) -> date | None:
        return value.astimezone(self.tz).date() if value else None

    def preview(self, ctx: RequestContext, scope: ReportScope) -> Preview:
        """Mantenimientos que el técnico finalizó con ese periodo y filtros, del más antiguo al último."""
        user = _require_user(ctx)
        self._validate_period(scope.date_from, scope.date_to)
        start = datetime.combine(scope.date_from, time(), self.tz)
        end = datetime.combine(scope.date_to + timedelta(days=1), time(), self.tz) - timedelta(microseconds=1)
        records, _ = self.records.search(
            offset=0,
            limit=MAX_RECORDS,
            user_id=user.id,
            status=MAINTENANCE_FINISHED,
            date_from=start,
            date_to=end,
            device_id=scope.device_id,
            maintenance_type=scope.maintenance_type,
            final_status=scope.final_status,
            from_incident=None if scope.origin is None else scope.origin == "incidencia",
        )
        reported: dict[int, list[int]] = {}
        for report_id, ids in self.reports.record_ids_by_author(user.id):
            for record_id in ids:
                reported.setdefault(record_id, []).append(report_id)
        first, last = self.records.finished_bounds(user.id)
        today = self._today()
        return Preview(
            candidates=[Candidate(r, sorted(reported.get(r.id, []))) for r in reversed(records)],
            first_date=self._local_date(first),
            last_date=self._local_date(last),
            min_date=today - timedelta(days=MAX_PAST_DAYS),
            max_date=today,
        )

    def _filter_labels(self, scope: ReportScope) -> dict[str, str]:
        labels: dict[str, str] = {}
        if scope.device_id is not None:
            device = self.devices.get(scope.device_id)
            labels["Dispositivo"] = f"{device.code} — {device.name}" if device else f"#{scope.device_id}"
        if scope.maintenance_type:
            labels["Tipo de mantenimiento"] = readable(scope.maintenance_type)
        if scope.final_status:
            labels["Estado final del componente"] = readable(scope.final_status)
        if scope.origin:
            labels["Origen"] = ORIGIN_LABELS.get(scope.origin, scope.origin)
        return labels

    # --- Envío -------------------------------------------------------------------------------------

    def send(
        self,
        ctx: RequestContext,
        *,
        scope: ReportScope,
        content: ReportContent,
        record_ids: Sequence[int] | None = None,
    ) -> MaintenanceReport:
        """Envía el informe con los mantenimientos elegidos (todos los del periodo y filtros si no se indican)."""
        user = _require_user(ctx)
        candidates = [c.record for c in self.preview(ctx, scope).candidates]
        if record_ids is not None:
            chosen = set(record_ids)
            if chosen - {r.id for r in candidates}:
                raise BusinessRuleError(
                    "Algunos mantenimientos elegidos no corresponden al periodo y los filtros indicados.",
                    code="mantenimiento_fuera_de_filtro",
                )
            candidates = [r for r in candidates if r.id in chosen]
        if not candidates:
            raise BusinessRuleError(
                "No hay mantenimientos finalizados para incluir con ese periodo y esos filtros.",
                code="sin_mantenimientos",
            )
        filters = self._filter_labels(scope)
        report = self.reports.add(
            MaintenanceReport(
                author_id=user.id,
                period_from=scope.date_from,
                period_to=scope.date_to,
                title=content.title,
                observations=content.observations,
                findings=content.findings or None,
                recommendations=content.recommendations or None,
                pending_work=content.pending_work or None,
                filters=filters,
                record_ids=[r.id for r in candidates],
            )
        )
        supervisors = [
            u.id for u in self.users.active_with_permission(Permission.MAINTENANCE_SUPERVISE) if u.id != user.id
        ]
        count = f"{len(candidates)} mantenimiento" + ("s" if len(candidates) != 1 else "")
        self.notifications.notify(
            supervisors,
            f"Informe de mantenimiento: {content.title}"[:150],
            f"{user.full_name} envió «{content.title}»: {count} del {scope.date_from:%d/%m/%Y} al "
            f"{scope.date_to:%d/%m/%Y}." + (" Incluye recomendaciones." if content.recommendations else ""),
            maintenance_report_id=report.id,
        )
        self.audit.record(
            ctx,
            "mantenimiento.informe_enviar",
            entity_type="maintenance_report",
            entity_id=report.id,
            details={
                "desde": scope.date_from.isoformat(),
                "hasta": scope.date_to.isoformat(),
                "mantenimientos": len(candidates),
                "filtros": filters,
            },
        )
        self.session.commit()
        self.session.refresh(report)
        return report

    # --- Consulta ----------------------------------------------------------------------------------

    def search(  # noqa: PLR0913 - filtros del listado
        self,
        ctx: RequestContext,
        *,
        offset: int,
        limit: int,
        author_id: int | None = None,
        period_from: date | None = None,
        period_to: date | None = None,
        q: str | None = None,
    ) -> tuple[Sequence[MaintenanceReport], int]:
        """El director y el administrador ven todos los informes; el personal, solo los que envió."""
        user = _require_user(ctx)
        ensure_date_range(period_from, period_to, allow_equal=True)
        author = author_id if _supervises(user) else user.id
        return self.reports.search(
            offset=offset, limit=limit, author_id=author, period_from=period_from, period_to=period_to, q=q
        )

    def get(self, ctx: RequestContext, report_id: int) -> MaintenanceReport:
        user = _require_user(ctx)
        report = self.reports.get(report_id)
        # Un informe ajeno se informa como inexistente para no revelar su existencia.
        if report is None or not (report.author_id == user.id or _supervises(user)):
            raise NotFoundError("Informe de mantenimiento no encontrado.")
        return report

    def records_of(self, report: MaintenanceReport) -> Sequence[MaintenanceRecord]:
        return self.records.by_ids(report.record_ids)

    def pdf(self, ctx: RequestContext, report_id: int) -> RenderedFile:
        report = self.get(ctx, report_id)
        built = ReportService(self.session).maintenance_report(ctx, report, self.records_of(report))
        self.audit.record(ctx, "mantenimiento.informe_descargar", entity_type="maintenance_report", entity_id=report.id)
        self.session.commit()
        return render_pdf(built)
