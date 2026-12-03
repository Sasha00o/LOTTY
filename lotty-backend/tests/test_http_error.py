import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from lotty.bootstrap.api import app
from lotty.shared.presentation.http.errors import AuthentificationError
from lotty.shared.presentation.http.middleware import request_id_middleware


@pytest.fixture
def probe_app() -> FastAPI:
    test_app = FastAPI(exception_handlers=app.exception_handlers)
    test_app.middleware("http")(request_id_middleware)
    return test_app


def test_not_found_error(caplog):
    client = TestClient(app=app)
    with caplog.at_level("INFO"):
        response = client.get("/unknown-router")

    assert response.status_code == 404
    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text

    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["request_id"] == request_id


def test_validation_error(probe_app, caplog):
    @probe_app.get("/probe")
    async def probe(limit: int):
        return {"limit": limit}

    with TestClient(probe_app) as client, caplog.at_level("INFO"):
        response = client.get("/probe", params={"limit": "str"})

    assert response.status_code == 422

    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text

    body = response.json()
    assert body["error"]["code"] == "validation_error"
    fields = body["error"]["details"]
    assert fields == {"fields": [{"field": "query.limit", "message": "Invalid value"}]}
    assert body["request_id"] == request_id


def test_not_allowed_error(caplog):
    client = TestClient(app=app)

    with caplog.at_level("INFO"):
        response = client.post("/health")

    assert response.status_code == 405
    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text

    assert response.headers.get("Allow") == "GET"

    body = response.json()
    assert body["error"]["code"] == "not_allowed"
    assert body["request_id"] == request_id


def test_internal_server_error(probe_app, caplog):
    @probe_app.get("/probe")
    def probe():
        raise RuntimeError("test failure")

    with TestClient(probe_app) as client, caplog.at_level("INFO"):
        response = client.get("/probe")

    assert response.status_code == 500

    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text

    body = response.json()
    assert body["error"] == {
        "code": "internal_server_error",
        "message": "Internal server error",
        "details": {},
    }
    assert body["request_id"] == request_id


@pytest.mark.parametrize("code", ["invalid_credentials", "unauthenticated"])
def test_authentication_error(probe_app, caplog, code):
    @probe_app.get("/probe")
    def probe():
        raise AuthentificationError(code)

    with TestClient(probe_app) as client, caplog.at_level("INFO"):
        response = client.get("/probe")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text

    body = response.json()
    assert body["error"]["code"] == code
    assert body["error"]["details"] == {}
    assert body["request_id"] == request_id
