from unittest.mock import AsyncMock
from uuid import UUID

from fastapi.testclient import TestClient

from lotty.bootstrap.api import app
from lotty.shared.presentation.http.dependencies import get_session


def test_health_return_200():
    client = TestClient(app=app)
    response = client.get("/health")
    assert response.status_code == 200


def test_ready_returns_lotty_error_when_database_times_out(monkeypatch, caplog):
    session = AsyncMock()
    session.execute.side_effect = TimeoutError("private driver diagnostic")
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: session)

    response = TestClient(app).get("/ready")

    assert response.status_code == 503
    request_id = response.headers["X-Request-ID"]
    assert UUID(request_id).version == 4
    assert request_id in caplog.text
    assert "private driver diagnostic" not in caplog.text
    assert response.json() == {
        "error": {
            "code": "service_unavailable",
            "message": "Database unavailable",
            "details": {},
        },
        "request_id": request_id,
    }


def test_health_logs_request_id(caplog):
    client = TestClient(app=app)
    with caplog.at_level("INFO"):
        response = client.get("/health")

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    assert f"request_id={request_id}" in caplog.text
