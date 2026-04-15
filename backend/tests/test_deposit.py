import pytest

class TestDeposit:
    """2.2. Интеграционные тесты публичного эндпоинта."""

    def test_calculate_deposit_basic(self, client):
        response = client.post("/api/deposit/calculate", json={
            "amount": 100000.0,
            "percent": 12.0,
            "months": 12
        })
        assert response.status_code == 200
        data = response.json()
        assert data["initial_amount"] == 100000.0
        assert data["annual_percent"] == 12.0
        assert data["months"] == 12
        assert data["final_amount"] > data["initial_amount"]
        assert data["total_profit"] > 0

    def test_calculate_deposit_zero_percent(self, client):
        """2.4. Граничный случай — нулевой процент."""
        response = client.post("/api/deposit/calculate", json={
            "amount": 50000.0,
            "percent": 0.0,
            "months": 6
        })
        assert response.status_code == 200
        data = response.json()
        assert data["final_amount"] == data["initial_amount"]
        assert data["total_profit"] == 0.0

    def test_calculate_deposit_profit_formula(self, client):
        """1.2. Бизнес-правило: формула сложных процентов."""
        response = client.post("/api/deposit/calculate", json={
            "amount": 10000.0,
            "percent": 12.0,
            "months": 12
        })
        data = response.json()
        # Проверяем приближённо (сложные проценты)
        assert abs(data["final_amount"] - 11268.25) < 1.0