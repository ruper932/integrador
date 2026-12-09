"""Estimación PROVISIONAL del volumen con el único modelo de ML y datos en vivo de las estaciones.

El artefacto vigente (`titicachi-*`, notebooks/titicachi) se entrenó con el clima real de Titicachi (NASA
POWER, 2015–2022) y un volumen ESTIMADO con la fórmula física de captación, porque todavía no hay volumen
medido. Es provisional: se reentrena con el volumen real de la estación. Las estimaciones se calculan al
consultar y no se guardan; las tablas `ml_models`/`predictions` y la comparación real vs. estimado quedan para
el modelo de producción.

Para cada estación conectada se arma el día base D (ayer, completo, hora de Bolivia) con el mismo código de
preparación del entrenamiento y se estima el volumen de hoy (D+1).
"""

import json
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import joblib
import pandas as pd
from sklearn.exceptions import InconsistentVersionWarning
from sqlalchemy.orm import Session

from app.business.ml.features import MIN_HOURLY_COVERAGE, build_daily
from app.business.ml.inference import predict
from app.business.rules.dates import ensure_date_range
from app.business.services.audit_service import AuditService
from app.business.services.context import RequestContext
from app.business.services.measurement_service import VOLUME_TYPE_CODE, MeasurementService
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.data.models.iot import Device
from app.data.models.ml import MlModel, Prediction
from app.data.repositories.iot import DeviceRepository, SensorRepository
from app.data.repositories.ml import MlModelRepository, PredictionRepository

PROVISIONAL = True
TRAINING_MESH_AREA_M2 = 40.0  # área de malla del entrenamiento si el artefacto no la indica
HISTORY_DAYS = 7  # días previos al día base: volumen del día anterior y media de 7 días
# Mismos códigos que los tipos de sensor del sistema y que las columnas usadas al entrenar.
VARIABLES = (
    "temperatura",
    "humedad_relativa",
    "presion_atmosferica",
    "velocidad_viento",
    "niebla",
    "volumen_captado",
)
VOLUME_FEATURES = ("volumen_dia", "volumen_dia_anterior", "volumen_media_7d")


@lru_cache(maxsize=2)
def _load(path: str, modified: float) -> dict[str, Any]:
    # El artefacto viene de la ubicación controlada (montada de solo lectura); joblib ejecuta pickle.
    with warnings.catch_warnings():
        warnings.simplefilter("error", InconsistentVersionWarning)
        return joblib.load(path)


# Límite de las predicciones retrospectivas (calculadas después para un día pasado).
MAX_RETROSPECTIVE_DAYS = 366


