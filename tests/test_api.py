from fastapi.testclient import TestClient

from tests.conftest import register_user


def test_register_login_and_get_current_user(client: TestClient):
    headers = register_user(client, "alice@example.com")

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"
    assert "password_hash" not in response.json()


def test_transaction_filters_update_wallet_and_monthly_summary(client: TestClient):
    headers = register_user(client, "alice@example.com")
    wallet = client.post(
        "/api/v1/wallets",
        headers=headers,
        json={"name": "Cash", "initial_balance": 10000},
    ).json()
    categories = client.get("/api/v1/categories?type=expense", headers=headers).json()
    food_category = next(item for item in categories if item["name"] == "Ăn uống")

    create_response = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "wallet_id": wallet["id"],
            "category_id": food_category["id"],
            "type": "expense",
            "amount": 2500,
            "transaction_date": "2026-11-03",
            "note": "Lunch",
        },
    )
    assert create_response.status_code == 201

    filtered = client.get(
        "/api/v1/transactions?type=expense&date_from=2026-11-01&date_to=2026-11-30",
        headers=headers,
    )
    summary = client.get("/api/v1/reports/summary?month=2026-11", headers=headers)
    wallets = client.get("/api/v1/wallets", headers=headers)

    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["amount"] == 2500
    assert summary.json() == {"month": "2026-11", "income": 0, "expense": 2500, "net": -2500}
    assert wallets.json()[0]["balance"] == 7500


def test_users_cannot_read_or_use_another_users_resources(client: TestClient):
    alice = register_user(client, "alice@example.com")
    bob = register_user(client, "bob@example.com")
    wallet = client.post("/api/v1/wallets", headers=alice, json={"name": "Private"}).json()
    category = next(
        item
        for item in client.get("/api/v1/categories?type=expense", headers=bob).json()
        if item["name"] == "Ăn uống"
    )

    response = client.post(
        "/api/v1/transactions",
        headers=bob,
        json={
            "wallet_id": wallet["id"],
            "category_id": category["id"],
            "type": "expense",
            "amount": 100,
            "transaction_date": "2026-11-03",
        },
    )

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_expense_requires_expense_category_and_integer_money(client: TestClient):
    headers = register_user(client, "alice@example.com")
    wallet = client.post("/api/v1/wallets", headers=headers, json={"name": "Cash"}).json()
    income_category = next(
        item
        for item in client.get("/api/v1/categories?type=income", headers=headers).json()
        if item["name"] == "Lương"
    )
    payload = {
        "wallet_id": wallet["id"],
        "category_id": income_category["id"],
        "type": "expense",
        "amount": 123.5,
        "transaction_date": "2026-11-03",
    }

    response = client.post("/api/v1/transactions", headers=headers, json=payload)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_monthly_budget_status_and_duplicate_protection(client: TestClient):
    headers = register_user(client, "alice@example.com")
    wallet = client.post("/api/v1/wallets", headers=headers, json={"name": "Cash"}).json()
    category = next(
        item
        for item in client.get("/api/v1/categories?type=expense", headers=headers).json()
        if item["name"] == "Ăn uống"
    )
    budget_payload = {"category_id": category["id"], "month": "2026-11", "limit_amount": 1000}
    assert client.post("/api/v1/budgets", headers=headers, json=budget_payload).status_code == 201
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "wallet_id": wallet["id"],
            "category_id": category["id"],
            "type": "expense",
            "amount": 1250,
            "transaction_date": "2026-11-20",
        },
    )

    status_response = client.get("/api/v1/budgets?month=2026-11", headers=headers)
    duplicate = client.post("/api/v1/budgets", headers=headers, json=budget_payload)

    assert status_response.json()[0]["is_over_budget"] is True
    assert status_response.json()[0]["remaining"] == -250
    assert duplicate.status_code == 409


def test_transaction_patch_rejects_null_required_fields(client: TestClient):
    headers = register_user(client, "alice@example.com")
    wallet = client.post("/api/v1/wallets", headers=headers, json={"name": "Cash"}).json()
    category = next(
        item
        for item in client.get("/api/v1/categories?type=expense", headers=headers).json()
        if item["name"] == "Ăn uống"
    )
    transaction = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "wallet_id": wallet["id"],
            "category_id": category["id"],
            "type": "expense",
            "amount": 500,
            "transaction_date": "2026-11-03",
        },
    ).json()

    response = client.patch(
        f"/api/v1/transactions/{transaction['id']}",
        headers=headers,
        json={"amount": None},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
