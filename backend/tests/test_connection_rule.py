"""Regla única de conexión: todos los módulos deben ver igual a una estación que dejó de comunicarse."""

from datetime import UTC, datetime, timedelta

from app.business.rules.connection import connection_state, reconnect_attempt, stale_after
from app.core.clock import utcnow
from app.data.models.iot import Device
from tests.test_iot import BATCH, batch, headers, reading, station  # noqa: F401

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


def test_rule_waits_three_reconnection_attempts_of_15_seconds():
    # Intervalo + 10 s de margen + 3 intentos de 15 s.
    assert stale_after(30) == timedelta(seconds=85)
    assert stale_after(5) == timedelta(seconds=60)
    assert stale_after(3600) == timedelta(minutes=30)  # nunca más que DEVICE_STALE_MINUTES
    assert stale_after(None) == timedelta(minutes=30)
    assert connection_state(None, 30, NOW) == "sin_comunicacion"
    ago = lambda s: NOW - timedelta(seconds=s)  # noqa: E731
    assert connection_state(ago(40), 30, NOW) == "al_dia"
    assert [reconnect_attempt(ago(s), 30, NOW) for s in (41, 55, 56, 70, 71, 85)] == [1, 1, 2, 2, 3, 3]
    assert connection_state(ago(60), 30, NOW) == "reconectando"
    assert connection_state(ago(86), 30, NOW) == "desactualizado"
    assert reconnect_attempt(ago(86), 30, NOW) is None


def test_every_module_detects_the_lost_connection(admin_client, client, station, db):  # noqa: F811
    client.post(BATCH, json=batch(reading("temp", 10, "C")), headers=headers(station))
    device = db.get(Device, station["device"]["id"])
    device.sample_interval_s = 30
    device.last_seen_at = utcnow() - timedelta(minutes=3)  # antes, ningún módulo salvo monitoreo lo notaba
    db.commit()

    summary = admin_client.get("/api/v1/dashboard/summary").json()
    assert next(d for d in summary["devices"] if d["id"] == device.id)["is_stale"] is True
    live = admin_client.get("/api/v1/dashboard/live", params={"device_id": device.id, "minutes": 15}).json()
    assert live["device"]["is_stale"] is True
    lost = admin_client.get("/api/v1/devices", params={"connection": "desactualizado"}).json()
    assert [d["code"] for d in lost] == ["esp32-01"]
    overview = admin_client.get("/api/v1/fog-collectors/overview").json()
    assert all(s["is_stale"] for fc in overview for s in fc["stations"])

    client.post(BATCH, json=batch(reading("temp", 11, "C")), headers=headers(station))
    summary = admin_client.get("/api/v1/dashboard/summary").json()
    assert next(d for d in summary["devices"] if d["id"] == device.id)["is_stale"] is False
