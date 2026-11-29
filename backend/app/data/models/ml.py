"""Modelo de ML registrado y predicciones guardadas (historial y comparación real vs. estimado)."""

from datetime import date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.data.database import Base
from app.data.models.iot import Device

PREDICTION_STATUSES = ("generada", "datos_insuficientes")
# automatica: la registra el sistema cada día; solicitada: un usuario la pidió;
# retrospectiva: se calculó después para un día pasado, solo con los datos disponibles al cierre del día base.
PREDICTION_ORIGINS = ("automatica", "solicitada", "retrospectiva")


class MlModel(Base):
    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(40), unique=True)
    horizon: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON)  # metadatos del artefacto: datos, objetivo, métricas
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint(f"status IN {PREDICTION_STATUSES}", name="status"),
        CheckConstraint(f"origin IN {PREDICTION_ORIGINS}", name="origin"),
        CheckConstraint("result_liters IS NULL OR result_liters >= 0", name="result_liters"),
        CheckConstraint("status <> 'generada' OR result_liters IS NOT NULL", name="generada_con_resultado"),
        # Una predicción por estación, día y versión del modelo: no se duplica ni se reescribe.
        UniqueConstraint("model_id", "device_id", "target_date", name="uq_predictions_model_device_target"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("ml_models.id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    base_date: Mapped[date] = mapped_column(Date)  # día D (datos usados, hora de Bolivia)
    target_date: Mapped[date] = mapped_column(Date, index=True)  # día D+1 (volumen estimado)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    origin: Mapped[str] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String(20))
    result_liters: Mapped[float | None] = mapped_column(Float)
    mesh_area_m2: Mapped[float | None] = mapped_column(Float)
    variables: Mapped[dict] = mapped_column(JSON)  # variables usadas (null = no disponible)
    missing: Mapped[list] = mapped_column(JSON)  # variables que la estación no midió
    filled: Mapped[list] = mapped_column(JSON, default=list)  # completadas con la climatología de Titicachi
    requested_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    model: Mapped[MlModel] = relationship(lazy="joined")
    device: Mapped[Device] = relationship(lazy="joined")
