"""Esquemas del módulo provisional de estimación con el modelo de ML."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ProvisionalStationOut(BaseModel):
    device_id: int
    device_code: str
    device_name: str
    fog_collector: str | None
    mesh_area_m2: float | None
    last_seen_at: datetime | None
    estado: Literal["generada", "datos_insuficientes"]
    resultado_litros: float | None = Field(description="Volumen estimado para hoy")
    referencia_media_7d_litros: float | None = Field(description="Referencia simple: media de los últimos 7 días")
    captado_hoy_litros: float | None = Field(description="Volumen real captado hoy hasta el momento")
    variables: dict[str, float | None] = Field(description="Variables del día base usadas por el modelo")
    faltantes: list[str]
    completadas: list[str] = Field(
        default_factory=list, description="No medidas por la estación: completadas con la climatología de Titicachi"
    )


class ProvisionalPredictionOut(BaseModel):
    provisional: bool
    modelo_disponible: bool
    motivo: str | None
    version_modelo: str | None
    horizonte: str | None
    metricas_simulacion: dict[str, dict[str, float]] | None
    generado_en: datetime
    dia_base: date
    fecha_predicha: date
    estaciones: list[ProvisionalStationOut] = Field(description="Una por estación conectada; vacía si no hay ninguna")


# --- Historial de predicciones -------------------------------------------------------------------


class PredictionOut(BaseModel):
    id: int
    device_id: int
    device_code: str
    device_name: str
    base_date: date = Field(description="Día D: datos usados (hasta su cierre)")
    target_date: date = Field(description="Día D+1: volumen estimado")
    generated_at: datetime
    origin: Literal["automatica", "solicitada", "retrospectiva"]
    status: Literal["generada", "datos_insuficientes"]
    result_liters: float | None
    actual_liters: float | None = Field(description="Volumen real medido ese día (parcial si el día no terminó)")
    error_liters: float | None = Field(description="Estimado − real, solo con el día completo")
    day_complete: bool
    model_version: str
    mesh_area_m2: float | None
    variables: dict[str, float | None]
    missing: list[str]
    filled: list[str] = Field(description="Variables completadas con la climatología de Titicachi (NASA POWER)")


class PredictionRequest(BaseModel):
    target_date: date | None = Field(
        default=None,
        description="Día a predecir; vacío = hoy. Un día pasado se calcula "
        "solo con los datos disponibles al cierre del día anterior (retrospectiva).",
    )
    device_id: int | None = None


class ComparisonSummaryOut(BaseModel):
    days_compared: int = Field(description="Días completos con predicción y volumen real")
    mae_liters: float | None = Field(description="Error absoluto medio (L/día)")
    bias_liters: float | None = Field(description="Error medio con signo: positivo = el modelo sobreestima")
    total_estimated_liters: float | None
    total_actual_liters: float | None


class ComparisonOut(BaseModel):
    date_from: date
    date_to: date
    summary: ComparisonSummaryOut
    items: list[PredictionOut]


# --- Agua de la última semana y prevista para la siguiente --------------------------------------


class OutlookDayOut(BaseModel):
    fecha: date
    litros: float | None = Field(description="Total del día de las estaciones incluidas (null: sin datos)")
    metodo: Literal["modelo", "climatologia"] | None = Field(
        default=None, description="Previsión: hoy con el modelo; los días siguientes con la climatología ajustada"
    )


class OutlookPastWeekOut(BaseModel):
    desde: date
    hasta: date
    total_litros: float | None = Field(description="Agua captada en los 7 días completos anteriores a hoy")
    dias_con_datos: int
    dias: list[OutlookDayOut]


class OutlookNextWeekOut(BaseModel):
    desde: date
    hasta: date
    total_litros: float | None = Field(description="Agua prevista para hoy y los 6 días siguientes")
    ajuste_climatologia: float | None = Field(
        description="Cociente entre lo captado y lo que la climatología esperaba la última semana (0,5–1,5)"
    )
    dias: list[OutlookDayOut]


class WeeklyOutlookOut(BaseModel):
    provisional: bool
    modelo_disponible: bool
    motivo: str | None
    version_modelo: str | None
    generado_en: datetime
    estaciones: list[str] = Field(description="Estaciones activas que enviaron volumen la última semana")
    semana_pasada: OutlookPastWeekOut
    proxima_semana: OutlookNextWeekOut
    variacion: float | None = Field(description="Cambio relativo de la próxima semana frente a la pasada")
