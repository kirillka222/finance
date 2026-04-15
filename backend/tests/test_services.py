import pytest
import hashlib
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
import uuid

# Импортируем сервисы из main.py
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import (
    AuthService, UserService, BalanceService,
    CategoryService, RecordService, SpendService,
    TokenService, FileService
)


# ==================== МОДУЛЬНЫЕ ТЕСТЫ AUTH SERVICE ====================

@pytest.mark.unit
class TestAuthService:
    """Модульные тесты сервиса аутентификации"""

    def setup_method(self):
        self.auth_service = AuthService()

    def test_hash_password(self):
        """Проверка хеширования пароля"""
        password = "test123"
        hashed = self.auth_service.hash_password(password)

        assert hashed is not None
        assert isinstance(hashed, str)
        assert len(hashed) == 64  # SHA256 hex digest
        assert hashed == hashlib.sha256(password.encode()).hexdigest()

    def test_hash_password_same_input_same_output(self):
        """Одинаковый пароль дает одинаковый хеш"""
        password = "test123"
        hashed1 = self.auth_service.hash_password(password)
        hashed2 = self.auth_service.hash_password(password)
        assert hashed1 == hashed2

    def test_hash_password_different_input_different_output(self):
        """Разные пароли дают разные хеши"""
        hashed1 = self.auth_service.hash_password("password1")
        hashed2 = self.auth_service.hash_password("password2")
        assert hashed1 != hashed2

    def test_hash_password_empty_string(self):
        """Пустая строка тоже хешируется"""
        hashed = self.auth_service.hash_password("")
        assert hashed is not None
        assert len(hashed) == 64

    def test_create_access_token_structure(self):
        """Проверка структуры создаваемого токена"""
        user = {"id": 1, "username": "testuser", "role": "USER"}
        token = self.auth_service.create_access_token(user)

        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0

        # Проверяем, что токен можно декодировать (без проверки подписи, просто структура)
        from jose import jwt
        import os
        try:
            decoded = jwt.decode(token, os.getenv("SECRET_KEY", "test-secret-key"), algorithms=["HS256"])
            assert decoded["sub"] == "testuser"
            assert decoded["user_id"] == 1
            assert decoded["role"] == "USER"
            assert decoded["type"] == "access"
            assert "exp" in decoded
            assert "iat" in decoded
        except Exception:
            # Если токен не декодируется — это ошибка
            pytest.fail("Token should be a valid JWT")

    def test_authenticate_user_with_mock(self):
        """Тест аутентификации с моком репозитория"""
        # Создаем мок для user_repo
        mock_user_repo = MagicMock()
        mock_user_repo.get_by_username.return_value = {
            "id": 1,
            "username": "testuser",
            "hashed_password": self.auth_service.hash_password("correct_password"),
            "role": "USER",
            "email": "test@test.com"
        }
        self.auth_service.user_repo = mock_user_repo

        # Правильный пароль
        user = self.auth_service.authenticate_user("testuser", "correct_password")
        assert user is not None
        assert user["username"] == "testuser"

        # Неправильный пароль
        user = self.auth_service.authenticate_user("testuser", "wrong_password")
        assert user is None


# ==================== МОДУЛЬНЫЕ ТЕСТЫ BALANCE SERVICE ====================

@pytest.mark.unit
class TestBalanceService:
    """Модульные тесты сервиса баланса"""

    def setup_method(self):
        self.balance_service = BalanceService()

    def test_balance_calculation_formula(self):
        """Проверка формулы: баланс = доходы - расходы"""

        # Мокаем репозитории
        class MockRecordRepo:
            def get_user_income_sum(self, user_id):
                return 10000.0

        class MockSpendRepo:
            def get_user_expenses_sum(self, user_id):
                return 3000.0

        self.balance_service.record_repo = MockRecordRepo()
        self.balance_service.spend_repo = MockSpendRepo()

        result = self.balance_service.get_user_balance(1)

        assert result["summary"]["total_income"] == 10000.0
        assert result["summary"]["total_expenses"] == 3000.0
        assert result["summary"]["balance"] == 7000.0  # 10000 - 3000

    def test_balance_with_zero_income(self):
        """Проверка баланса при отсутствии доходов"""

        class MockRecordRepo:
            def get_user_income_sum(self, user_id):
                return 0.0

        class MockSpendRepo:
            def get_user_expenses_sum(self, user_id):
                return 500.0

        self.balance_service.record_repo = MockRecordRepo()
        self.balance_service.spend_repo = MockSpendRepo()

        result = self.balance_service.get_user_balance(1)

        assert result["summary"]["total_income"] == 0.0
        assert result["summary"]["total_expenses"] == 500.0
        assert result["summary"]["balance"] == -500.0

    def test_balance_with_zero_expenses(self):
        """Проверка баланса при отсутствии расходов"""

        class MockRecordRepo:
            def get_user_income_sum(self, user_id):
                return 5000.0

        class MockSpendRepo:
            def get_user_expenses_sum(self, user_id):
                return 0.0

        self.balance_service.record_repo = MockRecordRepo()
        self.balance_service.spend_repo = MockSpendRepo()

        result = self.balance_service.get_user_balance(1)

        assert result["summary"]["total_income"] == 5000.0
        assert result["summary"]["total_expenses"] == 0.0
        assert result["summary"]["balance"] == 5000.0

    def test_balance_returns_float_values(self):
        """Проверка, что возвращаются float значения"""

        class MockRecordRepo:
            def get_user_income_sum(self, user_id):
                return 1234.56

        class MockSpendRepo:
            def get_user_expenses_sum(self, user_id):
                return 789.01

        self.balance_service.record_repo = MockRecordRepo()
        self.balance_service.spend_repo = MockSpendRepo()

        result = self.balance_service.get_user_balance(1)

        assert isinstance(result["summary"]["total_income"], float)
        assert isinstance(result["summary"]["total_expenses"], float)
        assert isinstance(result["summary"]["balance"], float)


