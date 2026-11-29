"""Incidencias automáticas: el sistema abre reportes de incidencia por sí mismo.

Causas detectadas:
- `sin_comunicacion`: una estación activa quedó sin conexión: no se comunicó en su intervalo de envío ni en
  los 3 intentos de reconexión de 15 s (regla única de `rules/connection.py`). Se revisa cada 15 s y el
  reporte (prioridad alta, con alarma) lleva todos los datos de la estación. Una estación que nunca se
  comunicó se reporta recién pasadas `auto_incident_offline_hours` desde su registro (recién instalada).
- `lecturas_anomalas`: un sensor activo acumula `auto_incident_anomaly_threshold` lecturas rechazadas
  (fuera de rango, unidad inválida o inválidas) en las últimas `auto_incident_anomaly_window_hours`.

El reporte sigue el flujo normal (mantenimiento acepta, inicia y finaliza). No se duplica mientras
exista uno de la misma causa sin finalizar, ni durante la ventana de la causa tras finalizarlo.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.business.rules.connection import RECONNECT_ATTEMPTS, RECONNECT_INTERVAL_SECONDS, connection_state
from app.business.services.audit_service import AuditService
from app.business.services.context import RequestContext
from app.business.services.device_service import DeviceService
from app.business.services.notification_service import NotificationService
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.permissions import Permission
from app.data.models.incidents import IncidentReport
from app.data.models.iot import Device
from app.data.repositories.incidents import IncidentReportRepository
from app.data.repositories.iot import DeviceRepository, SensorReadingRepository, SensorRepository
from app.data.repositories.security import UserRepository

SYSTEM = RequestContext(user=None)


class AutoIncidentService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.settings = get_settings()
        self.reports = IncidentReportRepository(session)
        self.devices = DeviceRepository(session)
        self.readings = SensorReadingRepository(session)
        self.users = UserRepository(session)
        self.notifications = NotificationService(session)
        self.audit = AuditService(session)

    def run(self) -> list[IncidentReport]:
        """Revisa estaciones y sensores; devuelve los reportes abiertos en esta pasada."""
        # Si varios procesos de la API revisan a la vez, solo uno abre reportes.
        self.reports.lock_auto_detection()
        now = utcnow()
        created = self._offline(now) + self._anomalies(now)
        self.session.commit()
        return created

    def run_offline(self) -> list[IncidentReport]:
        """Solo estaciones sin conexión (revisión rápida, cada 15 s)."""
        self.reports.lock_auto_detection()
        created = self._offline(utcnow())
        self.session.commit()
        return created

    def _offline(self, now: datetime) -> list[IncidentReport]:
        window = timedelta(hours=self.settings.auto_incident_offline_hours)
        created = []
        for device in self.devices.list(limit=10_000, status="activo"):
            if device.last_seen_at is None:
                if device.created_at > now - window:
                    continue  # recién registrada: todavía se está instalando
            elif connection_state(device.last_seen_at, device.sample_interval_s, now) != "desactualizado":
                continue
            # No se repite si hay un reporte abierto, o uno finalizado después de su última comunicación y
            # hace menos de la ventana: si volvió y se cayó de nuevo, o sigue caída tras la ventana, se reabre.
            handled_since = max(filter(None, (device.last_seen_at, now - window)))
            if self.reports.has_pending_auto(
                device_id=device.id, cause="sin_comunicacion", sensor_id=None, finished_since=handled_since
            ):
                continue
            created.append(
                self._open(
                    device,
                    cause="sin_comunicacion",
                    sensor_id=None,
                    priority="alta",
                    title=f"Estación {device.code} sin conexión",
                    description=self._station_details(device),
                )
            )
        return created

    def _station_details(self, device: Device) -> str:
        """Descripción con todos los datos de la estación, para atenderla sin buscar en otras pantallas."""
        last = self._local(device.last_seen_at) if device.last_seen_at else "nunca"
        location = DeviceService(self.session).current_location(device.id)
        lines = [
            f"La estación «{device.name}» ({device.code}) perdió la conexión con el servidor: no se comunicó en "
            f"su intervalo de envío ni en {RECONNECT_ATTEMPTS} intentos de reconexión de "
            f"{RECONNECT_INTERVAL_SECONDS} s.",
            "",
            f"Última conexión: {last}",
            f"Intervalo de envío: cada {device.sample_interval_s} s",
            f"Atrapanieblas: {device.fog_collector.name} ({device.fog_collector.code})"
            if device.fog_collector
            else "Atrapanieblas: sin asignar",
            f"Ubicación: {location.location.name}" if location and location.location else "Ubicación: sin registrar",
            f"Firmware: {device.firmware_version or 'desconocido'}"
            + (f" (asignado {device.target_firmware.version})" if device.target_firmware else ""),
        ]
        latest = {r.sensor_id: r for r in self.readings.latest_valid_per_sensor(device.id)}
        sensors = SensorRepository(self.session).list_by_device(device.id)
        if sensors:
            lines += ["", "Sensores y última lectura válida:"]
            for sensor in sensors:
                reading = latest.get(sensor.id)
                value = (
                    f"{reading.value:g} {reading.unit} ({self._local(reading.measured_at)})"
                    if reading
                    else "sin lecturas"
                )
                lines.append(f"- {sensor.code} · {sensor.sensor_type.name} · {sensor.status}: {value}")
        lines += ["", "Revise la alimentación, la conexión Wi-Fi y el estado del ESP32 (comando `sensores` por USB)."]
        return "\n".join(lines)

    def _anomalies(self, now: datetime) -> list[IncidentReport]:
        hours = self.settings.auto_incident_anomaly_window_hours
        since = now - timedelta(hours=hours)
        created = []
        for sensor, count in self.readings.anomalous_sensors(
            since=since, threshold=self.settings.auto_incident_anomaly_threshold
        ):
            if self.reports.has_pending_auto(
                device_id=sensor.device_id, cause="lecturas_anomalas", sensor_id=sensor.id, finished_since=since
            ):
                continue
            device = sensor.device
            created.append(
                self._open(
                    device,
                    cause="lecturas_anomalas",
                    sensor_id=sensor.id,
                    priority="media",
                    title=f"Lecturas anómalas en el sensor {sensor.code} ({device.code})",
                    description=(
                        f"El sensor {sensor.code} de la estación «{device.name}» registró {count} lecturas "
                        f"rechazadas (fuera de rango o inválidas) en las últimas {hours} h. "
                        "Revise la conexión, la calibración o el estado del sensor."
                    ),
                )
            )
        return created

    def _open(
        self, device: Device, *, cause: str, sensor_id: int | None, priority: str, title: str, description: str
    ) -> IncidentReport:
        report = self.reports.add(
            IncidentReport(
                source="sistema",
                auto_cause=cause,
                reported_by_id=None,
                title=title,
                description=description,
                priority=priority,
                location_reference=device.fog_collector.name if device.fog_collector else None,
                device_id=device.id,
                sensor_id=sensor_id,
            )
        )
        recipients = [
            u.id
            for code in (Permission.INCIDENTS_ATTEND, Permission.INCIDENTS_SUPERVISE)
            for u in self.users.active_with_permission(code)
        ]
        self.notifications.notify(
            recipients,
            "Incidencia detectada por el sistema",
            f"{title} (prioridad {priority}).",
            incident_report_id=report.id,
        )
        self.audit.record(
            SYSTEM,
            "incidencia.reportar_automatica",
            entity_type="incident_report",
            entity_id=report.id,
            details={"causa": cause, "device_id": device.id, "sensor_id": sensor_id},
        )
        return report

    def _local(self, moment: datetime) -> str:
        return moment.astimezone(ZoneInfo(self.settings.local_timezone)).strftime("%d/%m/%Y %H:%M")
