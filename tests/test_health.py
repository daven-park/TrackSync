import pytest
from fastapi.testclient import TestClient

from setlister.api.main import app

pytestmark = pytest.mark.integration


def test_health_returns_ok():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
