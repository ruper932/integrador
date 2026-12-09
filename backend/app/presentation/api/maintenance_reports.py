"""Informes de mantenimiento: el personal los envía al director; el administrador también los consulta."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.business.services.maintenance_report_service import (
    MaintenanceReportService,
    ReportContent,
    ReportScope,
)
from app.core.permissions import Permission
from app.data.models.inventory import MaintenanceReport
from app.presentation.api.deps import AuthContext, DbSession, require, require_any
from app.presentation.api.inventory import to_maintenance_out
from app.presentation.schemas.common import Page
from app.presentation.schemas.inventory import (
    MaintenanceReportCandidateOut,
    MaintenanceReportDetailOut,
    MaintenanceReportIn,
    MaintenanceReportOut,
    MaintenanceReportPreviewOut,
    MaintenanceReportScopeIn,
)

router = APIRouter(tags=["Mantenimiento"])

Sender = Annotated[AuthContext, Depends(require(Permission.MAINTENANCE_REGISTER))]
# El servicio decide qué ve cada uno: el autor, los suyos; el director y el administrador, todos.
Reader = Annotated[AuthContext, Depends(require_any(Permission.MAINTENANCE_REGISTER, Permission.MAINTENANCE_SUPERVISE))]


def to_scope(payload: MaintenanceReportScopeIn) -> ReportScope:
    return ReportScope(
        date_from=payload.date_from,
        date_to=payload.date_to,
        device_id=payload.device_id,
        maintenance_type=payload.maintenance_type,
        final_status=payload.final_status,
        origin=payload.origin,
    )


def to_report_out(r: MaintenanceReport) -> MaintenanceReportOut:
    return MaintenanceReportOut(
        id=r.id,
        author_id=r.author_id,
        author_full_name=r.author.full_name,
        period_from=r.period_from,
        period_to=r.period_to,
        title=r.title,
        observations=r.observations,
        findings=r.findings,
        recommendations=r.recommendations,
        pending_work=r.pending_work,
        filters=r.filters or {},
        records_count=len(r.record_ids),
        created_at=r.created_at,
    )


@router.get(
    "/maintenance-reports/preview",
    response_model=MaintenanceReportPreviewOut,
    summary="Mantenimientos finalizados por el usuario que se pueden incluir con ese periodo y filtros",
)
def preview_report(
    db: DbSession, auth: Sender, scope: Annotated[MaintenanceReportScopeIn, Query()]
) -> MaintenanceReportPreviewOut:
    preview = MaintenanceReportService(db).preview(auth.ctx, to_scope(scope))
    return MaintenanceReportPreviewOut(
        items=[
            MaintenanceReportCandidateOut(record=to_maintenance_out(c.record), reported_in=c.reported_in)
            for c in preview.candidates
        ],
        first_date=preview.first_date,
        last_date=preview.last_date,
        min_date=preview.min_date,
        max_date=preview.max_date,
    )


@router.post(
    "/maintenance-reports",
    response_model=MaintenanceReportOut,
    status_code=status.HTTP_201_CREATED,
    summary="Enviar al director el informe de los mantenimientos elegidos de un periodo",
)
def send_report(payload: MaintenanceReportIn, db: DbSession, auth: Sender) -> MaintenanceReportOut:
    report = MaintenanceReportService(db).send(
        auth.ctx,
        scope=to_scope(payload),
        content=ReportContent(
            title=payload.title,
            observations=payload.observations,
            findings=payload.findings,
            recommendations=payload.recommendations,
            pending_work=payload.pending_work,
        ),
        record_ids=payload.record_ids,
    )
    return to_report_out(report)


@router.get("/maintenance-reports", response_model=Page[MaintenanceReportOut], summary="Informes de mantenimiento")
def list_reports(  # noqa: PLR0913 - filtros documentados
    db: DbSession,
    auth: Reader,
    author_id: int | None = Query(default=None, description="Responsable (solo director y administrador)"),
    period_from: date | None = Query(
        default=None, description="Informes cuyo periodo llega hasta esta fecha o después"
    ),
    period_to: date | None = Query(default=None, description="Informes cuyo periodo empieza hasta esta fecha"),
    q: Annotated[str | None, Query(max_length=100, description="Texto en el asunto o el contenido")] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
) -> Page[MaintenanceReportOut]:
    reports, total = MaintenanceReportService(db).search(
        auth.ctx,
        offset=offset,
        limit=limit,
        author_id=author_id,
        period_from=period_from,
        period_to=period_to,
        q=q.strip() if q else None,
    )
    return Page(items=[to_report_out(r) for r in reports], total=total, offset=offset, limit=limit)


@router.get("/maintenance-reports/{report_id}", response_model=MaintenanceReportDetailOut)
def get_report(report_id: int, db: DbSession, auth: Reader) -> MaintenanceReportDetailOut:
    service = MaintenanceReportService(db)
    report = service.get(auth.ctx, report_id)
    return MaintenanceReportDetailOut(
        **to_report_out(report).model_dump(), records=[to_maintenance_out(r) for r in service.records_of(report)]
    )


@router.get("/maintenance-reports/{report_id}/pdf", summary="Descargar el informe en PDF")
def report_pdf(report_id: int, db: DbSession, auth: Reader) -> Response:
    rendered = MaintenanceReportService(db).pdf(auth.ctx, report_id)
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers={"Content-Disposition": f'attachment; filename="{rendered.filename}"'},
    )
