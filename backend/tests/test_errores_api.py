"""Contrato de errores de la API: mensajes en español, por campo y sin repetir el valor recibido."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers, validation_details

LOGIN = "/api/v1/auth/login"


def test_validation_details_translate_pydantic_errors():
    message, details = validation_details(
        [
            {"type": "string_too_short", "loc": ("body", "username"), "msg": "x", "ctx": {"min_length": 2}},
            {"type": "missing", "loc": ("body", "password"), "msg": "Field required"},
        ]
    )
    assert message == "Revise «username»: debe tener al menos 2 caracteres. Hay 1 error(es) más en el formulario."
    assert [d["field"] for d in details] == ["username", "password"]
    assert details[1]["msg"] == "es obligatorio"


def test_validation_details_keep_custom_messages_and_nested_fields():
    message, details = validation_details(
        [
            {
                "type": "value_error",
                "loc": ("body", "degrees", 0, "year"),
                "msg": "Value error, El año no puede ser futuro.",
            }
        ]
    )
    assert details[0]["field"] == "year"
    assert message == "Revise «year»: El año no puede ser futuro."
    unknown, _ = validation_details([{"type": "algo_nuevo", "loc": ("body", "min_stock"), "msg": "?"}])
    assert unknown == "Revise «min stock»: no es válido."


def test_login_validation_error_is_specific_and_does_not_echo_input(client):
    response = client.post(LOGIN, json={"username": "ana", "password": "p" * 129})
    body = response.json()["error"]
    assert response.status_code == 422
    assert body["code"] == "validacion"
    assert body["message"] == "Revise «password»: debe tener como máximo 128 caracteres."
    assert body["details"][0]["field"] == "password"
    assert "p" * 129 not in response.text


def test_unexpected_error_returns_json_without_internal_details():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/falla")
    def falla() -> None:
        raise RuntimeError("secreto interno")

    response = TestClient(app, raise_server_exceptions=False).get("/falla")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "error_interno"
    assert "secreto" not in response.text
