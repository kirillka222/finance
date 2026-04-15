import pytest

class TestCategories:
    def test_get_categories(self, client, regular_user):
        response = client.get("/api/category", headers=regular_user["headers"])
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_category(self, client, regular_user):
        response = client.post("/api/category",
            json={"name": "Тест категория", "category_type": "Rashod"},
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Тест категория"
        assert data["category_type"] == "Rashod"
        assert "id" in data

    def test_create_duplicate_category(self, client, regular_user):
        """2.4. Граничный случай — дубликат категории."""
        payload = {"name": "Дублированная", "category_type": "Rashod"}
        client.post("/api/category", json=payload, headers=regular_user["headers"])
        response = client.post("/api/category", json=payload, headers=regular_user["headers"])
        assert response.status_code == 400

    def test_delete_category(self, client, regular_user):
        resp = client.post("/api/category",
            json={"name": "Удаляемая", "category_type": "Rashod"},
            headers=regular_user["headers"]
        )
        cat_id = resp.json()["id"]
        response = client.delete(f"/api/category/{cat_id}", headers=regular_user["headers"])
        assert response.status_code == 200

    def test_delete_category_with_records_fails(self, client, regular_user):
        """2.4. Нельзя удалить категорию с записями."""
        cat = client.post("/api/category",
            json={"name": "Занятая", "category_type": "Rashod"},
            headers=regular_user["headers"]
        ).json()
        client.post("/api/spend",
            json={"quantity": 100.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        )
        response = client.delete(f"/api/category/{cat['id']}", headers=regular_user["headers"])
        assert response.status_code == 400


class TestIncomeRecords:
    def _create_income_category(self, client, headers):
        return client.post("/api/category",
            json={"name": "Зарплата тест", "category_type": "Dohod"},
            headers=headers
        ).json()

    def test_add_income(self, client, regular_user):
        cat = self._create_income_category(client, regular_user["headers"])
        response = client.post("/api/record",
            json={"quantity": 50000.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["quantity"] == 50000.0

    def test_add_income_wrong_category(self, client, regular_user):
        """2.4. Несуществующая категория."""
        response = client.post("/api/record",
            json={"quantity": 100.0, "category_id": 99999},
            headers=regular_user["headers"]
        )
        assert response.status_code == 404

    def test_get_income_list(self, client, regular_user):
        response = client.get("/api/record/list", headers=regular_user["headers"])
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_delete_income(self, client, regular_user):
        cat = self._create_income_category(client, regular_user["headers"])
        record = client.post("/api/record",
            json={"quantity": 1000.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        ).json()
        response = client.delete(f"/api/record/{record['id']}", headers=regular_user["headers"])
        assert response.status_code == 200

    def test_update_income(self, client, regular_user):
        cat = self._create_income_category(client, regular_user["headers"])
        record = client.post("/api/record",
            json={"quantity": 1000.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        ).json()
        response = client.put(f"/api/record/{record['id']}",
            json={"quantity": 2000.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        assert response.json()["quantity"] == 2000.0


class TestExpenseRecords:
    def _create_expense_category(self, client, headers):
        return client.post("/api/category",
            json={"name": "Еда тест", "category_type": "Rashod"},
            headers=headers
        ).json()

    def test_add_expense(self, client, regular_user):
        cat = self._create_expense_category(client, regular_user["headers"])
        response = client.post("/api/spend",
            json={"quantity": 500.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        assert response.json()["quantity"] == 500.0

    def test_delete_expense(self, client, regular_user):
        cat = self._create_expense_category(client, regular_user["headers"])
        spend = client.post("/api/spend",
            json={"quantity": 300.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        ).json()
        response = client.delete(f"/api/spend/{spend['id']}", headers=regular_user["headers"])
        assert response.status_code == 200


class TestBalance:
    def test_get_balance(self, client, regular_user):
        response = client.get("/api/balance/detailed", headers=regular_user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert "summary" in data
        assert "total_income" in data["summary"]
        assert "total_expenses" in data["summary"]
        assert "balance" in data["summary"]

    def test_balance_calculation(self, client, regular_user):
        """1.2. Ключевое бизнес-правило: баланс = доходы - расходы."""
        income_cat = client.post("/api/category",
            json={"name": "Доход расчёт", "category_type": "Dohod"},
            headers=regular_user["headers"]
        ).json()
        expense_cat = client.post("/api/category",
            json={"name": "Расход расчёт", "category_type": "Rashod"},
            headers=regular_user["headers"]
        ).json()

        client.post("/api/record",
            json={"quantity": 10000.0, "category_id": income_cat["id"]},
            headers=regular_user["headers"]
        )
        client.post("/api/spend",
            json={"quantity": 3000.0, "category_id": expense_cat["id"]},
            headers=regular_user["headers"]
        )

        balance = client.get("/api/balance/detailed", headers=regular_user["headers"]).json()
        assert balance["summary"]["total_income"] == 10000.0
        assert balance["summary"]["total_expenses"] == 3000.0
        assert balance["summary"]["balance"] == 7000.0


class TestSearch:
    def test_search_records_pagination(self, client, regular_user):
        response = client.get(
            "/api/record/search?page=1&per_page=10",
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "total_pages" in data

    def test_search_expenses_by_category(self, client, regular_user):
        cat = client.post("/api/category",
            json={"name": "Фильтр кат", "category_type": "Rashod"},
            headers=regular_user["headers"]
        ).json()
        client.post("/api/spend",
            json={"quantity": 200.0, "category_id": cat["id"]},
            headers=regular_user["headers"]
        )
        response = client.get(
            f"/api/spend/search?category_id={cat['id']}",
            headers=regular_user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        for item in data["items"]:
            assert item["category_id"] == cat["id"]