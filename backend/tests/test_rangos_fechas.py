"""Filtros de fecha: rango con registros de cada fuente y rechazo de rangos invertidos en todos los listados."""

import pytest

from tests.test_incidents import people, report, station  # noqa: F401 - fixtures reutilizadas

BOUNDS = "/api/v1/reports/date-bounds"
INVERTED = {"date_from": "2026-03-02T00:00:00Z", "date_to": "2026-03-01T00:00:00Z"}


def test_date_bounds_empty_source_and_audit(admin_client):
    # Sin lecturas todavía: el rango viene vacío.
    empty = admin_client.get(BOUNDS, params={"sources": ["lecturas"]})
    assert empty.status_code == 200, empty.text
    assert empty.json() == {"first": None, "last": None}
    # El inicio de sesión del administrador quedó en la auditoría.
    audit = admin_client.get(BOUNDS, params={"sources": ["auditoria"]}).json()
    assert audit["first"] is not None and audit["first"] <= audit["last"]


def test_date_bounds_omits_sources_without_permission(make_client, factory):
    observer = factory.client_for(make_client(), "docente9", ["docente"])
    body = observer.get(BOUNDS, params={"sources": ["auditoria", "movimientos"]}).json()
    assert body == {"first": None, "last": None}


def test_date_bounds_requires_session_and_valid_source(client, admin_client):
    assert client.get(BOUNDS, params={"sources": ["lecturas"]}).status_code == 401
    assert admin_client.get(BOUNDS, params={"sources": ["usuarios"]}).status_code == 422
    assert admin_client.get(BOUNDS).status_code == 422


def test_date_bounds_of_incidents_follow_the_user_scope(people, station):  # noqa: F811
    own = report(people["docente"], station)
    report(people["docente2"], None)
    mine = people["docente"].get(BOUNDS, params={"sources": ["incidencias"]}).json()
    everyone = people["director"].get(BOUNDS, params={"sources": ["incidencias"]}).json()
    # Quien solo reporta ve el rango de sus propios reportes; el director, el de todos.
    assert mine["first"] == mine["last"]
    assert mine["first"][:19] == own["created_at"][:19]
    assert everyone["first"] <= mine["first"] and everyone["last"] >= mine["last"]


@pytest.mark.parametrize(
    "path, extra",
    [
        ("/api/v1/incidents", {"scope": "all"}),
        ("/api/v1/relocations", {"scope": "all"}),
        ("/api/v1/maintenance", {}),
        ("/api/v1/admin/audit-logs", {}),
        ("/api/v1/inventory/reports/movements", {}),
        ("/api/v1/measurements", {}),
        ("/api/v1/analysis", {}),
        ("/api/v1/reports/charts", {"report": "mediciones"}),
    ],
)
def test_inverted_range_is_rejected(admin_client, path, extra):
    response = admin_client.get(path, params={**extra, **INVERTED})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "rango_invalido"


def test_prediction_history_rejects_inverted_days_but_accepts_one_day(admin_client):
    bad = admin_client.get("/api/v1/predictions", params={"date_from": "2026-03-02", "date_to": "2026-03-01"})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "rango_invalido"
    one_day = admin_client.get("/api/v1/predictions", params={"date_from": "2026-03-01", "date_to": "2026-03-01"})
    assert one_day.status_code == 200, one_day.text
