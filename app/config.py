"""Cấu hình ứng dụng đọc từ biến môi trường và file `.env`."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Lưu các thiết lập toàn cục cho FastAPI, database và JWT."""

    # Tự động đọc file .env ở thư mục gốc dự án và bỏ qua các biến môi trường dư thừa.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Personal Expense API"
    database_url: str = "sqlite:///./expense_tracker.db"
    # Bắt buộc cấu hình chuỗi >= 32 ký tự trong .env để ký/xác thực JWT HS256 an toàn.
    secret_key: str = ""
    access_token_expire_minutes: int = 30


settings = Settings()
