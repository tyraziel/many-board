"""API tests for app-level endpoints (not sport-specific)."""

from fastapi.testclient import TestClient


def test_get_version(client: TestClient) -> None:
    resp = client.get("/api/version")
    assert resp.status_code == 200
    data = resp.json()
    assert "sha" in data
    assert isinstance(data["sha"], str)
    assert len(data["sha"]) > 0
