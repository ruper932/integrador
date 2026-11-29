"""Validaciones menores: fechas de mantenimiento imposibles y null en campos obligatorios de una edición."""

import pytest


def test_maintenance_from_1990_is_rejected(admin_client):
    device = admin_client.post("/api/v1/devices", json={"code": "esp32-60", "name": "Estación 60"}).json()["device"]
    response = admin_client.post(
        "/api/v1/maintenance",
        json={
            "device_id": device["id"],
            "performed_at": "1990-05-01T12:00:00Z",
            "maintenance_type": "limpieza",
            "description": "Limpieza de la malla.",
            "final_status": "operativo",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "fecha_muy_antigua"


@pytest.mark.parametrize(
    ("create", "url", "field"),
    [
        (("/api/v1/devices", {"code": "esp32-61", "name": "Estación 61"}), "/api/v1/devices/{id}", "name"),
        (
            ("/api/v1/fog-collectors", {"code": "AN-61", "name": "Atrapanieblas 61"}),
            "/api/v1/fog-collectors/{id}",
            "name",
        ),
    ],
)
def test_null_in_a_required_field_names_the_field(admin_client, create, url, field):
    body = admin_client.post(create[0], json=create[1]).json()
    entity_id = (body.get("device") or body)["id"]
    response = admin_client.put(url.format(id=entity_id), json={field: None})
    assert response.status_code in (400, 409, 422), response.text
    error = response.json()["error"]
    assert error["code"] != "restriccion"  # ya no es el mensaje genérico
    assert "Los datos no cumplen las restricciones" not in error["message"]
    assert "«nombre»" in error["message"]
