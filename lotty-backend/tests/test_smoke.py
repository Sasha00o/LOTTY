from fastapi.testclient import TestClient

from lotty.bootstrap.api import app


def test_health_return_200():
    client = TestClient(app=app)
    response = client.get("/health")
    assert response.status_code == 200
