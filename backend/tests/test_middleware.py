import pytest
from fastapi.testclient import TestClient
from main import app

def test_cors_middleware(client):
    """Проверка CORS заголовков"""
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET"
        }
    )
    assert "access-control-allow-origin" in response.headers

def test_logging_middleware(client):
    """Проверка что middleware логирования не ломает запросы"""
    response = client.get("/api/health")
    assert response.status_code == 200