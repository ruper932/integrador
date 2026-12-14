"""Pruebas de integración entre módulos: lo que un módulo hace debe verse bien en los demás.

Cada prueba recorre un flujo completo por la API (como lo hace el frontend) y verifica también el contrato
que usan los formularios: códigos de error, campos de `details` y formato de las respuestas.
"""

from tests.factories import DEFAULT_PASSWORD

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


# --- Módulo 1: autenticación y recuperación de cuenta -------------------------------------------------------


def test_recovery_to_first_login_and_access(admin_client, make_client, factory):
    factory.user("julia", roles=["docente"])
    old = factory.login(make_client(), "julia")

    # El formulario envía `message: null` cuando el usuario no escribe nada.
    sent = make_client("10.4.4.4").post("/api/v1/auth/recovery-requests", json={"username": "julia", "message": None})
    assert sent.status_code == 202
    request = next(
        r
        for r in admin_client.get("/api/v1/admin/recovery-requests", params={"status": "pendiente"}).json()["items"]
        if r["username_requested"] == "julia"
    )
    temporary = admin_client.post(
        f"/api/v1/admin/recovery-requests/{request['id']}/approve",
        json={"identity_verified": True, "verification_note": "Carnet presentado"},
    ).json()["temporary_password"]
    assert old.get(ME).status_code == 401

    user = make_client()
    assert user.post(LOGIN, json={"username": "julia", "password": temporary}).json()["user"]["must_change_password"]
    blocked = user.get("/api/v1/dashboard/summary")
    assert blocked.json()["error"]["code"] == "cambio_contrasena_requerido"

    # Código que el formulario usa para marcar el campo «Contraseña actual».
    wrong = user.post("/api/v1/auth/change-password", json={"current_password": "x", "new_password": "ñandú-segura-7"})
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (422, "contrasena_actual_incorrecta")

    # Las letras con tilde o ñ cuentan como letras, igual que en el formulario.
    ok = user.post(
        "/api/v1/auth/change-password", json={"current_password": temporary, "new_password": "ñandú-segura-7"}
    )
    assert ok.status_code == 200
    assert user.get(ME).json()["must_change_password"] is False
    assert user.get("/api/v1/dashboard/summary").status_code == 200
    assert make_client().post(LOGIN, json={"username": "julia", "password": DEFAULT_PASSWORD}).status_code == 401


# --- Módulo 2: usuarios, roles y permisos -------------------------------------------------------------------


def _profile(ci: str, **overrides):
    data = {
        "first_names": "Rosa",
        "paternal_surname": "Condori",
        "ci_number": ci,
        "mobile_phone": "71234567",
        "birth_date": "1985-03-10",
    }
    return data | overrides


def test_role_permission_change_applies_at_once_in_other_modules(admin_client, make_client, factory):
    docente = factory.login(make_client(), factory.user("docente_inv", roles=["docente"]).username)
    assert docente.get("/api/v1/inventory/items").status_code == 403

    role = next(r for r in admin_client.get("/api/v1/roles").json() if r["name"] == "docente")
    original = [p["code"] for p in role["permissions"]]
    granted = admin_client.put(f"/api/v1/roles/{role['id']}", json={"permissions": [*original, "inventario.consultar"]})
    assert granted.status_code == 200
    # La misma sesión ve el cambio sin volver a iniciar sesión.
    assert docente.get("/api/v1/inventory/items").status_code == 200
    assert "inventario.consultar" in docente.get(ME).json()["permissions"]

    admin_client.put(f"/api/v1/roles/{role['id']}", json={"permissions": original})
    assert docente.get("/api/v1/inventory/items").status_code == 403


