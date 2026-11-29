"""Repositorio del modelo de ML registrado y de las predicciones guardadas."""

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import func, select

from app.data.models.ml import MlModel, Prediction
from app.data.repositories.base import Repository


class MlModelRepository(Repository[MlModel]):
    model = MlModel


# Distinto del bloqueo de las incidencias automáticas (72_014_001).
PREDICTION_RECORD_LOCK = 72_014_002


class PredictionRepository(Repository[Prediction]):
    model = Prediction

    def lock_recording(self) -> None:
        """Bloqueo de transacción: serializa el registro de predicciones entre procesos de la API (el ciclo
        automático corre en cada proceso y un usuario puede pedir la de hoy al mismo tiempo)."""
        self.session.execute(select(func.pg_advisory_xact_lock(PREDICTION_RECORD_LOCK)))

    def find(self, *, model_id: int, device_id: int, target_date: date) -> Prediction | None:
        return self.get_by(model_id=model_id, device_id=device_id, target_date=target_date)

    def search(
        self,
        *,
        offset: int,
        limit: int,
        device_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        status: str | None = None,
    ) -> tuple[Sequence[Prediction], int]:
        filters: list[Any] = []
        if device_id is not None:
            filters.append(Prediction.device_id == device_id)
        if date_from is not None:
            filters.append(Prediction.target_date >= date_from)
        if date_to is not None:
            filters.append(Prediction.target_date <= date_to)
        if status is not None:
            filters.append(Prediction.status == status)
        stmt = select(Prediction).where(*filters).order_by(Prediction.target_date.desc(), Prediction.device_id)
        return self.paginate(stmt, offset=offset, limit=limit)
