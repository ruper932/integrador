"""Regla única de conexión de las estaciones, usada por todos los módulos.

Una estación envía sus lecturas en cada muestreo (cada `sample_interval_s`, que fija el sistema):

- **al_dia**: llegó a tiempo (dentro de su intervalo más un margen de 10 s por el envío).
- **reconectando**: se atrasó; el sistema la espera en 3 intentos de reconexión de 15 s cada uno
  (`reconnect_attempt` dice en cuál va). El ESP32, por su parte, reintenta el Wi-Fi con el mismo ritmo.
- **desactualizado**: pasaron los 3 intentos sin comunicación: se considera **sin conexión** y se abre
  automáticamente una incidencia de prioridad alta (AutoIncidentService).
- **sin_comunicacion**: nunca se comunicó.

`DEVICE_STALE_MINUTES` es el tope para una estación sin intervalo conocido.
"""

import math
from datetime import datetime, timedelta

from app.core.config import get_settings

GRACE_SECONDS = 10
RECONNECT_ATTEMPTS = 3
RECONNECT_INTERVAL_SECONDS = 15

CONNECTION_LABELS = {
    "al_dia": "Al día",
    "reconectando": "Reconectando",
    "desactualizado": "Sin conexión",
    "sin_comunicacion": "Nunca se comunicó",
}


def _expected(sample_interval_s: int) -> timedelta:
    return timedelta(seconds=sample_interval_s + GRACE_SECONDS)


def stale_after(sample_interval_s: int | None) -> timedelta:
    """Tiempo sin comunicación tras el cual la estación queda sin conexión."""
    limit = timedelta(minutes=get_settings().device_stale_minutes)
    if not sample_interval_s:
        return limit
    reconnecting = timedelta(seconds=RECONNECT_ATTEMPTS * RECONNECT_INTERVAL_SECONDS)
    return min(limit, _expected(sample_interval_s) + reconnecting)


def is_stale(last_seen_at: datetime | None, sample_interval_s: int | None, now: datetime) -> bool:
    return last_seen_at is None or now - last_seen_at > stale_after(sample_interval_s)


def reconnect_attempt(last_seen_at: datetime | None, sample_interval_s: int | None, now: datetime) -> int | None:
    """Intento de reconexión en curso (1 a 3) mientras la estación está atrasada; None en otro caso."""
    if last_seen_at is None or not sample_interval_s or is_stale(last_seen_at, sample_interval_s, now):
        return None
    late = (now - last_seen_at - _expected(sample_interval_s)).total_seconds()
    if late <= 0:
        return None
    return min(RECONNECT_ATTEMPTS, math.ceil(late / RECONNECT_INTERVAL_SECONDS))


def connection_state(last_seen_at: datetime | None, sample_interval_s: int | None, now: datetime) -> str:
    if last_seen_at is None:
        return "sin_comunicacion"
    if is_stale(last_seen_at, sample_interval_s, now):
        return "desactualizado"
    if reconnect_attempt(last_seen_at, sample_interval_s, now) is not None:
        return "reconectando"
    return "al_dia"