# ==================== МОДУЛЬНЫЕ ТЕСТЫ TOKEN SERVICE ====================

@pytest.mark.unit
class TestTokenService:
    """Модульные тесты сервиса токенов"""

    def test_verify_access_token_invalid_token(self):
        """Проверка невалидного токена"""
        result = TokenService.verify_access_token("invalid_token")
        assert result is None

    def test_verify_access_token_expired_token(self):
        """Проверка просроченного токена"""
        from jose.exceptions import ExpiredSignatureError

        # Мокаем jwt.decode, чтобы он выбрасывал ExpiredSignatureError
        with patch('main.jwt.decode') as mock_decode:
            mock_decode.side_effect = ExpiredSignatureError()
            result = TokenService.verify_access_token("expired_token")
            assert result is None

# ==================== МОДУЛЬНЫЕ ТЕСТЫ CATEGORY SERVICE ====================

@pytest.mark.unit
class TestCategoryService:
    """Модульные тесты сервиса категорий"""

    def setup_method(self):
        self.category_service = CategoryService()

    def test_create_category_duplicate(self):
        """Проверка, что нельзя создать дублирующуюся категорию"""
        # Мокаем репозиторий
        mock_repo = MagicMock()
        mock_repo.get_user_categories.return_value = [
            {"id": 1, "name": "Еда", "category_type": "Rashod"},
            {"id": 2, "name": "Транспорт", "category_type": "Rashod"}
        ]
        self.category_service.category_repo = mock_repo

        # Должна быть ошибка при создании дубликата
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.category_service.create_category("Еда", "Rashod", 1)

        assert exc_info.value.status_code == 400

    def test_create_category_success(self):
        """Проверка успешного создания категории"""
        mock_repo = MagicMock()
        mock_repo.get_user_categories.return_value = []
        mock_repo.create_category.return_value = 100

        self.category_service.category_repo = mock_repo

        result = self.category_service.create_category("Новая категория", "Rashod", 1)

        assert result["id"] == 100
        assert result["name"] == "Новая категория"
        assert result["category_type"] == "Rashod"
        mock_repo.create_category.assert_called_once_with("Новая категория", "Rashod", 1)

    def test_delete_category_not_found(self):
        """Проверка удаления несуществующей категории"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        self.category_service.category_repo = mock_repo

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.category_service.delete_category(999, 1)

        assert exc_info.value.status_code == 404

    def test_delete_category_with_records(self):
        """Проверка, что нельзя удалить категорию с транзакциями"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = {
            "id": 1, "name": "Еда", "category_type": "Rashod", "user_id": 1
        }
        mock_repo.category_has_records.return_value = True
        self.category_service.category_repo = mock_repo

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.category_service.delete_category(1, 1)

        assert exc_info.value.status_code == 400
        assert "Cannot delete category with existing records" in str(exc_info.value.detail)


# ==================== МОДУЛЬНЫЕ ТЕСТЫ RECORD SERVICE ====================