def load_artifact(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Artefacto cargado (se relee si cambia el archivo) o el motivo por el que no está disponible."""
    if not path.is_file():
        return None, f"No se encontró el artefacto del modelo ({path.name}) en la carpeta de artefactos."
    try:
        return _load(str(path), path.stat().st_mtime), None
    except InconsistentVersionWarning:
        return None, "El artefacto fue entrenado con otra versión de scikit-learn; vuelva a entrenarlo."
    except Exception:  # noqa: BLE001 - un artefacto dañado no debe tumbar la API
        return None, "El artefacto del modelo no se pudo leer."


class ProvisionalPredictionService:
    def __init__(self, session: Session) -> None:
        self.settings = get_settings()
        self.tz = ZoneInfo(self.settings.local_timezone)
        self.devices = DeviceRepository(session)
        self.measurements = MeasurementService(session)

    def estimate(self) -> dict[str, Any]:
        now = utcnow()
        today = now.astimezone(self.tz).date()
        base_day = today - timedelta(days=1)
        artifact, reason = load_artifact(self.settings.ml_artifact_path)
        # Todas las estaciones activas: la estimación de hoy usa los datos de ayer (y la climatología para lo
        # que no midieron), así que no depende de que estén conectadas en este momento.
        connected = [d for d in self.devices.list(limit=1000, order_by=Device.code) if d.status == "activo"]
        metadata = artifact["metadata"] if artifact else {}
        return {
            "provisional": PROVISIONAL,
            "modelo_disponible": artifact is not None,
            "motivo": reason,
            "version_modelo": metadata.get("version_modelo"),
            "horizonte": metadata.get("horizonte_supuesto"),
            "metricas_simulacion": metadata.get("metricas_prueba"),
            "generado_en": now,
            "dia_base": base_day,
            "fecha_predicha": today,
            "estaciones": [self._station(d, artifact, base_day, now)[0] for d in connected] if artifact else [],
        }

    def outlook(self) -> dict[str, Any]:
        """Agua captada en los últimos 7 días completos y prevista para los 7 siguientes (desde hoy).

        Solo cuentan las estaciones activas que enviaron volumen en la última semana: una estación sin datos
        no tiene captación que mostrar ni de la cual partir. La previsión:
        - Hoy: el modelo (día base = ayer), igual que la estimación provisional.
        - Los 6 días siguientes: el modelo no puede (le falta el día base), así que se usa la climatología de
          Titicachi para esas fechas (NASA POWER 2015–2025), ajustada por cómo viene la semana: el cociente entre
          lo captado y lo que la climatología esperaba esos 7 días, acotado entre 0,5 y 1,5.
        """
        now = utcnow()
        today = now.astimezone(self.tz).date()
        past = [today - timedelta(days=d) for d in range(7, 0, -1)]
        future = [today + timedelta(days=d) for d in range(7)]
        artifact, reason = load_artifact(self.settings.ml_artifact_path)
        climate = (artifact or {}).get("climatologia", {})
        training_area = float((artifact or {}).get("metadata", {}).get("area_malla_m2", TRAINING_MESH_AREA_M2))
        min_hours = round(MIN_HOURLY_COVERAGE * 24)

        past_total: dict[date, float] = dict.fromkeys(past, 0.0)
        past_seen: set[date] = set()
        future_total: dict[date, float] = dict.fromkeys(future, 0.0)
        stations = []
        adjustments = []
        for device in self.devices.list(limit=1000, order_by=Device.code):
            if device.status != "activo":
                continue
            series = self.measurements.series(
                sensor_type_code=VOLUME_TYPE_CODE,
                bucket="day",
                date_from=datetime.combine(past[0], time(), self.tz),
                date_to=datetime.combine(today, time(), self.tz),
                device_id=device.id,
            )
            real = {
                pd.Timestamp(p.bucket).date(): float(p.value)
                for p in series.points
                if p.value is not None and (p.count or 0) >= min_hours
            }
            if not real:
                continue
            stations.append(device.code)
            for day, liters in real.items():
                past_total[day] += liters
                past_seen.add(day)
            # Climatología a la escala de la malla de esta estación.
            collector = device.fog_collector
            area = float(collector.mesh_area_m2) if collector and collector.mesh_area_m2 else training_area
            scale = area / training_area

            def expected(day: date, scale: float = scale) -> float | None:
                value = climate.get(pd.Timestamp(day).day_of_year, {}).get("volumen_dia")
                return None if value is None else float(value) * scale

            expected_past = [expected(d) for d in real]
            adjustment = 1.0
            if all(e is not None for e in expected_past) and sum(expected_past) > 0:  # type: ignore[arg-type]
                adjustment = min(1.5, max(0.5, sum(real.values()) / sum(expected_past)))  # type: ignore[arg-type]
            adjustments.append(adjustment)
            if artifact is not None:
                station, _ = self._station(device, artifact, today - timedelta(days=1), now)
                if station["resultado_litros"] is not None:
                    future_total[today] += station["resultado_litros"]
            for day in future[1:]:
                value = expected(day)
                if value is not None:
                    future_total[day] += value * adjustment

        past_days = [{"fecha": d, "litros": round(past_total[d], 1) if d in past_seen else None} for d in past]
        future_days = [
            {"fecha": d, "litros": round(future_total[d], 1), "metodo": "modelo" if d == today else "climatologia"}
            for d in future
        ]
        last_week = round(sum(past_total[d] for d in past_seen), 1)
        next_week = round(sum(future_total.values()), 1)
        return {
            "provisional": PROVISIONAL,
            "modelo_disponible": artifact is not None,
            "motivo": reason,
            "version_modelo": (artifact or {}).get("metadata", {}).get("version_modelo"),
            "generado_en": now,
            "estaciones": stations,
            "semana_pasada": {
                "desde": past[0],
                "hasta": past[-1],
                "total_litros": last_week if stations else None,
                "dias_con_datos": len(past_seen),
                "dias": past_days,
            },
            "proxima_semana": {
                "desde": future[0],
                "hasta": future[-1],
                "total_litros": next_week if stations and artifact is not None else None,
                "ajuste_climatologia": round(sum(adjustments) / len(adjustments), 2) if adjustments else None,
                "dias": future_days,
            },
            "variacion": round((next_week - last_week) / last_week, 3) if stations and last_week > 0 else None,
        }

    def _hourly(self, device: Device, start: datetime, end: datetime) -> pd.DataFrame:
        """Lecturas válidas por hora (vacío donde no hubo lectura, nunca 0)."""
        index = pd.date_range(
            pd.Timestamp(start).tz_convert("UTC"), pd.Timestamp(end).tz_convert("UTC"), freq="h", inclusive="left"
        )
        hourly = pd.DataFrame(index=index, columns=list(VARIABLES), dtype=float)
        for code in VARIABLES:
            series = self.measurements.series(
                sensor_type_code=code, bucket="hour", date_from=start, date_to=end, device_id=device.id
            )
            for point in series.points:
                hourly.loc[pd.Timestamp(point.bucket).tz_convert("UTC"), code] = point.value
        return hourly.rename_axis("measured_at").reset_index()

    def _station(
        self, device: Device, artifact: dict[str, Any], base_day: Any, until: datetime
    ) -> tuple[dict[str, Any], float]:
        """Estimación para el día siguiente a `base_day` usando solo las lecturas anteriores a `until`.
        Devuelve también el factor de escala de la malla."""
        start = datetime.combine(base_day - timedelta(days=HISTORY_DAYS), time(), self.tz)
        hourly = self._hourly(device, start, until)
        daily = build_daily(hourly)
        row = daily.loc[pd.Timestamp(base_day)] if pd.Timestamp(base_day) in daily.index else pd.Series(dtype=float)
        variables = {f: (None if pd.isna(row.get(f)) else round(float(row[f]), 3)) for f in artifact["features"]}

        # El modelo aprendió litros de una malla de 40 m²: el volumen se lleva a esa escala y se devuelve.
        collector = device.fog_collector
        area = float(collector.mesh_area_m2) if collector and collector.mesh_area_m2 else None
        training_area = float(artifact["metadata"].get("area_malla_m2", TRAINING_MESH_AREA_M2))
        factor = training_area / area if area else 1.0
        scaled = row.copy()
        for feature in VOLUME_FEATURES:
            if feature in scaled:
                scaled[feature] = scaled[feature] * factor
        # Lo que la estación no midió se completa con la climatología de Titicachi del mismo día del año
        # (NASA POWER 2015–2025, guardada en el artefacto). Queda registrado en «completadas».
        climate = artifact.get("climatologia", {}).get(pd.Timestamp(base_day).day_of_year, {})
        filled = [f for f in artifact["features"] if pd.isna(scaled.get(f)) and f in climate]
        for feature in filled:
            scaled[feature] = climate[feature]
            shown = climate[feature] / factor if feature in VOLUME_FEATURES else climate[feature]
            variables[feature] = round(float(shown), 3)
        result = predict(artifact, scaled, (base_day + timedelta(days=1)).isoformat())
        estimate = result["resultado_litros"]

        local_day = pd.to_datetime(hourly["measured_at"]).dt.tz_convert(self.tz).dt.date
        today_volume = hourly.loc[local_day == base_day + timedelta(days=1), "volumen_captado"].sum(min_count=1)
        return {
            "device_id": device.id,
            "device_code": device.code,
            "device_name": device.name,
            "fog_collector": collector.name if collector else None,
            "mesh_area_m2": area,
            "last_seen_at": device.last_seen_at,
            "estado": result["estado"],
            "resultado_litros": round(estimate / factor, 2) if estimate is not None else None,
            "referencia_media_7d_litros": variables.get("volumen_media_7d"),
            "captado_hoy_litros": None if pd.isna(today_volume) else round(float(today_volume), 2),
            "variables": variables,
            # No medidas por la estación (también si se estimó sin ellas o completándolas).
            "faltantes": [f for f in artifact["features"] if pd.isna(row.get(f))],
            "completadas": filled,
        }, factor


# --- Historial de predicciones ------------------------------------------------------------------------


@dataclass(frozen=True)
class PredictionView:
    prediction: Prediction
    actual_liters: float | None  # volumen real medido el día predicho (None si no hay lecturas)
    day_complete: bool  # False mientras el día predicho no terminó (el real es parcial)


class PredictionHistoryService:
    """Guarda las predicciones (fecha, variables usadas, resultado, versión del modelo y estado) y las compara
    con el volumen real registrado. Una predicción por estación, día y versión: nunca se reescribe."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.estimator = ProvisionalPredictionService(session)
        self.models = MlModelRepository(session)
        self.predictions = PredictionRepository(session)
        self.sensors = SensorRepository(session)
        self.audit = AuditService(session)
        self.tz = self.estimator.tz

    def _model(self, artifact: dict[str, Any]) -> MlModel:
        metadata = artifact["metadata"]
        model = self.models.get_by(version=metadata["version_modelo"])
        if model is None:
            horizon = metadata.get("horizonte") or metadata.get("horizonte_supuesto") or "Día siguiente (D+1)"
            model = self.models.add(
                MlModel(
                    version=metadata["version_modelo"],
                    horizon=horizon,
                    details=json.loads(json.dumps(metadata, default=str)),
                )
            )
        return model

    def _active(self, device_id: int | None) -> list[Device]:
        """Estaciones activas (lo que no midan se completa con la climatología y queda indicado)."""
        devices = [self.estimator.devices.get(device_id)] if device_id else self.estimator.devices.list(limit=1000)
        return [d for d in devices if d is not None and d.status == "activo"]

    def record(
        self,
        ctx: RequestContext | None,
        *,
        origin: str,
        target_date: date | None = None,
        device_id: int | None = None,
        recalculate: bool = False,
    ) -> list[Prediction]:
        """Guarda la predicción de cada estación activa para `target_date` (hoy por defecto).

        Con `recalculate` (solo desde la línea de comandos, p. ej. después de completar lecturas que faltaban),
        la predicción ya guardada se vuelve a calcular con los datos disponibles al cierre del día base y queda
        como retrospectiva; la operación se registra en auditoría.
        """
        now = utcnow()
        today = now.astimezone(self.tz).date()
        target = target_date or today
        if target > today:
            raise BusinessRuleError("No se predice un día que todavía no empezó.", code="fecha_futura")
        if target < today - timedelta(days=MAX_RETROSPECTIVE_DAYS):
            # Sin lecturas de la estación, todo saldría de la climatología: no sería una predicción de esa estación.
            raise BusinessRuleError(
                f"Solo se calculan predicciones de los últimos {MAX_RETROSPECTIVE_DAYS} días.", code="fecha_muy_antigua"
            )
        artifact, reason = load_artifact(self.estimator.settings.ml_artifact_path)
        if artifact is None:
            raise BusinessRuleError(reason or "El modelo no está disponible.", code="modelo_no_disponible")
        # Un solo proceso registra a la vez: el otro espera y encuentra las predicciones ya guardadas.
        self.predictions.lock_recording()
        model = self._model(artifact)
        base = target - timedelta(days=1)
        # Solo lo disponible al cierre del día base (sin datos del día predicho ni posteriores).
        until = min(now, datetime.combine(target, time(), self.tz))
        saved = []
        recalculated = 0
        for device in self._active(device_id):
            existing = self.predictions.find(model_id=model.id, device_id=device.id, target_date=target)
            if existing and not recalculate:
                saved.append(existing)
                continue
            station, _ = self.estimator._station(device, artifact, base, until)  # noqa: SLF001 - mismo módulo
            if existing:
                existing.base_date = base
                existing.generated_at = now
                existing.origin = "retrospectiva" if target < today else existing.origin
                existing.status = station["estado"]
                existing.result_liters = station["resultado_litros"]
                existing.mesh_area_m2 = station["mesh_area_m2"]
                existing.variables = station["variables"]
                existing.missing = station["faltantes"]
                existing.filled = station["completadas"]
                saved.append(existing)
                recalculated += 1
                continue
            saved.append(
                self.predictions.add(
                    Prediction(
                        model_id=model.id,
                        device_id=device.id,
                        base_date=base,
                        target_date=target,
                        origin=origin,
                        status=station["estado"],
                        result_liters=station["resultado_litros"],
                        mesh_area_m2=station["mesh_area_m2"],
                        variables=station["variables"],
                        missing=station["faltantes"],
                        filled=station["completadas"],
                        requested_by_id=ctx.user_id if ctx else None,
                    )
                )
            )
        if ctx is not None:
            self.audit.record(
                ctx,
                "prediccion.generar",
                entity_type="prediction",
                details={"fecha_predicha": target.isoformat(), "origen": origin, "estaciones": len(saved)},
            )
        if recalculated:
            self.audit.record(
                ctx or RequestContext(user=None),  # sin usuario: lo ejecutó el sistema (línea de comandos)
                "prediccion.recalcular",
                entity_type="prediction",
                details={"fecha_predicha": target.isoformat(), "estaciones": recalculated},
            )
        self.session.commit()
        return saved

    def _actual(self, predictions: Sequence[Prediction]) -> dict[tuple[int, date], float]:
        """Volumen real por estación y día (suma de lecturas válidas, hora de Bolivia)."""
        actual: dict[tuple[int, date], float] = {}
        by_device: dict[int, list[date]] = {}
        for p in predictions:
            by_device.setdefault(p.device_id, []).append(p.target_date)
        for device_id, days in by_device.items():
            start = datetime.combine(min(days), time(), self.tz)
            end = datetime.combine(max(days) + timedelta(days=1), time(), self.tz)
            series = self.estimator.measurements.series(
                sensor_type_code=VOLUME_TYPE_CODE, bucket="day", date_from=start, date_to=end, device_id=device_id
            )
            for point in series.points:
                if point.value is not None:
                    actual[(device_id, pd.Timestamp(point.bucket).date())] = float(point.value)
        return actual

    def history(self, **filters: Any) -> tuple[list[PredictionView], int]:
        ensure_date_range(filters.get("date_from"), filters.get("date_to"), allow_equal=True)  # días completos
        items, total = self.predictions.search(**filters)
        actual = self._actual(items)
        today = utcnow().astimezone(self.tz).date()
        return [
            PredictionView(p, actual.get((p.device_id, p.target_date)), p.target_date < today) for p in items
        ], total
