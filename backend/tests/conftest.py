import os

import pytest
from fastapi.testclient import TestClient

# Must be set before app import so JWT handler finds the secret.
os.environ.setdefault("JWT_SECRET", "TEST_SECRET")
os.environ.setdefault("JWT_PREVIOUS_SECRET", "TEST_PREVIOUS_SECRET")
os.environ.setdefault("OTEL_ENABLED", "false")

from backend.app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post("/auth/token", json={"subject": "device-test"})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
