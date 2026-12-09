"""Estado de estaciones, sensores y mediciones para los avisos en tiempo real (WebSocket).

El WebSocket solo avisa *qué* cambió; los datos se siguen pidiendo por la API REST con sus permisos.
El estado se compara cada pocos segundos (y no solo cuando llega un evento) porque la pérdida de
conexión de una estación ocurre sin ningún evento: es el paso del tiempo sin mediciones.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.business.rules.connection import connection_state, reconnect_attempt
from app.business.services.auth_service import AuthService
from app.business.services.firmware_service import FirmwareService
from app.core.clock import utcnow
from app.core.errors import UnauthorizedError
from app.core.permissions import Permission
from app.data.repositories.iot import DeviceRepository, SensorReadingRepository, SensorRepository

TOPIC_DEVICES = "dispositivos"
TOPIC_SENSORS = "sensores"
TOPIC_READINGS = "mediciones"
# Quien puede ver estaciones o mediciones en alguna pantalla puede recibir los avisos.
WATCH_PERMISSIONS = (Permission.DASHBOARD_READ, Permission.INFRASTRUCTURE_READ, Permission.MEASUREMENTS_READ)


@dataclass(frozen=True)
class StationState:
    # (id, estado, conexión, intento de reconexión, estado de la actualización de firmware)
    devices: frozenset[tuple[int, str, str, int | None, str]]
    sensors: frozenset[tuple[int, str]]  # (id, estado)
    last_reading_id: int


def changed_topics(before: StationState, after: StationState) -> list[str]:
    topics = []
    if before.devices != after.devices:
        topics.append(TOPIC_DEVICES)
    if before.sensors != after.sensors:
        topics.append(TOPIC_SENSORS)
    if before.last_reading_id != after.last_reading_id:
        topics.append(TOPIC_READINGS)
    return topics


class LiveStateService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def snapshot(self) -> StationState:
        now = utcnow()
        devices = DeviceRepository(self.session).list(limit=10_000)
        sensors = SensorRepository(self.session).list(limit=50_000)
        return StationState(
            devices=frozenset(
                (
                    d.id,
                    d.status,
                    connection_state(d.last_seen_at, d.sample_interval_s, now),
                    reconnect_attempt(d.last_seen_at, d.sample_interval_s, now),
                    FirmwareService.state(d),
                )
                for d in devices
            ),
            sensors=frozenset((s.id, s.status) for s in sensors),
            last_reading_id=SensorReadingRepository(self.session).max_id(),
        )

    def can_watch(self, token: str | None) -> bool:
        """Sesión válida, sin contraseña temporal pendiente y con permiso de ver estaciones o mediciones."""
        if not token:
            return False
        try:
            _, user = AuthService(self.session).authenticate(token)
        except UnauthorizedError:
            return False
        return not user.must_change_password and any(p.value in user.permission_codes for p in WATCH_PERMISSIONS)
