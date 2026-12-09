"""Asignación de sensores a atrapanieblas: los sensores siguen a su estación al cambiarla de atrapanieblas."""

from tests.test_iot import sensor_type_id, station  # noqa: F401

API = "/api/v1"


def fog(admin_client, code, tanks=0):
    created = admin_client.post(f"{API}/fog-collectors", json={"code": code, "name": f"Atrapanieblas {code}"}).json()
    for i in range(tanks):
        admin_client.post(
            f"{API}/tanks", json={"code": f"TQ-{code}-{i}", "name": "Tanque", "fog_collector_id": created["id"]}
        )
    return created


def sensors_of(admin_client, device_id):
    return {s["code"]: s for s in admin_client.get(f"{API}/sensors", params={"device_id": device_id}).json()}


def test_moving_a_station_moves_its_sensors(admin_client, station):  # noqa: F811
    other = fog(admin_client, "AN-02")
    device_id = station["device"]["id"]
    response = admin_client.put(f"{API}/devices/{device_id}", json={"fog_collector_id": other["id"]})
    assert response.status_code == 200, response.text
    sensors = sensors_of(admin_client, device_id)
    assert {s["fog_collector_id"] for s in sensors.values()} == {other["id"]}
    assert sensors["nivel"]["tank_id"] == station["sensors"]["nivel"]["tank_id"]  # tanque sin atrapanieblas: se queda


def test_level_sensor_follows_to_the_only_tank_of_the_new_collector(admin_client, station):  # noqa: F811
    device_id, current = station["device"]["id"], station["fog"]["id"]
    own_tank = admin_client.post(
        f"{API}/tanks", json={"code": "TQ-propio", "name": "Tanque propio", "fog_collector_id": current}
    ).json()
    admin_client.put(f"{API}/sensors/{station['sensors']['nivel']['id']}", json={"tank_id": own_tank["id"]})
    one_tank = fog(admin_client, "AN-03", tanks=1)
    assert admin_client.put(f"{API}/devices/{device_id}", json={"fog_collector_id": one_tank["id"]}).status_code == 200
    level = sensors_of(admin_client, device_id)["nivel"]
    tanks = [t for t in admin_client.get(f"{API}/tanks").json() if t["fog_collector_id"] == one_tank["id"]]
    assert level["tank_id"] == tanks[0]["id"]

    # Con dos tanques no se adivina: se rechaza y la estación queda como estaba.
    two_tanks = fog(admin_client, "AN-04", tanks=2)
    rejected = admin_client.put(f"{API}/devices/{device_id}", json={"fog_collector_id": two_tanks["id"]})
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "tanque_de_otro_atrapanieblas"
    assert admin_client.get(f"{API}/devices/{device_id}").json()["fog_collector_id"] == one_tank["id"]


def test_a_sensor_cannot_point_to_another_collector_than_its_station(admin_client, station):  # noqa: F811
    other = fog(admin_client, "AN-05")
    response = admin_client.put(
        f"{API}/sensors/{station['sensors']['vol']['id']}", json={"fog_collector_id": other["id"]}
    )
    assert response.json()["error"]["code"] == "atrapanieblas_distinto"
