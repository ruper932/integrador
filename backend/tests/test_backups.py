"""Respaldos automáticos: configuración por política, permisos, auditoría y estado de las ejecuciones."""

from datetime import timedelta

from sqlalchemy import select

from app.core.clock import utcnow
from app.data.models.backups import BackupRun
from app.data.models.security import AuditLog

URL = "/api/v1/admin/backups"
CHANGE = {"enabled": True, "interval_hours": 3, "compress_after_days": 5, "retention_days": 60}


def test_three_policies_with_different_frequencies(admin_client):
    data = admin_client.get(URL).json()
    by_code = {p["code"]: p for p in data["policies"]}
    assert set(by_code) == {"usuarios", "lecturas", "sistema"}
    assert len({p["interval_hours"] for p in data["policies"]}) == 3
    # Sin ningún respaldo todavía, todas vencen ahora.
    assert all(p["next_due"] and p["last_ok"] is None for p in data["policies"])


def test_admin_changes_frequency_and_it_is_audited(admin_client, db):
    data = admin_client.put(f"{URL}/lecturas", json=CHANGE)
    assert data.status_code == 200, data.text
    lecturas = next(p for p in data.json()["policies"] if p["code"] == "lecturas")
    assert (lecturas["interval_hours"], lecturas["compress_after_days"], lecturas["retention_days"]) == (3, 5, 60)
    log = db.scalars(select(AuditLog).where(AuditLog.action == "respaldo.configurar")).one()
    assert log.details["interval_hours"] == {"antes": 6, "despues": 3}


def test_invalid_settings_are_rejected(admin_client):
    late = admin_client.put(f"{URL}/sistema", json={**CHANGE, "compress_after_days": 30, "retention_days": 20})
    assert late.json()["error"]["code"] == "retencion_invalida"
    assert admin_client.put(f"{URL}/sistema", json={**CHANGE, "interval_hours": 0}).status_code == 422
    assert admin_client.put(f"{URL}/sistema", json={**CHANGE, "interval_hours": 721}).status_code == 422
    assert admin_client.put(f"{URL}/otra", json=CHANGE).status_code == 422
    keep_forever = admin_client.put(f"{URL}/sistema", json={**CHANGE, "retention_days": None})
    assert next(p for p in keep_forever.json()["policies"] if p["code"] == "sistema")["retention_days"] is None


def test_only_backup_managers_can_see_or_change(make_client, factory):
    director = factory.client_for(make_client(), "dir-resp", ["director"])
    assert director.get(URL).status_code == 403
    assert director.put(f"{URL}/usuarios", json=CHANGE).status_code == 403
    assert director.post(f"{URL}/usuarios/run").status_code == 403


def test_run_now_and_status_from_recorded_runs(admin_client, db):
    now = utcnow()
    db.add_all(
        [
            BackupRun(
                policy_code="usuarios",
                started_at=now - timedelta(hours=2),
                status="ok",
                file_name="usuarios/a.dump",
                size_bytes=100,
            ),
            BackupRun(
                policy_code="usuarios",
                started_at=now - timedelta(days=9),
                status="ok",
                file_name="usuarios/b.dump.gz",
                size_bytes=40,
                compressed=True,
            ),
            BackupRun(
                policy_code="usuarios",
                started_at=now - timedelta(days=200),
                status="ok",
                file_name="usuarios/c.dump.gz",
                size_bytes=40,
                compressed=True,
                removed_at=now,
            ),
            BackupRun(
                policy_code="lecturas", started_at=now - timedelta(minutes=5), status="error", detail="sin disco"
            ),
        ]
    )
    db.commit()
    policies = {p["code"]: p for p in admin_client.get(URL).json()["policies"]}
    usuarios = policies["usuarios"]
    assert (usuarios["files"], usuarios["compressed_files"], usuarios["stored_bytes"]) == (2, 1, 140)
    assert usuarios["next_due"] > usuarios["last_ok"]["started_at"]  # cada 24 h: aún no vence
    assert policies["lecturas"]["last_error"]["detail"] == "sin disco"

    requested = admin_client.post(f"{URL}/usuarios/run")
    assert requested.status_code == 202
    usuarios = next(p for p in requested.json()["policies"] if p["code"] == "usuarios")
    assert usuarios["requested_at"] is not None

    admin_client.put(f"{URL}/usuarios", json={**CHANGE, "enabled": False})
    off = next(p for p in admin_client.get(URL).json()["policies"] if p["code"] == "usuarios")
    assert off["next_due"] is None
    assert admin_client.post(f"{URL}/usuarios/run").json()["error"]["code"] == "respaldo_desactivado"
