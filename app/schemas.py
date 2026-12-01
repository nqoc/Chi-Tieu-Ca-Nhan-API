"""Các Pydantic schema dùng để kiểm tra dữ liệu đầu vào và chuẩn hóa dữ liệu trả về."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

# strict=True từ chối số thực (float) hoặc chuỗi ép kiểu nhằm đảm bảo tiền luôn là số nguyên.
PositiveMoney = Annotated[int, Field(gt=0, strict=True)]
NonNegativeMoney = Annotated[int, Field(ge=0, strict=True)]
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


class UserCreate(BaseModel):
    """Dữ liệu đăng ký tài khoản mới."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        # bcrypt chỉ xử lý tối đa 72 bytes UTF-8 (ký tự có dấu tốn >1 byte).
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")
        return value


class LoginRequest(BaseModel):
    """Dữ liệu đăng nhập bằng email và mật khẩu."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    """Thông tin công khai của người dùng (không trả password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    created_at: datetime


class TokenOut(BaseModel):
    """Access token JWT trả về sau khi đăng nhập thành công."""

    access_token: str
    token_type: str = "bearer"


class WalletCreate(BaseModel):
    """Dữ liệu tạo ví mới."""

    name: str = Field(min_length=1, max_length=100)
    initial_balance: NonNegativeMoney = 0


class WalletOut(BaseModel):
    """Thông tin ví kèm số dư hiện tại đã cộng/trừ các giao dịch."""

    id: int
    name: str
    initial_balance: int
    balance: int


class CategoryCreate(BaseModel):
    """Dữ liệu tạo danh mục tùy chỉnh cho người dùng."""

    name: str = Field(min_length=1, max_length=100)
    type: Literal["income", "expense"]
    icon: str = Field(default="circle", max_length=64)
    color: str = Field(default="#64748B", pattern=r"^#[0-9A-Fa-f]{6}$")


class CategoryOut(BaseModel):
    """Thông tin danh mục và cờ cho biết có phải danh mục hệ thống hay không."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    icon: str
    color: str
    is_system: bool


class TransactionCreate(BaseModel):
    """Dữ liệu tạo giao dịch thu/chi mới."""

    wallet_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    type: Literal["income", "expense"]
    amount: PositiveMoney
    transaction_date: date
    note: str | None = Field(default=None, max_length=1000)


class TransactionUpdate(BaseModel):
    """Dữ liệu cập nhật từng phần (PATCH) cho một giao dịch."""

    wallet_id: int | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)
    type: Literal["income", "expense"] | None = None
    amount: PositiveMoney | None = None
    transaction_date: date | None = None
    note: str | None = Field(default=None, max_length=1000)


class TransactionOut(BaseModel):
    """Thông tin chi tiết một giao dịch trả về cho client."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    wallet_id: int
    category_id: int
    type: str
    amount: int
    transaction_date: date
    note: str | None
    created_at: datetime


class PageTransactions(BaseModel):
    """Kết quả phân trang danh sách giao dịch."""

    items: list[TransactionOut]
    page: int
    page_size: int
    total: int


class BudgetCreate(BaseModel):
    """Dữ liệu thiết lập ngân sách cho một danh mục chi tiêu trong tháng."""

    category_id: int = Field(gt=0)
    month: Month
    limit_amount: PositiveMoney


class BudgetOut(BaseModel):
    """Thông tin ngân sách vừa được tạo."""

    id: int
    category_id: int
    month: Month
    limit_amount: int


class BudgetStatusItem(BaseModel):
    """Trạng thái sử dụng ngân sách của một danh mục trong tháng."""

    category_id: int
    category_name: str
    month: Month
    limit_amount: int
    spent: int
    remaining: int
    percent_used: float
    is_over_budget: bool


class MonthlySummaryOut(BaseModel):
    """Báo cáo tổng thu, tổng chi và số dư ròng trong một tháng."""

    month: Month
    income: int
    expense: int
    net: int


class ErrorResponse(BaseModel):
    """Định dạng lỗi thống nhất cho toàn bộ API."""

    detail: str | list[dict[str, object]]
    code: str
