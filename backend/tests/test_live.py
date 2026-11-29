"""Avisos en tiempo real (WebSocket) del estado de estaciones, sensores y mediciones."""

import pytest
from starlette.websockets import WebSocketDisconnect

from app.business.services.live_service import StationState, changed_topics
from app.presentation.api import live
from tests.test_iot import BATCH, batch, headers, reading, station  # noqa: F401

WS = "/api/v1/ws/estaciones"


def state(devices=((1, "activo", "al_dia"),), sensors=((1, "activo"),), last=0):
    return StationState(frozenset(devices), frozenset(sensors), last)


def test_changed_topics_only_lists_what_changed():
    base = state()
    assert changed_topics(base, state()) == []
    assert changed_topics(base, state(devices=((1, "activo", "desactualizado"),))) == ["dispositivos"]
    assert changed_topics(base, state(sensors=((1, "mantenimiento"),))) == ["sensores"]
    assert changed_topics(base, state(last=5)) == ["mediciones"]


def test_rejects_without_session_or_permission(client, make_client, factory):
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(WS):
        pass
    assert closed.value.code == live.POLICY_VIOLATION
    no_station_access = factory.client_for(make_client(), "sin-permiso", [])
    with pytest.raises(WebSocketDisconnect), no_station_access.websocket_connect(WS):
        pass


def test_new_measurement_is_announced(admin_client, client, station, monkeypatch):  # noqa: F811
    monkeypatch.setattr(live, "CHECK_SECONDS", 0.05)
    with admin_client.websocket_connect(WS) as ws:
        client.post(BATCH, json=batch(reading("temp", 10, "C")), headers=headers(station))
        message = ws.receive_json()
    assert message["tipo"] == "cambio"
    assert "mediciones" in message["temas"]
    assert "dispositivos" in message["temas"]  # pasó de «sin comunicación» a «al día»


def test_rejects_pages_from_another_origin(admin_client):
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        admin_client.websocket_connect(WS, headers={"origin": "http://sitio-ajeno.example"}),
    ):
        pass
    assert closed.value.code == live.POLICY_VIOLATION
    # Desde el propio sistema (mismo equipo, aunque cambie el puerto) sí se acepta.
    with admin_client.websocket_connect(WS, headers={"origin": "https://testserver:8443"}):
        pass


def test_closing_the_session_closes_the_websocket(admin_client, monkeypatch):
    monkeypatch.setattr(live, "CHECK_SECONDS", 0.05)
    monkeypatch.setattr(live, "REVALIDATE_SECONDS", 0.1)
    with admin_client.websocket_connect(WS) as ws:
        assert admin_client.post("/api/v1/auth/logout").status_code == 200
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                ws.receive_json()
    assert closed.value.code == live.POLICY_VIOLATION
