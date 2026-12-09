"""Historial de predicciones: registro sin duplicados, sin datos futuros, permisos y real vs. estimado."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import joblib
import pytest
from sqlalchemy import select

from app.business.ml.features import FEATURES
from app.business.ml.prediction_service import PredictionHistoryService
from app.data.models.security import AuditLog
from tests.test_iot import BATCH, batch, headers, reading, sensor_type_id, station  # noqa: F401
from tests.test_ml_provisional import artifact  # noqa: F401

URL = "/api/v1/predictions"
TZ = ZoneInfo("America/La_Paz")


def feed(admin_client, client, station, days=9):  # noqa: F811
    """Lecturas horarias de los últimos `days` días (como la estación con BME280): 1 L por hora de volumen."""
    admin_client.post(
        "/api/v1/sensors",
        json={
            "device_id": station["device"]["id"],
            "sensor_type_id": sensor_type_id(admin_client, "presion_atmosferica"),
            "code": "pres",
        },
    )
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    readings = []
    for hour in range(1, days * 24):
        at = now - timedelta(hours=hour)
        readings += [
            reading("temp", 10, "C", at),
            reading("hum", 92, "%", at),
            reading("pres", 690, "hPa", at),
            reading("vol", 1.0, "L", at),
        ]
    for i in range(0, len(readings), 500):
        assert client.post(BATCH, json=batch(*readings[i : i + 500]), headers=headers(station)).status_code == 200


def test_today_prediction_is_saved_once_with_its_data(admin_client, client, station, artifact, db):  # noqa: F811
    feed(admin_client, client, station)
    first = admin_client.post(URL, json={})
    assert first.status_code == 201, first.text
    [p] = first.json()
    assert (p["status"], p["origin"], p["model_version"], p["result_liters"]) == (
        "generada",
        "solicitada",
        "sim-test",
        20.0,
    )
    assert p["variables"]["volumen_dia"] == 24.0 and p["day_complete"] is False and p["error_liters"] is None
    # Pedirla de nuevo no la duplica ni la reescribe.
    assert admin_client.post(URL, json={}).json()[0]["id"] == p["id"]
    assert admin_client.get(URL).json()["total"] == 1
    assert db.scalars(select(AuditLog).where(AuditLog.action == "prediccion.generar")).first() is not None


def test_past_day_uses_only_data_until_its_base_day_and_compares(admin_client, client, station, artifact, db):  # noqa: F811
    feed(admin_client, client, station)
    target = datetime.now(TZ).date() - timedelta(days=2)
    [p] = admin_client.post(URL, json={"target_date": target.isoformat()}).json()
    assert p["origin"] == "retrospectiva" and p["base_date"] == (target - timedelta(days=1)).isoformat()
    assert p["actual_liters"] == 24.0 and p["error_liters"] == -4.0  # 20 estimado − 24 real
    comparison = admin_client.get(f"{URL}/comparison").json()
    assert comparison["summary"]["days_compared"] == 1
    assert comparison["summary"]["mae_liters"] == 4.0 and comparison["summary"]["bias_liters"] == -4.0
    future = admin_client.post(URL, json={"target_date": (datetime.now(TZ).date() + timedelta(days=1)).isoformat()})
    assert future.json()["error"]["code"] == "fecha_futura"
    too_old = admin_client.post(URL, json={"target_date": "1990-01-01"})
    assert too_old.json()["error"]["code"] == "fecha_muy_antigua"


@pytest.fixture
def climate_artifact(artifact):  # noqa: F811
    """El modelo de prueba con la climatología de Titicachi: 1 por variable y día del año (5 L de volumen)."""
    content = joblib.load(artifact)
    content["climatologia"] = {
        day: {f: (5.0 if f.startswith("volumen") else 1.0) for f in FEATURES} for day in range(1, 367)
    }
    joblib.dump(content, artifact)
    return artifact


def test_without_climatology_a_station_without_history_is_insufficient(db, client, station, artifact):  # noqa: F811
    [p] = PredictionHistoryService(db).record(None, origin="automatica")
    assert p.status == "datos_insuficientes" and p.filled == []


def test_missing_variables_are_filled_with_the_climatology(admin_client, db, client, station, climate_artifact):  # noqa: F811
    # Sin lecturas: todo lo que el modelo necesita sale de la climatología y queda registrado.
    estimate = admin_client.get("/api/v1/ml/provisional").json()["estaciones"][0]
    assert estimate["estado"] == "generada" and "volumen_dia" in estimate["completadas"]
    assert estimate["variables"]["volumen_dia"] == 5.0  # volumen del dataset, sin escalar a la malla de la estación
    [p] = admin_client.post(URL, json={}).json()
    assert p["status"] == "generada" and "humedad_media" in p["filled"]
    # Lo que la estación sí midió no se reemplaza.
    feed(admin_client, client, station, days=2)
    target = datetime.now(TZ).date() - timedelta(days=1)
    [past] = admin_client.post(URL, json={"target_date": target.isoformat()}).json()
    assert past["variables"]["humedad_media"] == 92.0 and "humedad_media" not in past["filled"]


def test_prediction_report_compares_estimated_and_actual(admin_client, client, station, artifact):  # noqa: F811
    feed(admin_client, client, station)
    target = datetime.now(TZ).date() - timedelta(days=2)
    admin_client.post(URL, json={"target_date": target.isoformat()})
    charts = admin_client.get("/api/v1/reports/charts", params={"report": "predicciones"}).json()
    summary = dict((s["label"], s["value"]) for s in charts["summary"])
    assert summary["Días comparados con el real"] == "1" and summary["Error medio absoluto"] == "4 L"
    assert charts["charts"][0]["title"] == "Volumen estimado y real por día"
    for fmt in ("csv", "xlsx", "pdf"):
        response = admin_client.get("/api/v1/reports/export", params={"report": "predicciones", "format": fmt})
        assert response.status_code == 200, response.text
    csv = admin_client.get("/api/v1/reports/export", params={"report": "predicciones", "format": "csv"}).text
    assert "Estimado (L)" in csv and "20" in csv and "24" in csv


def test_permissions(make_client, factory, artifact):  # noqa: F811
    teacher = factory.client_for(make_client(), "doc-pred", ["docente"])
    assert teacher.get(URL).status_code == 200  # el docente consulta predicciones (AGENTS.md)
    assert teacher.post(URL, json={}).status_code == 403
    maintenance = factory.client_for(make_client(), "mant-pred", ["mantenimiento"])
    assert maintenance.get(URL).status_code == 403
    assert make_client().get(URL).status_code == 401


def test_recalculate_updates_a_prediction_made_without_readings(admin_client, db, client, station, climate_artifact):  # noqa: F811
    target = datetime.now(TZ).date() - timedelta(days=1)
    service = PredictionHistoryService(db)
    [before] = service.record(None, origin="automatica", target_date=target)
    assert "humedad_media" in before.filled  # la estación todavía no había enviado nada
    # Llegan las lecturas atrasadas: sin recalcular, la predicción guardada no cambia.
    feed(admin_client, client, station, days=3)
    [same] = service.record(None, origin="automatica", target_date=target)
    assert same.id == before.id and "humedad_media" in same.filled
    [after] = service.record(None, origin="automatica", target_date=target, recalculate=True)
    assert after.id == before.id and after.origin == "retrospectiva"
    assert after.variables["humedad_media"] == 92.0 and "humedad_media" not in after.filled
    assert db.scalars(select(AuditLog).where(AuditLog.action == "prediccion.recalcular")).first() is not None


def test_weekly_outlook_sums_last_week_and_forecasts_the_next(admin_client, client, station, climate_artifact):  # noqa: F811
    empty = admin_client.get("/api/v1/ml/outlook").json()
    assert empty["estaciones"] == [] and empty["semana_pasada"]["total_litros"] is None  # sin volumen, no cuenta
    feed(admin_client, client, station)
    outlook = admin_client.get("/api/v1/ml/outlook").json()
    assert outlook["estaciones"] == [station["device"]["code"]]
    past, following = outlook["semana_pasada"], outlook["proxima_semana"]
    assert past["dias_con_datos"] == 7 and past["total_litros"] == 168.0  # 24 L por día completo
    assert [d["metodo"] for d in following["dias"]] == ["modelo"] + ["climatologia"] * 6
    assert following["dias"][0]["litros"] == 20.0  # la estimación del modelo para hoy
    assert 0.5 <= following["ajuste_climatologia"] <= 1.5 and following["total_litros"] > 20.0
    assert client.get("/api/v1/ml/outlook").status_code == 401
