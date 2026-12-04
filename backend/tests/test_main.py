from fastapi.testclient import TestClient

from backend.core.config import APP_NAME, APP_VERSION
from backend import main


client = TestClient(main.app)


def test_root_returns_application_information():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == APP_NAME
    assert response.json()["version"] == APP_VERSION


def test_health_reports_application_and_database_status():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "healthy",
        "database": "connected",
    }


def test_openapi_is_available():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == APP_NAME
    assert "/health" in response.json()["paths"]


def test_cors_allows_both_vite_origins():
    for origin in ("http://localhost:5173", "http://localhost:5174"):
        response = client.options(
            "/",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_health_reports_database_failure(monkeypatch):
    monkeypatch.setattr(main, "check_database_connection", lambda: False)

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["database"] == "disconnected"