def test_user_form_contract_field_errors_and_conflicts(admin_client):
    role = next(r["id"] for r in admin_client.get("/api/v1/roles").json() if r["name"] == "docente")
    created = admin_client.post(
        "/api/v1/users", json={"username": "rosa.c", "role_ids": [role], "profile": _profile("7788990")}
    )
    assert created.status_code == 201
    # El nombre se normaliza en el servidor: lo que se lista es lo que se guardó.
    assert created.json()["user"]["profile"]["first_names"] == "Rosa"

    # 422 por formato: `details[].field` coincide con el nombre del campo del formulario.
    bad = admin_client.post(
        "/api/v1/users",
        json={"username": "rosa2", "role_ids": [role], "profile": _profile("7788991", mobile_phone="2244556")},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["details"][0]["field"] == "mobile_phone"
    assert "mobile phone" in bad.json()["error"]["message"]

    # Conflictos con su código, que el formulario lleva al campo.
    dup_ci = admin_client.post(
        "/api/v1/users", json={"username": "rosa3", "role_ids": [role], "profile": _profile("7788990")}
    )
    assert (dup_ci.status_code, dup_ci.json()["error"]["code"]) == (409, "ci_duplicado")
    dup_user = admin_client.post(
        "/api/v1/users", json={"username": "rosa.c", "role_ids": [role], "profile": _profile("7788992")}
    )
    assert dup_user.json()["error"]["code"] == "usuario_duplicado"
    minor = admin_client.post(
        "/api/v1/users",
        json={"username": "rosa4", "role_ids": [role], "profile": _profile("7788993", birth_date="2015-01-01")},
    )
    assert minor.json()["error"]["code"] == "menor_de_edad"


# --- Módulos 3 y 4: infraestructura, dispositivos y sensores ------------------------------------------------


def test_out_of_range_infrastructure_values_are_422_not_500(admin_client):
    # Antes desbordaban la columna NUMERIC de PostgreSQL y el servidor respondía 500.
    for url, field, value in [
        ("/api/v1/tanks", "capacity_liters", "1e12"),
        ("/api/v1/tanks", "height_cm", "1e7"),
        ("/api/v1/greenhouses", "area_m2", "1e7"),
    ]:
        response = admin_client.post(url, json={"code": "X-1", "name": "Prueba", field: value})
        assert response.status_code == 422, (url, response.text)
        assert response.json()["error"]["details"][0]["field"] == field
    long_text = admin_client.post("/api/v1/locations", json={"name": "Lugar", "description": "x" * 501})
    assert long_text.json()["error"]["details"][0]["field"] == "description"


def test_station_created_for_a_collector_appears_in_its_overview(admin_client):
    location = admin_client.post("/api/v1/locations", json={"name": "Ladera norte"}).json()
    fog = admin_client.post(
        "/api/v1/fog-collectors", json={"code": "AN-10", "name": "Norte", "location_id": location["id"]}
    ).json()
    device = admin_client.post(
        "/api/v1/devices",
        json={
            "code": "esp32-10",
            "name": "Estación norte",
            "fog_collector_id": fog["id"],
            "location_id": location["id"],
        },
    )
    assert device.status_code == 201
    assert device.json()["api_key"]

    overview = next(f for f in admin_client.get("/api/v1/fog-collectors/overview").json() if f["id"] == fog["id"])
    assert [s["code"] for s in overview["stations"]] == ["esp32-10"]
    assert overview["location"]["name"] == "Ladera norte"
    # Recién creada y sin datos: el estado de conexión lo da la regla única del servidor.
    assert overview["stations"][0]["connection"] in {"sin_comunicacion", "desactualizado"}

    # Mismo identificador: 409 con el código que el formulario lleva al campo «código».
    dup = admin_client.post("/api/v1/devices", json={"code": "esp32-10", "name": "Otra"})
    assert (dup.status_code, dup.json()["error"]["code"]) == (409, "duplicado")

    # Un sensor de volumen toma el atrapanieblas de su estación.
    types = {t["code"]: t["id"] for t in admin_client.get("/api/v1/sensor-types").json()}
    sensor = admin_client.post(
        "/api/v1/sensors",
        json={"device_id": device.json()["device"]["id"], "sensor_type_id": types["volumen_captado"], "code": "vol"},
    )
    assert sensor.status_code == 201, sensor.text
    assert sensor.json()["fog_collector_id"] == fog["id"]


# --- Módulo 5: ingesta IoT y mediciones -----------------------------------------------------------------------

from tests.test_iot import BATCH, batch, headers, reading, station  # noqa: E402, F401


def test_batch_feeds_dashboard_and_history_and_respects_sensor_status(client, admin_client, station):  # noqa: F811
    sent = client.post(
        BATCH, json=batch(reading("temp", 11.5, "C"), reading("hum", 140, "%")), headers=headers(station)
    ).json()
    assert (sent["accepted"], sent["invalid"]) == (1, 1)

    # El historial muestra ambas con su calidad; el filtro por calidad solo trae la válida.
    history = admin_client.get("/api/v1/measurements", params={"device_id": station["device"]["id"]}).json()
    assert {r["quality"] for r in history["items"]} == {"valida", "fuera_de_rango"}
    valid = admin_client.get("/api/v1/measurements", params={"quality": "valida"}).json()["items"]
    assert [r["value"] for r in valid] == [11.5]

    # El dashboard toma la última comunicación de la estación.
    summary = admin_client.get("/api/v1/dashboard/summary").json()
    item = next(d for d in summary["devices"] if d["code"] == station["device"]["code"])
    assert item["last_seen_at"] is not None

    # Un sensor puesto en mantenimiento deja de aceptar lecturas; los demás siguen.
    temp_id = station["sensors"]["temp"]["id"]
    assert admin_client.put(f"/api/v1/sensors/{temp_id}", json={"status": "mantenimiento"}).status_code == 200
    after = client.post(
        BATCH, json=batch(reading("temp", 12, "C"), reading("hum", 90, "%")), headers=headers(station)
    ).json()
    assert (after["accepted"], after["rejected"]) == (1, 1)


def test_oversized_batch_is_rejected_with_a_clear_message(client, station):  # noqa: F811
    too_many = batch(*(reading("temp", 10, "C") for _ in range(501)))
    response = client.post(BATCH, json=too_many, headers=headers(station))
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Revise «readings»: debe tener como máximo 500 elementos."


# --- Módulo 7: inventario ---------------------------------------------------------------------------------------


def _item(admin_client, code, **extra):
    category = admin_client.get("/api/v1/inventory/categories").json()[0]["id"]
    response = admin_client.post(
        "/api/v1/inventory/items",
        json={"code": code, "name": f"Repuesto {code}", "category_id": category, "unit": "unidad", **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_stock_movements_feed_alerts_and_never_overflow(admin_client):
    item = _item(admin_client, "FUS-1", initial_stock="3", min_stock="2")
    move = f"/api/v1/inventory/items/{item['id']}/movements"

    out = admin_client.post(move, json={"movement_type": "salida", "quantity": "2", "reason": "Reemplazo"})
    assert out.status_code == 201, out.text
    alerts = admin_client.get("/api/v1/inventory/alerts/low-stock").json()
    assert any(a["code"] == "FUS-1" for a in alerts)

    too_much = admin_client.post(move, json={"movement_type": "salida", "quantity": "5", "reason": "Reemplazo"})
    assert (too_much.status_code, too_much.json()["error"]["code"]) == (422, "stock_insuficiente")

    # Antes, superar NUMERIC(12,3) daba 500; ahora es una regla de negocio con su código.
    huge = {"movement_type": "entrada", "quantity": "999999999.999", "reason": "Carga masiva"}
    assert admin_client.post(move, json=huge).json()["error"]["code"] == "stock_excedido"

    # Coma decimal: el formulario la convierte; la API exige punto y lo dice por campo.
    comma = admin_client.post(move, json={"movement_type": "entrada", "quantity": "2,5", "reason": "Compra"})
    assert comma.json()["error"]["details"][0]["field"] == "quantity"

    history = admin_client.get(move).json()["items"]
    assert [m["stock_after"] for m in history][:1] == ["1.000"]


# --- Módulo 8: mantenimiento ↔ inventario ↔ estación ---------------------------------------------------------


def test_maintenance_moves_stock_and_controls_sensor_readings(client, admin_client, station):  # noqa: F811
    from datetime import UTC, datetime, timedelta

    part = _item(admin_client, "DHT-R", initial_stock="2")
    hum = station["sensors"]["hum"]
    work = {
        "device_id": station["device"]["id"],
        "sensor_id": hum["id"],
        "maintenance_type": "correctivo",
        "description": "Sensor sin respuesta: se retira para revisión",
        "final_status": "fuera_de_servicio",
        "parts": [{"item_id": part["id"], "quantity": "1"}],
    }
    now = datetime.now(UTC)

    too_old = (now - timedelta(days=400)).isoformat()
    old = admin_client.post("/api/v1/maintenance", json={**work, "performed_at": too_old})
    assert old.json()["error"]["code"] == "fecha_muy_antigua"  # el formulario lo lleva a «Fecha y hora»

    done = admin_client.post("/api/v1/maintenance", json={**work, "performed_at": now.isoformat()})
    assert done.status_code == 201, done.text
    record = done.json()

    # Inventario: salida trazable ligada al mantenimiento.
    moves = admin_client.get(f"/api/v1/inventory/items/{part['id']}/movements").json()["items"]
    assert moves[0]["maintenance_record_id"] == record["id"]
    assert moves[0]["stock_after"] == "1.000"

    # Estación: el sensor queda en mantenimiento y sus lecturas se rechazan.
    assert admin_client.get(f"/api/v1/sensors/{hum['id']}").json()["status"] == "mantenimiento"
    sent = client.post(BATCH, json=batch(reading("hum", 80, "%")), headers=headers(station)).json()
    assert sent["rejected"] == 1

    # Otro mantenimiento que lo deja operativo lo reactiva.
    fixed = {**work, "final_status": "operativo", "parts": [], "performed_at": datetime.now(UTC).isoformat()}
    assert admin_client.post("/api/v1/maintenance", json=fixed).status_code == 201
    assert client.post(BATCH, json=batch(reading("hum", 80, "%")), headers=headers(station)).json()["accepted"] == 1

    # Sin stock suficiente no se registra nada.
    empty = {**work, "parts": [{"item_id": part["id"], "quantity": "5"}], "performed_at": datetime.now(UTC).isoformat()}
    assert admin_client.post("/api/v1/maintenance", json=empty).json()["error"]["code"] == "stock_insuficiente"
    assert admin_client.get(f"/api/v1/inventory/items/{part['id']}").json()["current_stock"] == "1.000"


# --- Módulos 9 y 10: incidencias → mantenimiento → estación → informe al director ------------------------------


def test_finished_incident_reaches_device_status_and_maintenance_report(make_client, factory, admin_client):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    docente = factory.client_for(make_client(), "doc_inc", ["docente"])
    tecnico = factory.client_for(make_client(), "tec_inc", ["mantenimiento"])
    device = admin_client.post("/api/v1/devices", json={"code": "esp32-30", "name": "Estación 30"}).json()["device"]
    types = {t["code"]: t["id"] for t in admin_client.get("/api/v1/sensor-types").json()}
    sensor = admin_client.post(
        "/api/v1/sensors", json={"device_id": device["id"], "sensor_type_id": types["temperatura"], "code": "temp"}
    ).json()

    incident = docente.post(
        "/api/v1/incidents",
        json={
            "title": "Sensor de temperatura dañado",
            "description": "La carcasa del sensor está rota por la helada.",
            "priority": "media",
            "device_id": device["id"],
            "sensor_id": sensor["id"],
        },
    ).json()
    for step in ("accept", "start"):
        assert tecnico.post(f"/api/v1/incidents/{incident['id']}/{step}").status_code == 200
    finished = tecnico.post(
        f"/api/v1/incidents/{incident['id']}/finish",
        json={
            "maintenance_type": "correctivo",
            "description": "Se retiró el sensor dañado.",
            "final_status": "reemplazado",
        },
    )
    assert finished.status_code == 200, finished.text
    assert finished.json()["status"] == "finalizado"

    # Dispositivos: un componente «reemplazado» queda inactivo hasta instalar la unidad nueva.
    assert admin_client.get(f"/api/v1/sensors/{sensor['id']}").json()["status"] == "inactivo"
    # Avisos: quien reportó se entera del cierre.
    assert any(n["incident_report_id"] == incident["id"] for n in docente.get("/api/v1/notifications").json()["items"])

    # Informe al director: el mantenimiento aparece con origen «incidencia».
    today = datetime.now(ZoneInfo("America/La_Paz")).date()
    preview = tecnico.get(
        "/api/v1/maintenance-reports/preview",
        params={
            "date_from": (today - timedelta(days=1)).isoformat(),
            "date_to": today.isoformat(),
            "origin": "incidencia",
        },
    ).json()
    assert [i["record"]["incident_report_id"] for i in preview["items"]] == [incident["id"]]


# --- Módulo 11: reportes con datos de los demás módulos -------------------------------------------------------


def test_reports_show_what_other_modules_recorded(admin_client):
    from datetime import UTC, datetime

    part = _item(admin_client, "ABRAZ", initial_stock="5")
    device = admin_client.post("/api/v1/devices", json={"code": "esp32-40", "name": "Estación 40"}).json()["device"]
    done = admin_client.post(
        "/api/v1/maintenance",
        json={
            "device_id": device["id"],
            "performed_at": datetime.now(UTC).isoformat(),
            "maintenance_type": "preventivo",
            "description": "Ajuste de abrazaderas de la malla",
            "final_status": "operativo",
            "parts": [{"item_id": part["id"], "quantity": "2"}],
        },
    )
    assert done.status_code == 201, done.text

    csv = admin_client.get("/api/v1/reports/export", params={"report": "inventario_movimientos", "format": "csv"})
    assert csv.status_code == 200
    lines = [line for line in csv.content.decode("utf-8-sig").splitlines() if "ABRAZ" in line]
    assert len(lines) == 2  # entrada inicial y salida por mantenimiento

    # Los gráficos del módulo usan las mismas filas que la exportación (sin contarse como exportación).
    charts = admin_client.get("/api/v1/reports/charts", params={"report": "inventario_movimientos"})
    assert charts.status_code == 200

    # Un rango invertido se rechaza igual en todos los listados, con un mensaje claro.
    inverted = admin_client.get(
        "/api/v1/reports/export",
        params={
            "report": "inventario_movimientos",
            "format": "csv",
            "date_from": "2026-12-10T00:00:00-04:00",
            "date_to": "2026-12-01T00:00:00-04:00",
        },
    )
    assert inverted.status_code == 422
    assert "fecha" in inverted.json()["error"]["message"].lower()
