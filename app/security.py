"""Các hàm bảo mật: băm mật khẩu bằng bcrypt và tạo/giải mã JWT access token."""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import settings

MIN_SECRET_KEY_LENGTH = 32


def _require_secret_key() -> str:
    """Đảm bảo SECRET_KEY đủ dài (>= 32 ký tự) trước khi ký hoặc giải mã JWT."""
    if len(settings.secret_key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            "SECRET_KEY must be configured with at least 32 characters (check your .env file)"
        )
    return settings.secret_key


def hash_password(password: str) -> str:
    """Băm mật khẩu dạng plain-text bằng bcrypt kèm salt ngẫu nhiên."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Kiểm tra mật khẩu nhập vào có khớp với chuỗi bcrypt đã lưu hay không."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        # Trả False nếu password vượt quá 72 bytes hoặc hash không hợp lệ.
        return False


def create_access_token(user_id: int) -> str:
    """Tạo JWT access token HS256 có thời hạn cho user_id."""
    secret_key = _require_secret_key()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": str(user_id), "type": "access", "exp": expires_at},
        secret_key,
        algorithm="HS256",
    )


def decode_access_token(token: str) -> int:
    """Giải mã và xác thực JWT access token, trả về user_id dạng số nguyên."""
    secret_key = _require_secret_key()
    claims = jwt.decode(token, secret_key, algorithms=["HS256"])
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return int(claims["sub"])
