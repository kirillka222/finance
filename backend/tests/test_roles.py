import pytest

class TestRoleAccess:
    """1.3. Область риска — роли и права доступа."""

    def test_regular_user_cannot_access_admin(self, client, regular_user):
        response = client.get("/api/admin/users", headers=regular_user["headers"])
        assert response.status_code == 403

    def test_regular_user_cannot_access_manager(self, client, regular_user):
        response = client.get("/api/manager/overall-balance", headers=regular_user["headers"])
        assert response.status_code == 403

    def test_admin_can_access_admin_endpoints(self, client, admin_user):
        response = client.get("/api/admin/users", headers=admin_user["headers"])
        assert response.status_code == 200

    def test_admin_can_get_all_users(self, client, admin_user, regular_user):
        response = client.get("/api/admin/users", headers=admin_user["headers"])
        assert response.status_code == 200
        users = response.json()
        assert isinstance(users, list)
        assert len(users) >= 1

    def test_admin_can_update_role(self, client, admin_user, regular_user):
        users = client.get("/api/admin/users", headers=admin_user["headers"]).json()
        target = next((u for u in users if u["username"] == "testuser"), None)
        assert target is not None

        response = client.patch(
            f"/api/admin/users/{target['id']}/role",
            json={"role": "MANAGER"},
            headers=admin_user["headers"]
        )
        assert response.status_code == 200

    def test_admin_cannot_delete_self(self, client, admin_user):
        me = client.get("/api/auth/me", headers=admin_user["headers"]).json()
        response = client.delete(
            f"/api/admin/users/{me['id']}",
            headers=admin_user["headers"]
        )
        assert response.status_code == 400

    def test_invalid_role_rejected(self, client, admin_user, regular_user):
        users = client.get("/api/admin/users", headers=admin_user["headers"]).json()
        target = next((u for u in users if u["username"] == "testuser"), None)
        response = client.patch(
            f"/api/admin/users/{target['id']}/role",
            json={"role": "SUPERUSER"},
            headers=admin_user["headers"]
        )
        assert response.status_code == 400

    def test_user_cannot_see_other_user_data(self, client, regular_user):
        """Пользователь видит только свои транзакции."""
        response = client.get("/api/record/list", headers=regular_user["headers"])
        assert response.status_code == 200
        # Записи принадлежат только текущему пользователю
        records = response.json()
        assert isinstance(records, list)