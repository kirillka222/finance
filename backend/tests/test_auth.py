import pytest

class TestRegistration:

    def test_register_success(self, client):
        response = client.post("/api/auth/register", json={
            "login": "newuser",
            "password": "pass123",
            "email": "new@test.com",
            "role": "USER"
        })
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "newuser"
        assert data["email"] == "new@test.com"
        assert data["role"] == "USER"
        assert "password" not in data
        assert "hashed_password" not in data

    def test_register_duplicate_login(self, client):
        payload = {"login": "dup", "password": "p", "email": "dup@test.com", "role": "USER"}
        client.post("/api/auth/register", json=payload)
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 400

    def test_register_missing_fields(self, client):
        response = client.post("/api/auth/register", json={"login": "x"})
        assert response.status_code == 422


class TestLogin:
    def test_login_success(self, client):
        client.post("/api/auth/register", json={
            "login": "loginuser", "password": "pass123",
            "email": "login@test.com", "role": "USER"
        })
        response = client.post("/api/auth/login", json={
            "username": "loginuser", "password": "pass123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    def test_login_wrong_password(self, client):
        client.post("/api/auth/register", json={
            "login": "wrongpass", "password": "correct",
            "email": "wp@test.com", "role": "USER"
        })
        response = client.post("/api/auth/login", json={
            "username": "wrongpass", "password": "wrong"
        })
        assert response.status_code == 401

    def test_login_nonexistent_user(self, client):
        response = client.post("/api/auth/login", json={
            "username": "ghost", "password": "any"
        })
        assert response.status_code == 401

    def test_get_me_authenticated(self, client, regular_user):
        response = client.get("/api/auth/me", headers=regular_user["headers"])
        assert response.status_code == 200
        assert response.json()["username"] == "testuser"

    def test_get_me_unauthenticated(self, client):
        response = client.get("/api/auth/me")
        assert response.status_code == 401

    def test_get_me_invalid_token(self, client):
        response = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid"})
        assert response.status_code == 401


class TestTokenRefresh:
    def test_refresh_without_cookie(self, client):
        response = client.post("/api/auth/refresh")
        assert response.status_code == 401

    def test_logout_success(self, client, regular_user):
        response = client.post("/api/auth/logout", headers=regular_user["headers"])
        assert response.status_code == 200
        assert "message" in response.json()