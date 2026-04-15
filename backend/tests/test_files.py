import pytest
import io
from unittest.mock import MagicMock, patch

class TestFileUpload:
    """1.3. Область риска — работа с файлами."""

    def _get_category(self, client, headers):
        cat = client.post("/api/category",
            json={"name": "Файл кат", "category_type": "Rashod"},
            headers=headers
        ).json()
        spend = client.post("/api/spend",
            json={"quantity": 100.0, "category_id": cat["id"]},
            headers=headers
        ).json()
        return cat, spend

    def test_upload_valid_image(self, client, regular_user, mock_minio):
        cat, spend = self._get_category(client, regular_user["headers"])
        fake_image = b'\xff\xd8\xff\xe0' + b'\x00' * 100  # JPEG header
        files = {"file": ("test.jpg", io.BytesIO(fake_image), "image/jpeg")}

        with patch("main.magic.from_buffer", return_value="image/jpeg"):
            response = client.post(
                f"/api/upload/rashod/{spend['id']}",
                files=files,
                headers=regular_user["headers"]
            )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "test.jpg"
        assert data["mime_type"] == "image/jpeg"

    def test_upload_invalid_extension(self, client, regular_user, mock_minio):
        """2.4. Недопустимое расширение файла."""
        cat, spend = self._get_category(client, regular_user["headers"])
        files = {"file": ("test.exe", io.BytesIO(b"MZ\x90"), "application/octet-stream")}
        response = client.post(
            f"/api/upload/rashod/{spend['id']}",
            files=files,
            headers=regular_user["headers"]
        )
        assert response.status_code == 500

    def test_upload_oversized_file(self, client, regular_user, mock_minio):
        """2.4. Файл больше 5MB."""
        cat, spend = self._get_category(client, regular_user["headers"])
        big_file = b'\xff\xd8\xff\xe0' + b'\x00' * (6 * 1024 * 1024)
        files = {"file": ("big.jpg", io.BytesIO(big_file), "image/jpeg")}
        with patch("main.magic.from_buffer", return_value="image/jpeg"):
            response = client.post(
                f"/api/upload/rashod/{spend['id']}",
                files=files,
                headers=regular_user["headers"]
            )
        assert response.status_code == 500

    def test_get_transaction_files(self, client, regular_user, mock_minio):
        cat, spend = self._get_category(client, regular_user["headers"])
        response = client.get(
            f"/api/transactions/rashod/{spend['id']}/files",
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        assert "files" in response.json()

    def test_delete_file_forbidden_for_other_user(self, client, regular_user, admin_user, mock_minio):
        """1.3. Нельзя удалить чужой файл."""
        cat, spend = self._get_category(client, regular_user["headers"])
        fake_image = b'\xff\xd8\xff\xe0' + b'\x00' * 100
        files = {"file": ("test.jpg", io.BytesIO(fake_image), "image/jpeg")}

        with patch("main.magic.from_buffer", return_value="image/jpeg"):
            upload = client.post(
                f"/api/upload/rashod/{spend['id']}",
                files=files,
                headers=regular_user["headers"]
            ).json()

        # Другой обычный пользователь не может удалить
        client.post("/api/auth/register", json={
            "login": "otheruser", "password": "pass",
            "email": "other@test.com", "role": "USER"
        })
        other_login = client.post("/api/auth/login", json={
            "username": "otheruser", "password": "pass"
        }).json()
        other_headers = {"Authorization": f"Bearer {other_login['access_token']}"}

        response = client.delete(f"/api/files/{upload['id']}", headers=other_headers)
        assert response.status_code == 403