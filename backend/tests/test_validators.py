import pytest


# ==================== ТЕСТЫ ВАЛИДАЦИИ ====================

@pytest.mark.unit
class TestValidators:
    """Модульные тесты валидации"""

    def test_email_validation(self):
        """Проверка валидации email"""
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

        valid_emails = ["test@example.com", "user.name@domain.ru", "admin@site.org"]
        invalid_emails = ["invalid", "test@", "@example.com", "test@.com"]

        for email in valid_emails:
            assert re.match(email_pattern, email) is not None

        for email in invalid_emails:
            assert re.match(email_pattern, email) is None

    def test_password_validation(self):
        """Проверка валидации пароля (минимум 6 символов)"""

        def is_valid_password(password):
            return len(password) >= 6

        assert is_valid_password("123456") is True
        assert is_valid_password("pass") is False
        assert is_valid_password("") is False

    def test_amount_validation(self):
        """Проверка валидации суммы"""

        def is_valid_amount(amount):
            try:
                return float(amount) > 0
            except:
                return False

        assert is_valid_amount(100) is True
        assert is_valid_amount(0.01) is True
        assert is_valid_amount(0) is False
        assert is_valid_amount(-10) is False
        assert is_valid_amount("invalid") is False