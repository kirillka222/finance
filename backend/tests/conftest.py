import pytest
import sqlite3
import os
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch

# Используем тестовую БД в памяти
os.environ["DATABASE_URL"] = ":memory:"

from main import app, init_db, get_db
from contextlib import contextmanager

# ===== ТЕСТОВАЯ БД =====

TEST_DB = "test_app.db"


@contextmanager
def get_test_db():
    conn = None
    try:
        conn = sqlite3.connect(TEST_DB)
        conn.row_factory = sqlite3.Row
        yield conn
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()


def override_get_db():
    return get_test_db()


# Подменяем get_db на тестовую
import main

main.get_db = get_test_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Создаём тестовую БД один раз за сессию."""
    # Сначала создаем БД и таблицы
    conn = sqlite3.connect(TEST_DB)
    try:
        # Инициализируем схему БД
        init_db()  # ВАЖНО: вызываем init_db() для создания таблиц
    except Exception as e:
        print(f"Error creating tables: {e}")
    finally:
        conn.close()

    yield

    # Удаляем тестовую БД после всех тестов
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


@pytest.fixture(autouse=True)
def clean_db():
    """Очищаем данные между тестами (кроме схемы)."""
    yield
    try:
        conn = sqlite3.connect(TEST_DB)
        conn.execute("DELETE FROM refresh_tokens")
        conn.execute("DELETE FROM files")
        conn.execute("DELETE FROM dohods")
        conn.execute("DELETE FROM rashods")
        conn.execute("DELETE FROM categories")
        conn.execute("DELETE FROM users")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error cleaning DB: {e}")


@pytest.fixture
def client():
    """HTTP-клиент для тестов."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin_user(client):
    """Создаём и логиним admin пользователя, возвращаем токен."""
    client.post("/api/auth/register", json={
        "login": "testadmin",
        "password": "admin123",
        "email": "testadmin@test.com",
        "role": "ADMIN"
    })
    response = client.post("/api/auth/login", json={
        "username": "testadmin",
        "password": "admin123"
    })
    token = response.json()["access_token"]
    return {"token": token, "username": "testadmin", "headers": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def regular_user(client):
    """Создаём и логиним обычного пользователя."""
    client.post("/api/auth/register", json={
        "login": "testuser",
        "password": "user123",
        "email": "testuser@test.com",
        "role": "USER"
    })
    response = client.post("/api/auth/login", json={
        "username": "testuser",
        "password": "user123"
    })
    token = response.json()["access_token"]
    return {"token": token, "username": "testuser", "headers": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def mock_minio():
    """Мокаем MinIO чтобы тесты не зависели от объектного хранилища."""
    with patch("main.minio_manager") as mock:
        mock.upload_file = MagicMock(return_value=None)
        mock.delete_file = MagicMock(return_value=None)
        mock.get_presigned_url = MagicMock(
            return_value="http://localhost:9000/finance-app/test-file.jpg"
        )
        mock.get_presigned_url_async = MagicMock(
            return_value="http://localhost:9000/finance-app/test-file.jpg"
        )
        mock.internal_client = MagicMock()
        yield mock


@pytest.fixture
def mock_cbr():
    """Мокаем ЦБ РФ API."""
    mock_rates = {
        "USD": {"code": "USD", "name": "Доллар США", "rate": 90.0, "nominal": 1, "raw_value": 90.0},
        "EUR": {"code": "EUR", "name": "Евро", "rate": 98.0, "nominal": 1, "raw_value": 98.0},
    }
    with patch("main.fetch_cbr_rates", return_value=mock_rates):
        yield mock_rates