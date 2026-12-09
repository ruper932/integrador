"""Validación de imágenes de firmware de la estación (ESP32) antes de aceptarlas para OTA.

La versión no se escribe a mano: se lee de la marca «ATINA-FW:<versión>;» que el firmware lleva
compilada. Así la versión cargada coincide siempre con la que el ESP32 informa al arrancar y la
estación no vuelve a descargar la misma imagen en bucle.
"""

import re
from datetime import datetime, timedelta
from typing import Literal

from app.core.errors import BusinessRuleError

# Una actualización programada debe dejar tiempo para avisar en campo y no quedar olvidada meses.
MIN_SCHEDULE_LEAD = timedelta(minutes=5)
MAX_SCHEDULE_AHEAD = timedelta(days=90)
# Descargar (~1 MB por la red local), instalar, reiniciar y volver a enviar un lote toma pocos minutos. Pasado
# este plazo sin que la estación informe la versión nueva, la instalación se da por fallida y se reintenta.
UPDATE_TIMEOUT = timedelta(minutes=10)

UpdateState = Literal["sin_asignar", "programada", "en_espera", "actualizando", "reintentando", "actualizada"]

# Ranura de aplicación de la tabla de particiones por defecto del ESP32 con 4 MB (app0/app1 = 0x140000).
MAX_IMAGE_BYTES = 0x140000
_IMAGE_MAGIC = 0xE9  # primer byte de toda imagen de aplicación de ESP-IDF
_CHIP_ID_ESP32 = 0x0000  # ESP32 clásico (ESP32-S2/S3/C3 usan otros valores)
_MARKER = re.compile(rb"ATINA-FW:([0-9A-Za-z.+-]{1,32});")


def firmware_version(image: bytes) -> str:
    """Devuelve la versión de una imagen válida o rechaza el archivo con un motivo claro."""
    if len(image) > MAX_IMAGE_BYTES:
        raise BusinessRuleError(
            f"El archivo supera el tamaño máximo de una ranura OTA ({MAX_IMAGE_BYTES} bytes).",
            code="firmware_muy_grande",
        )
    if len(image) < 24 or image[0] != _IMAGE_MAGIC:
        raise BusinessRuleError(
            "El archivo no es una imagen de aplicación para ESP32 (use el firmware.bin generado por PlatformIO).",
            code="firmware_invalido",
        )
    if int.from_bytes(image[12:14], "little") != _CHIP_ID_ESP32:
        raise BusinessRuleError(
            "La imagen fue compilada para otro modelo de chip, no para ESP32.", code="firmware_chip"
        )
    versions = {m.group(1).decode() for m in _MARKER.finditer(image)}
    if len(versions) != 1:
        raise BusinessRuleError(
            "No se encontró la versión del firmware de la estación ATINA en el archivo.", code="firmware_sin_version"
        )
    return versions.pop()


def check_schedule(scheduled_at: datetime | None, *, now: datetime, has_release: bool) -> None:
    """Valida la fecha de una actualización programada (None = instalar en la próxima consulta)."""
    if scheduled_at is None:
        return
    if not has_release:
        raise BusinessRuleError(
            "Para programar una actualización elija la versión a instalar.", code="programacion_sin_version"
        )
    if scheduled_at.tzinfo is None:
        raise BusinessRuleError("La fecha programada debe indicar la zona horaria.", code="fecha_sin_zona")
    if scheduled_at < now + MIN_SCHEDULE_LEAD:
        raise BusinessRuleError(
            "La fecha programada debe ser al menos 5 minutos posterior a la hora actual.", code="programacion_pasada"
        )
    if scheduled_at > now + MAX_SCHEDULE_AHEAD:
        raise BusinessRuleError(
            "La actualización se puede programar como máximo con 90 días de anticipación.",
            code="programacion_muy_lejana",
        )


def update_state(  # noqa: PLR0911 - un retorno por estado
    *,
    target: str | None,
    running: str | None,
    scheduled_at: datetime | None,
    download_started_at: datetime | None,
    now: datetime,
) -> UpdateState:
    """Estado de la actualización por Wi-Fi de una estación (la única regla; la usan la API y el WebSocket).

    - en_espera: asignada; la estación la descarga en su próxima consulta.
    - actualizando: la estación descargó la imagen y todavía no informó la versión nueva.
    - reintentando: pasó UPDATE_TIMEOUT sin confirmación (falló la descarga, el MD5 o el arranque).
    - actualizada: la estación ya ejecuta la versión asignada.
    """
    if target is None:
        return "sin_asignar"
    if target == running:
        return "actualizada"
    if scheduled_at is not None and now < scheduled_at:
        return "programada"
    if download_started_at is not None:
        return "actualizando" if now - download_started_at < UPDATE_TIMEOUT else "reintentando"
    return "en_espera"
