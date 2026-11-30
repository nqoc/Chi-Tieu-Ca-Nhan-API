from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

PositiveMoney = Annotated[int, Field(gt=0, strict=True)]
NonNegativeMoney = Annotated[int, Field(ge=0, strict=True)]
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class WalletCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    initial_balance: NonNegativeMoney = 0


class WalletOut(BaseModel):
    id: int
    name: str
    initial_balance: int
    balance: int


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: Literal["income", "expense"]
    icon: str = Field(default="circle", max_length=64)
    color: str = Field(default="#64748B", pattern=r"^#[0-9A-Fa-f]{6}$")


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    icon: str
    color: str
    is_system: bool


class TransactionCreate(BaseModel):
    wallet_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    type: Literal["income", "expense"]
    amount: PositiveMoney
    transaction_date: date
    note: str | None = Field(default=None, max_length=1000)


class TransactionUpdate(BaseModel):
    wallet_id: int | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)
    type: Literal["income", "expense"] | None = None
    amount: PositiveMoney | None = None
    transaction_date: date | None = None
    note: str | None = Field(default=None, max_length=1000)


class TransactionOut(BaseModel):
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
    items: list[TransactionOut]
    page: int
    page_size: int
    total: int


class BudgetCreate(BaseModel):
    category_id: int = Field(gt=0)
    month: Month
    limit_amount: PositiveMoney


class BudgetStatusItem(BaseModel):
    category_id: int
    category_name: str
    month: Month
    limit_amount: int
    spent: int
    remaining: int
    percent_used: float
    is_over_budget: bool


class ErrorResponse(BaseModel):
    detail: str | list[dict[str, object]]
    code: str
