"""Errores de aplicación y su traducción a respuestas HTTP consistentes.

Formato de error:
    {"error": {"code": "...", "message": "...", "details": ...}}
"""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "error"

    def __init__(self, message: str, *, code: str | None = None, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details


class BusinessRuleError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "regla_de_negocio"


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "no_encontrado"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflicto"


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "no_autenticado"


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "sin_permiso"


class TooManyRequestsError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "demasiadas_solicitudes"


def _error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


# Motivos en español de los errores de Pydantic (el usuario no debe ver mensajes técnicos en inglés).
_REASONS = {
    "missing": "es obligatorio",
    "string_too_short": "debe tener al menos {min_length} caracteres",
    "string_too_long": "debe tener como máximo {max_length} caracteres",
    "too_short": "debe tener al menos {min_length} elementos",
    "too_long": "debe tener como máximo {max_length} elementos",
    "greater_than": "debe ser mayor que {gt}",
    "greater_than_equal": "debe ser mayor o igual a {ge}",
    "less_than": "debe ser menor que {lt}",
    "less_than_equal": "debe ser menor o igual a {le}",
    "string_pattern_mismatch": "tiene un formato no válido",
    "int_type": "debe ser un número entero",
    "int_parsing": "debe ser un número entero",
    "int_from_float": "debe ser un número entero",
    "float_type": "debe ser un número",
    "float_parsing": "debe ser un número",
    "decimal_type": "debe ser un número",
    "decimal_parsing": "debe ser un número",
    "decimal_max_digits": "tiene demasiados dígitos",
    "decimal_max_places": "tiene demasiados decimales",
    "finite_number": "debe ser un número finito",
    "bool_type": "debe ser sí o no",
    "bool_parsing": "debe ser sí o no",
    "string_type": "debe ser texto",
    "enum": "debe ser una de las opciones: {expected}",
    "literal_error": "debe ser una de las opciones: {expected}",
    "date_type": "debe ser una fecha válida",
    "date_parsing": "debe ser una fecha válida",
    "date_from_datetime_parsing": "debe ser una fecha válida",
    "datetime_type": "debe ser una fecha y hora válidas",
    "datetime_parsing": "debe ser una fecha y hora válidas",
    "datetime_from_date_parsing": "debe ser una fecha y hora válidas",
    "timezone_aware": "debe incluir la zona horaria",
    "list_type": "debe ser una lista",
    "dict_type": "debe ser un objeto",
    "model_type": "debe ser un objeto",
    "model_attributes_type": "debe ser un objeto",
    "json_invalid": "no es un JSON válido",
    "extra_forbidden": "no está permitido",
    "uuid_parsing": "debe ser un identificador válido",
}
_LOCATIONS = {"body", "query", "path", "header", "cookie"}


def _reason(err: dict[str, Any]) -> str:
    kind = err.get("type", "")
    if kind == "value_error":  # validadores propios: su mensaje ya está en español
        return str(err.get("msg", "")).removeprefix("Value error, ")
    template = _REASONS.get(kind)
    if template is None:
        return "no es válido"
    try:
        return template.format(**(err.get("ctx") or {}))
    except (KeyError, IndexError):
        return template.split(":")[0]


def _field(loc: list[Any]) -> str | None:
    names = [str(p) for p in loc if p not in _LOCATIONS and not isinstance(p, int)]
    return names[-1] if names else None


def validation_details(errors: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Mensaje para el usuario y detalle por campo. Nunca repite el valor recibido (puede ser una contraseña)."""
    details = []
    for err in errors:
        loc = list(err.get("loc", []))
        details.append({"loc": loc, "field": _field(loc), "msg": _reason(err), "type": err.get("type")})
    if not details:
        return "Los datos enviados no son válidos.", details
    first = details[0]
    reason = first["msg"].rstrip(".")
    if first["field"]:
        message = f"Revise «{first['field'].replace('_', ' ')}»: {reason}."
    else:
        message = f"{reason[:1].upper()}{reason[1:]}."
    if len(details) > 1:
        message += f" Hay {len(details) - 1} error(es) más en el formulario."
    return message, details


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        message, details = validation_details(list(exc.errors()))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_body("validacion", message, details),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        # El detalle queda en el registro del servidor; al usuario no se le muestran trazas ni datos internos.
        logger.exception("Error no controlado", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                "error_interno",
                "El servidor tuvo un problema al procesar la solicitud. "
                "Intente de nuevo; si persiste, avise al administrador.",
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        messages = {404: "Recurso no encontrado.", 405: "Método no permitido."}
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body("http_error", messages.get(exc.status_code, str(exc.detail))),
        )
