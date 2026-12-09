"""Carga de datos de demostración."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.business.ml.physical_volume import NASA_POWER_CSV
from app.data.models.incidents import IncidentReport
from app.data.models.inventory import (
    InventoryItemCompatibility,
    InventoryMovement,
    InventoryPeriod,
    MaintenanceRecord,
)
from app.data.models.iot import Device, SensorReading
from app.data.models.relocations import FogCollectorRelocation
from app.data.models.security import AuditLog, Role, User, user_roles
from app.demo_data import DEMO_PASSWORD, DemoSeeder, SeedError


def test_seed_demo_loads_every_module_and_a_second_run_only_tops_up(factory, db, client):
    factory.user("admin", roles=["administrador"])
    result = DemoSeeder(db).run()
    assert result["usuarios"] == 6

    per_role = dict(
        db.execute(
            select(Role.name, func.count()).join(user_roles, user_roles.c.role_id == Role.id).group_by(Role.name)
        ).all()
    )
    assert per_role["director"] == per_role["docente"] == per_role["mantenimiento"] == 2
    statuses_by_report = sorted(r.status for r in db.scalars(select(IncidentReport)))
    assert statuses_by_report == ["abierto", "aceptado", "en_progreso", "finalizado", "finalizado"]
    assert db.scalar(select(func.count()).select_from(Device)) == 3
    assert db.scalar(select(func.count()).select_from(SensorReading)) > 10_000
    assert db.scalar(select(func.count()).select_from(MaintenanceRecord)) == 9
    statuses = sorted(db.scalars(select(InventoryPeriod.status)).all())
    assert statuses == ["abierto", "cerrado", "cerrado"]
    assert all(u.profile_complete for u in db.scalars(select(User).where(User.username != "admin")))

    # Las cuentas de demostración ingresan con la contraseña común.
    response = client.post("/api/v1/auth/login", json={"username": "mhuanca", "password": DEMO_PASSWORD})
    assert response.status_code == 200
    assert response.json()["user"]["must_change_password"] is False

    relocations = sorted(db.scalars(select(FogCollectorRelocation.status)))
    assert relocations == ["finalizado", "pendiente", "rechazado"]

    # Una segunda ejecución no duplica nada: solo completa lecturas (ninguna, se acaban de cargar).
    readings = db.scalar(select(func.count()).select_from(SensorReading))
    again = DemoSeeder(db).run()
    assert again["actualizada"] == 1
    assert db.scalar(select(func.count()).select_from(SensorReading)) - readings == again["lecturas"] < 100
    assert db.scalar(select(func.count()).select_from(FogCollectorRelocation)) == 3
    # Los repuestos quedan asociados a sus estaciones o sensores, y una base recién cargada no recibe más actividad.
    assert db.scalar(select(func.count()).select_from(InventoryItemCompatibility)) > 10
    assert again["actividad_reciente"] == 0


def test_seed_demo_adds_recent_activity_to_an_old_base_only_once(factory, db):
    factory.user("admin", roles=["administrador"])
    DemoSeeder(db).run()
    # Simula una base cargada hace dos meses: sin movimientos, mantenimientos ni reportes recientes.
    db.execute(update(InventoryMovement).values(occurred_at=InventoryMovement.occurred_at - timedelta(days=60)))
    db.commit()
    maintenance = db.scalar(select(func.count()).select_from(MaintenanceRecord))
    reports = db.scalar(select(func.count()).select_from(IncidentReport))

    first = DemoSeeder(db).run()
    assert first["actividad_reciente"] == 7
    # 4 mantenimientos + los que abren los 2 reportes aceptados (uno ya finalizado); 3 reportes nuevos.
    assert db.scalar(select(func.count()).select_from(MaintenanceRecord)) == maintenance + 6
    assert db.scalar(select(func.count()).select_from(IncidentReport)) == reports + 3

    again = DemoSeeder(db).run()
    assert again["actividad_reciente"] == 0
    assert db.scalar(select(func.count()).select_from(IncidentReport)) == reports + 3


@pytest.mark.skipif(not NASA_POWER_CSV.is_file(), reason="sin el clima de NASA POWER")
def test_replacing_the_demo_readings_uses_the_titicachi_climate(factory, db):
    factory.user("admin", roles=["administrador"])
    DemoSeeder(db).run()
    result = DemoSeeder(db).replace_readings()
    assert result["lecturas_borradas"] > 10_000 and result["lecturas"] > 10_000 and result["dias"] >= 30
    assert db.scalar(select(func.count()).select_from(SensorReading)) == result["lecturas"]
    # Presión de NASA (kPa) llevada a hPa, como la mide el sensor; humedad nunca sobre 100 % salvo las fallas.
    pressures = db.scalars(select(SensorReading.value).where(SensorReading.sensor.has(code="pres"))).all()
    assert min(p for p in pressures if p is not None) > 600 and max(p for p in pressures if p is not None) < 760
    assert db.scalars(select(AuditLog).where(AuditLog.action == "demo.lecturas_reemplazar")).first() is not None


def test_seed_demo_requires_an_admin(db):
    with pytest.raises(SeedError):
        DemoSeeder(db)
