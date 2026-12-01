"""Bộ kiểm thử tích hợp cho xác thực, ví, danh mục, giao dịch, ngân sách và báo cáo."""

import pytest
from fastapi.testclient import TestClient

from app import security
from tests.conftest import register_user


def test_root_and_health_endpoints(client: TestClient):
    """Kiểm tra root URL và endpoint /health hoạt động bình thường."""
    root_response = client.get("/")
    health_response = client.get("/health")

    assert root_response.status_code == 200
    assert root_response.json()["docs"] == "/docs"
    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok"}


def test_register_login_and_get_current_user(client: TestClient):
    """Kiểm tra luồng đăng ký, đăng nhập lấy JWT và xem hồ sơ /auth/me."""
    headers = register_user(client, "alice@example.com")

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"
    assert "password_hash" not in response.json()


def test_transaction_filters_update_wallet_and_monthly_summary(client: TestClient):
    """Kiểm tra tạo giao dịch tự cập nhật số dư ví, lọc giao dịch và báo cáo tháng."""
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
    """Kiểm tra cô lập dữ liệu: dùng ví của user khác phải trả 404 NOT_FOUND."""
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
    """Kiểm tra từ chối số tiền dạng float và từ chối dùng sai loại danh mục."""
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
    """Kiểm tra tính toán vượt ngân sách và chặn tạo trùng ngân sách cùng tháng."""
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
    """Kiểm tra PATCH không cho phép gán null vào các trường bắt buộc của giao dịch."""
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


def test_jwt_helpers_reject_short_secret_key(monkeypatch: pytest.MonkeyPatch):
    """Kiểm tra cả tạo và giải mã JWT đều từ chối SECRET_KEY ngắn hơn 32 ký tự."""
    monkeypatch.setattr(security.settings, "secret_key", "short-key-under-32-chars")

    with pytest.raises(RuntimeError, match="32 characters"):
        security.create_access_token(1)

    with pytest.raises(RuntimeError, match="32 characters"):
        security.decode_access_token("dummy.token.value")
