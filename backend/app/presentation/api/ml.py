"""Machine learning: estimación en vivo, historial de predicciones y comparación real vs. estimado."""

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status

from app.business.ml.prediction_service import (
    PredictionHistoryService,
    PredictionView,
    ProvisionalPredictionService,
)
from app.core.clock import utcnow
from app.core.permissions import Permission
from app.presentation.api.deps import AuthContext, CurrentAuth, DbSession, require
from app.presentation.schemas.common import Page
from app.presentation.schemas.ml import (
    ComparisonOut,
    ComparisonSummaryOut,
    PredictionOut,
    PredictionRequest,
    ProvisionalPredictionOut,
    WeeklyOutlookOut,
)

router = APIRouter(tags=["Machine learning"])

PredictionReader = Annotated[AuthContext, Depends(require(Permission.PREDICTIONS_READ))]
PredictionGenerator = Annotated[AuthContext, Depends(require(Permission.PREDICTIONS_GENERATE))]
MAX_COMPARISON_DAYS = 366


@router.get(
    "/ml/provisional",
    response_model=ProvisionalPredictionOut,
    summary="Volumen estimado para hoy por estación conectada (modelo provisional, cualquier rol)",
)
def provisional_estimates(db: DbSession, _: CurrentAuth) -> ProvisionalPredictionOut:
    return ProvisionalPredictionOut(**ProvisionalPredictionService(db).estimate())


@router.get(
    "/ml/outlook",
    response_model=WeeklyOutlookOut,
    summary="Agua captada los últimos 7 días y prevista para los 7 siguientes (provisional, cualquier rol)",
)
def weekly_outlook(db: DbSession, _: CurrentAuth) -> WeeklyOutlookOut:
    return WeeklyOutlookOut(**ProvisionalPredictionService(db).outlook())


def to_prediction_out(view: PredictionView) -> PredictionOut:
    p = view.prediction
    error = (
        round(p.result_liters - view.actual_liters, 2)
        if view.day_complete and p.result_liters is not None and view.actual_liters is not None
        else None
    )
    return PredictionOut(
        id=p.id,
        device_id=p.device_id,
        device_code=p.device.code,
        device_name=p.device.name,
        base_date=p.base_date,
        target_date=p.target_date,
        generated_at=p.generated_at,
        origin=p.origin,  # type: ignore[arg-type]
        status=p.status,  # type: ignore[arg-type]
        result_liters=p.result_liters,
        actual_liters=round(view.actual_liters, 2) if view.actual_liters is not None else None,
        error_liters=error,
        day_complete=view.day_complete,
        model_version=p.model.version,
        mesh_area_m2=p.mesh_area_m2,
        variables=p.variables,
        missing=p.missing,
        filled=p.filled or [],
    )


@router.post(
    "/predictions",
    response_model=list[PredictionOut],
    status_code=status.HTTP_201_CREATED,
    summary="Registrar la predicción de un día (hoy por defecto); no duplica la de una misma estación y versión",
)
def generate_predictions(payload: PredictionRequest, db: DbSession, auth: PredictionGenerator) -> list[PredictionOut]:
    service = PredictionHistoryService(db)
    today = utcnow().astimezone(service.tz).date()
    origin = "retrospectiva" if payload.target_date and payload.target_date < today else "solicitada"
    saved = service.record(auth.ctx, origin=origin, target_date=payload.target_date, device_id=payload.device_id)
    views, _ = service.history(
        offset=0,
        limit=len(saved) or 1,
        device_id=payload.device_id,
        date_from=payload.target_date or today,
        date_to=payload.target_date or today,
    )
    return [to_prediction_out(v) for v in views]


@router.get("/predictions", response_model=Page[PredictionOut], summary="Historial de predicciones")
def list_predictions(  # noqa: PLR0913 - filtros documentados
    db: DbSession,
    _: PredictionReader,
    device_id: int | None = None,
    date_from: date | None = Query(default=None, description="Desde esta fecha predicha"),
    date_to: date | None = None,
    prediction_status: Annotated[Literal["generada", "datos_insuficientes"] | None, Query(alias="status")] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[PredictionOut]:
    views, total = PredictionHistoryService(db).history(
        offset=offset, limit=limit, device_id=device_id, date_from=date_from, date_to=date_to, status=prediction_status
    )
    return Page(items=[to_prediction_out(v) for v in views], total=total, offset=offset, limit=limit)


@router.get(
    "/predictions/comparison",
    response_model=ComparisonOut,
    summary="Volumen real vs. estimado por día (por defecto, los últimos 30 días)",
)
def compare_predictions(
    db: DbSession,
    _: PredictionReader,
    device_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> ComparisonOut:
    service = PredictionHistoryService(db)
    end = date_to or utcnow().astimezone(service.tz).date()
    start = date_from or end - timedelta(days=29)
    start = max(start, end - timedelta(days=MAX_COMPARISON_DAYS))
    views, _ = service.history(offset=0, limit=5000, device_id=device_id, date_from=start, date_to=end)
    items = sorted((to_prediction_out(v) for v in views), key=lambda i: (i.target_date, i.device_code))
    compared = [i for i in items if i.error_liters is not None]
    summary = ComparisonSummaryOut(
        days_compared=len(compared),
        mae_liters=round(sum(abs(i.error_liters) for i in compared) / len(compared), 2) if compared else None,  # type: ignore[arg-type]
        bias_liters=round(sum(i.error_liters for i in compared) / len(compared), 2) if compared else None,  # type: ignore[misc]
        total_estimated_liters=round(sum(i.result_liters for i in compared), 2) if compared else None,  # type: ignore[misc]
        total_actual_liters=round(sum(i.actual_liters for i in compared), 2) if compared else None,  # type: ignore[misc]
    )
    return ComparisonOut(date_from=start, date_to=end, summary=summary, items=items)
