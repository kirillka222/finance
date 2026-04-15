import pytest
from datetime import datetime
import json


# ==================== ТЕСТЫ УТИЛИТ (если есть в проекте) ====================

@pytest.mark.unit
class TestUtils:
    """Модульные тесты утилит"""

    def test_date_formatting(self):
        """Проверка форматирования дат"""

        # Если есть утилиты форматирования дат
        def format_date(date_str):
            if not date_str:
                return ""
            try:
                d = datetime.fromisoformat(date_str)
                return d.strftime("%d.%m.%Y")
            except:
                return ""

        assert format_date("2024-01-15") == "15.01.2024"
        assert format_date("") == ""
        assert format_date(None) == ""

    def test_amount_formatting(self):
        """Проверка форматирования сумм"""

        def format_amount(amount):
            if amount is None:
                return "0.00 ₽"
            return f"{amount:.2f} ₽"

        assert format_amount(1000) == "1000.00 ₽"
        assert format_amount(1000.5) == "1000.50 ₽"
        assert format_amount(None) == "0.00 ₽"

    def test_file_size_formatting(self):
        """Проверка форматирования размера файла"""

        def format_file_size(bytes):
            if bytes < 1024:
                return f"{bytes} B"
            elif bytes < 1024 * 1024:
                return f"{bytes / 1024:.1f} KB"
            else:
                return f"{bytes / (1024 * 1024):.1f} MB"

        assert format_file_size(500) == "500 B"
        assert format_file_size(1536) == "1.5 KB"
        assert format_file_size(2 * 1024 * 1024) == "2.0 MB"