@pytest.mark.unit
class TestRecordService:
    """Модульные тесты сервиса записей (доходов)"""

    def setup_method(self):
        self.record_service = RecordService()

    def test_create_record_category_not_found(self):
        """Проверка создания записи с несуществующей категорией"""
        mock_category_repo = MagicMock()
        mock_category_repo.get_by_id.return_value = None
        self.record_service.category_repo = mock_category_repo

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.record_service.create_record(100.0, 999, 1)

        assert exc_info.value.status_code == 404

    def test_create_record_wrong_user(self):
        """Проверка создания записи с категорией другого пользователя"""
        mock_category_repo = MagicMock()
        mock_category_repo.get_by_id.return_value = {
            "id": 1, "name": "Зарплата", "category_type": "Dohod", "user_id": 2  # чужой пользователь
        }
        self.record_service.category_repo = mock_category_repo

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.record_service.create_record(100.0, 1, 1)

        assert exc_info.value.status_code == 404

    def test_create_record_success(self):
        """Проверка успешного создания записи"""
        mock_category_repo = MagicMock()
        mock_category_repo.get_by_id.return_value = {
            "id": 1, "name": "Зарплата", "category_type": "Dohod", "user_id": 1
        }

        mock_record_repo = MagicMock()
        mock_record_repo.create_record.return_value = 100
        mock_record_repo.get_by_id.return_value = {
            "id": 100, "quantity": 50000.0, "category_id": 1, "user_id": 1
        }

        self.record_service.category_repo = mock_category_repo
        self.record_service.record_repo = mock_record_repo

        result = self.record_service.create_record(50000.0, 1, 1)

        assert result["id"] == 100
        assert result["quantity"] == 50000.0
        assert result["category_id"] == 1
        mock_record_repo.create_record.assert_called_once_with(50000.0, 1, 1)

    def test_delete_record_not_found(self):
        """Проверка удаления несуществующей записи"""
        mock_record_repo = MagicMock()
        mock_record_repo.get_by_id.return_value = None
        self.record_service.record_repo = mock_record_repo

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.record_service.delete_record(999, 1)

        assert exc_info.value.status_code == 404


# ==================== МОДУЛЬНЫЕ ТЕСТЫ SPEND SERVICE ====================

@pytest.mark.unit
class TestSpendService:
    """Модульные тесты сервиса расходов"""

    def setup_method(self):
        self.spend_service = SpendService()

    def test_create_spend_success(self):
        """Проверка успешного создания расхода"""
        mock_category_repo = MagicMock()
        mock_category_repo.get_by_id.return_value = {
            "id": 1, "name": "Еда", "category_type": "Rashod", "user_id": 1
        }

        mock_spend_repo = MagicMock()
        mock_spend_repo.create_spend.return_value = 100
        mock_spend_repo.get_by_id.return_value = {
            "id": 100, "quantity": 500.0, "category_id": 1, "user_id": 1
        }

        self.spend_service.category_repo = mock_category_repo
        self.spend_service.spend_repo = mock_spend_repo

        result = self.spend_service.create_spend(500.0, 1, 1)

        assert result["id"] == 100
        assert result["quantity"] == 500.0
        assert result["category_id"] == 1
        mock_spend_repo.create_spend.assert_called_once_with(500.0, 1, 1)


# ==================== МОДУЛЬНЫЕ ТЕСТЫ FILE SERVICE ====================

@pytest.mark.unit
class TestFileService:
    """Модульные тесты сервиса файлов"""

    def setup_method(self):
        self.file_service = FileService()

    def test_get_file_by_id_not_found(self):
        """Проверка получения несуществующего файла"""
        mock_repo = MagicMock()
        mock_repo.get_file_by_id.return_value = None
        self.file_service.file_repo = mock_repo

        result = self.file_service.get_file_by_id(999)
        assert result is None

    def test_get_file_by_id_success(self):
        """Проверка получения существующего файла"""
        mock_repo = MagicMock()
        mock_repo.get_file_by_id.return_value = {
            "id": 1, "filename": "test.jpg", "file_size": 1024,
            "mime_type": "image/jpeg", "uploaded_by": 1
        }
        self.file_service.file_repo = mock_repo

        result = self.file_service.get_file_by_id(1)

        assert result is not None
        assert result["id"] == 1
        assert result["filename"] == "test.jpg"
        assert result["file_size"] == 1024


# ==================== МОДУЛЬНЫЕ ТЕСТЫ USER SERVICE ====================

@pytest.mark.unit
class TestUserService:
    """Модульные тесты сервиса пользователей"""

    def setup_method(self):
        self.user_service = UserService()

    def test_get_user_by_id_not_found(self):
        """Проверка получения несуществующего пользователя"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        self.user_service.user_repo = mock_repo

        result = self.user_service.get_user_by_id(999)
        assert result is None

    def test_get_user_by_id_success(self):
        """Проверка получения существующего пользователя"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = {
            "id": 1, "username": "testuser", "email": "test@test.com", "role": "USER"
        }
        self.user_service.user_repo = mock_repo

        result = self.user_service.get_user_by_id(1)

        assert result is not None
        assert result["id"] == 1
        assert result["username"] == "testuser"
        assert result["email"] == "test@test.com"
        assert result["role"] == "USER"

    def test_get_all_users_empty(self):
        """Проверка получения пустого списка пользователей"""
        mock_repo = MagicMock()
        mock_repo.get_all_users.return_value = []
        self.user_service.user_repo = mock_repo

        result = self.user_service.get_all_users()
        assert result == []
        assert isinstance(result, list)

    def test_update_user_role(self):
        """Проверка обновления роли пользователя"""
        mock_repo = MagicMock()
        self.user_service.user_repo = mock_repo

        self.user_service.update_user_role(1, "ADMIN")

        mock_repo.update_role.assert_called_once_with(1, "ADMIN")