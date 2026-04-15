import pytest
from unittest.mock import patch, AsyncMock

class TestCurrencyAPI:
    """4.5. Сценарии работы со сторонним API."""

    def test_get_rates_success(self, client, regular_user, mock_cbr):
        with patch("main._currency_cache", mock_cbr), \
             patch("main._currency_cache_time", 9999999999):
            response = client.get(
                "/api/currency/rates",
                headers=regular_user["headers"]
            )
        assert response.status_code == 200
        data = response.json()
        assert "rates" in data
        assert "status" in data
        assert "date" in data

    def test_convert_usd_to_rub(self, client, regular_user, mock_cbr):
        with patch("main._currency_cache", mock_cbr), \
             patch("main._currency_cache_time", 9999999999):
            response = client.get(
                "/api/currency/convert?amount=100&from_currency=USD&to_currency=RUB",
                headers=regular_user["headers"]
            )
        assert response.status_code == 200
        data = response.json()
        assert data["result"] == 9000.0  # 100 * 90.0
        assert data["from_currency"] == "USD"
        assert data["to_currency"] == "RUB"

    def test_convert_rub_to_eur(self, client, regular_user, mock_cbr):
        with patch("main._currency_cache", mock_cbr), \
             patch("main._currency_cache_time", 9999999999):
            response = client.get(
                "/api/currency/convert?amount=980&from_currency=RUB&to_currency=EUR",
                headers=regular_user["headers"]
            )
        assert response.status_code == 200
        data = response.json()
        assert abs(data["result"] - 10.0) < 0.1  # 980 / 98.0

    def test_convert_unknown_currency(self, client, regular_user, mock_cbr):
        """4.5. Отказ при неизвестной валюте."""
        with patch("main._currency_cache", mock_cbr), \
             patch("main._currency_cache_time", 9999999999):
            response = client.get(
                "/api/currency/convert?amount=100&from_currency=XYZ&to_currency=RUB",
                headers=regular_user["headers"]
            )
        assert response.status_code == 404

    def test_currency_unavailable_graceful(self, client, regular_user):
        """4.5. Graceful degradation при недоступности ЦБ РФ."""
        async def mock_fetch():
            return {}

        with patch("main.fetch_cbr_rates", new=AsyncMock(return_value={})), \
             patch("main._currency_cache", {}), \
             patch("main._currency_cache_time", 0):
            response = client.get(
                "/api/currency/rates",
                headers=regular_user["headers"]
            )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "unavailable"


class TestSEOEndpoints:
    """3.1. SEO эндпоинты."""

    def test_robots_txt(self, client):
        response = client.get("/robots.txt")
        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        content = response.text
        assert "User-agent" in content
        assert "Disallow" in content
        assert "/api/" in content

    def test_sitemap_xml(self, client):
        response = client.get("/sitemap.xml")
        assert response.status_code == 200
        assert "xml" in response.headers["content-type"]
        content = response.text
        assert "<urlset" in content
        assert "<loc>" in content
        assert "localhost:3000" in content

    def test_jsonld(self, client):
        response = client.get("/api/seo/jsonld")
        assert response.status_code == 200
        data = response.json()
        assert data["@type"] == "WebApplication"
        assert data["name"] == "FinTrack"