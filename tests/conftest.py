"""Cấu hình fixture dùng chung cho pytest với SQLite in-memory tách biệt hoàn toàn."""

import os

# Thiết lập biến môi trường test trước khi import app để không đụng DB thật cục bộ.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def reset_database():
    """Tạo mới toàn bộ bảng trước mỗi test và xóa sạch sau khi test kết thúc."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    """Tạo TestClient kích hoạt lifespan (khởi tạo danh mục hệ thống mặc định)."""
    with TestClient(app) as test_client:
        yield test_client


def register_user(client: TestClient, email: str) -> dict[str, str]:
    """Hàm hỗ trợ đăng ký, đăng nhập và trả về header Authorization Bearer."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test User", "password": "StrongPass123"},
    )
    assert response.status_code == 201, response.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
