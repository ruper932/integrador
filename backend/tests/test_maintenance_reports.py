"""Informes de mantenimiento: el personal los envía al director; el administrador también los ve."""

from datetime import UTC, datetime, timedelta

import pytest

REPORTS = "/api/v1/maintenance-reports"
PREVIEW = f"{REPORTS}/preview"


@pytest.fixture
def devices(admin_client):
    fog = admin_client.post("/api/v1/fog-collectors", json={"code": "AN-08", "name": "Atrapanieblas 8"}).json()
    return [
        admin_client.post(
            "/api/v1/devices", json={"code": f"esp32-0{n}", "name": f"Estación {n}", "fog_collector_id": fog["id"]}
        ).json()["device"]["id"]
        for n in (7, 8)
    ]


@pytest.fixture
def people(make_client, factory):
    return {
        "tecnico": factory.client_for(make_client(), "tecnico", ["mantenimiento"]),
        "otro_tecnico": factory.client_for(make_client(), "otrotec", ["mantenimiento"]),
        "director": factory.client_for(make_client(), "directora", ["director"]),
        "docente": factory.client_for(make_client(), "profesor", ["docente"]),
    }


def register(client, device_id, *, days_ago=1, kind="limpieza", final="operativo"):
    response = client.post(
        "/api/v1/maintenance",
        json={
            "device_id": device_id,
            "performed_at": (datetime.now(UTC) - timedelta(days=days_ago)).isoformat(),
            "maintenance_type": kind,
            "description": "Trabajo de prueba en la estación",
            "final_status": final,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def week(**extra):
    today = datetime.now(UTC).date()
    return {
        "date_from": (today - timedelta(days=7)).isoformat(),
        "date_to": (today - timedelta(days=1)).isoformat(),
        **extra,
    }


def content(**extra):
    return {"title": "Informe semanal de campo", "observations": "Semana sin novedades graves.", **extra}


def test_technician_sends_report_and_director_and_admin_are_notified(people, admin_client, devices):
    tecnico = people["tecnico"]
    mine = register(tecnico, devices[0], days_ago=2)
    register(tecnico, devices[0], days_ago=40)  # fuera del periodo
    register(people["otro_tecnico"], devices[0], days_ago=2)  # de otra persona

    body = {**week(), **content(findings="Malla rota en el borde", recommendations="Comprar dos DHT22")}
    response = tecnico.post(REPORTS, json=body)
    assert response.status_code == 201, response.text
    report = response.json()
    assert report["records_count"] == 1
    assert report["title"] == "Informe semanal de campo"
    assert report["findings"] == "Malla rota en el borde"
    assert report["pending_work"] is None

    for client in (people["director"], admin_client):
        notes = client.get("/api/v1/notifications").json()["items"]
        note = next(n for n in notes if n["maintenance_report_id"] == report["id"])
        assert "Informe semanal de campo" in note["title"]
        assert "recomendaciones" in note["message"]
        detail = client.get(f"{REPORTS}/{report['id']}").json()
        assert [r["id"] for r in detail["records"]] == [mine["id"]]
        pdf = client.get(f"{REPORTS}/{report['id']}/pdf")
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF")

    # El informe queda fijo: un mantenimiento registrado después no se agrega.
    register(tecnico, devices[0], days_ago=3)
    assert len(people["director"].get(f"{REPORTS}/{report['id']}").json()["records"]) == 1


def test_filters_and_chosen_records(people, devices):
    tecnico = people["tecnico"]
    a = register(tecnico, devices[0], days_ago=2, kind="limpieza")
    b = register(tecnico, devices[0], days_ago=3, kind="calibracion", final="operativo_con_observaciones")
    c = register(tecnico, devices[1], days_ago=2, kind="limpieza")

    preview = tecnico.get(PREVIEW, params=week(device_id=devices[0])).json()
    assert [i["record"]["id"] for i in preview["items"]] == [b["id"], a["id"]]  # del más antiguo al último
    assert preview["min_date"] < preview["max_date"]
    only_type = tecnico.get(PREVIEW, params=week(maintenance_type="limpieza")).json()
    assert {i["record"]["id"] for i in only_type["items"]} == {a["id"], c["id"]}

    # Elige solo algunos de los filtrados; uno fuera de los filtros se rechaza.
    sent = tecnico.post(REPORTS, json={**week(device_id=devices[0]), **content(), "record_ids": [a["id"]]}).json()
    assert sent["records_count"] == 1
    assert sent["filters"] == {"Dispositivo": "esp32-07 — Estación 7"}
    outside = tecnico.post(REPORTS, json={**week(device_id=devices[0]), **content(), "record_ids": [c["id"]]})
    assert outside.json()["error"]["code"] == "mantenimiento_fuera_de_filtro"

    # La vista previa avisa lo que ya se informó.
    again = tecnico.get(PREVIEW, params=week(device_id=devices[0])).json()
    assert next(i for i in again["items"] if i["record"]["id"] == a["id"])["reported_in"] == [sent["id"]]


def test_list_filters_and_visibility(people, devices):
    register(people["tecnico"], devices[0])
    register(people["otro_tecnico"], devices[1])
    one = people["tecnico"].post(REPORTS, json={**week(), **content(title="Cambio de mallas")}).json()
    people["otro_tecnico"].post(REPORTS, json={**week(), **content(title="Calibración general")})

    director = people["director"]
    assert director.get(REPORTS).json()["total"] == 2
    assert [r["id"] for r in director.get(REPORTS, params={"q": "mallas"}).json()["items"]] == [one["id"]]
    assert director.get(REPORTS, params={"author_id": one["author_id"]}).json()["total"] == 1
    old = (datetime.now(UTC) - timedelta(days=60)).date().isoformat()
    assert director.get(REPORTS, params={"period_to": old}).json()["total"] == 0
    inverted = director.get(REPORTS, params={"period_from": week()["date_to"], "period_to": week()["date_from"]})
    assert inverted.json()["error"]["code"] == "rango_invalido"

    # Un técnico ve solo los suyos, aunque pida los de otro.
    tecnico = people["tecnico"]
    other_id = people["otro_tecnico"].get("/api/v1/auth/me").json()["id"]
    assert tecnico.get(REPORTS, params={"author_id": other_id}).json()["total"] == 1
    assert tecnico.get(REPORTS).json()["items"][0]["id"] == one["id"]
    assert people["otro_tecnico"].get(f"{REPORTS}/{one['id']}").status_code == 404


def test_permissions(people, devices):
    assert people["docente"].get(REPORTS).status_code == 403
    assert people["docente"].post(REPORTS, json={**week(), **content()}).status_code == 403
    assert people["director"].post(REPORTS, json={**week(), **content()}).status_code == 403
    assert people["director"].get(PREVIEW, params=week()).status_code == 403


def test_period_and_content_validations(people, devices):
    tecnico = people["tecnico"]
    empty = tecnico.post(REPORTS, json={**week(), **content()})
    assert empty.json()["error"]["code"] == "sin_mantenimientos"

    register(tecnico, devices[0])
    today = datetime.now(UTC).date()
    cases = {
        "fecha_futura": {"date_from": today.isoformat(), "date_to": (today + timedelta(days=2)).isoformat()},
        "rango_invalido": {"date_from": week()["date_to"], "date_to": week()["date_from"]},
        "periodo_muy_antiguo": {
            "date_from": (today - timedelta(days=400)).isoformat(),
            "date_to": (today - timedelta(days=1)).isoformat(),
        },
    }
    for code, period in cases.items():
        assert tecnico.post(REPORTS, json={**period, **content()}).json()["error"]["code"] == code
        assert tecnico.get(PREVIEW, params=period).json()["error"]["code"] == code
    assert tecnico.post(REPORTS, json={**week(), **content(observations="corta")}).status_code == 422
    assert tecnico.post(REPORTS, json={**week(), **content(title="Inf")}).status_code == 422
    assert tecnico.post(REPORTS, json={**week(), **content(findings="x" * 4001)}).status_code == 422
