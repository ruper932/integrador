"""Traducción de errores de integridad de PostgreSQL a errores de negocio."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError

# Nombre para el usuario de las columnas obligatorias que una edición podría enviar como null.
COLUMN_LABELS = {
    "name": "nombre",
    "code": "código",
    "status": "estado",
    "description": "descripción",
    "title": "título",
    "unit": "unidad",
    "full_name": "nombre completo",
    "username": "usuario",
    "maintenance_type": "tipo de mantenimiento",
    "final_status": "estado final",
    "priority": "prioridad",
    "quantity": "cantidad",
    "min_stock": "stock mínimo",
    "category_id": "categoría",
    "device_id": "dispositivo",
    "sensor_type_id": "tipo de sensor",
    "sample_interval_s": "intervalo de envío",
}


@contextmanager
def integrity_guard(session: Session, *, duplicate_message: str = "El registro ya existe.") -> Iterator[None]:
    try:
        yield
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        sqlstate = getattr(exc.orig, "sqlstate", None)
        if sqlstate == "23505":
            raise ConflictError(duplicate_message, code="duplicado") from None
        if sqlstate == "23503":
            raise BusinessRuleError(
                "Una de las referencias indicadas no existe.", code="referencia_inexistente"
            ) from None
        if sqlstate == "23502":
            # Un campo obligatorio enviado como null en una edición: se nombra el campo.
            column = getattr(getattr(exc.orig, "diag", None), "column_name", None)
            label = COLUMN_LABELS.get(column or "", column)
            message = f"El campo «{label}» es obligatorio y no puede quedar vacío." if column else None
            raise BusinessRuleError(
                message or "Falta un dato obligatorio.",
                code="campo_obligatorio",
                details={"campo": column} if column else None,
            ) from None
        raise BusinessRuleError("Los datos no cumplen las restricciones del sistema.", code="restriccion") from None
