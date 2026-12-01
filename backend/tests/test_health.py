from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "NeuroRoute API"
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data


def test_not_found_uses_centralized_error_format() -> None:
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == 404
    assert data["error"]["path"] == "/api/v1/nonexistent"


def test_cors_origins_parses_comma_separated_env(monkeypatch) -> None:
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "https://neuroroute.vercel.app, http://localhost:5173 ",
    )
    settings = Settings()
    assert settings.CORS_ORIGINS == [
        "https://neuroroute.vercel.app",
        "http://localhost:5173",
    ]
