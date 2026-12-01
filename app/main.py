"""Điểm vào chính của FastAPI: cấu hình router, xác thực JWT và xử lý lỗi tập trung."""

import logging
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import Budget, Category, Transaction, User, Wallet
from app.schemas import (
    BudgetCreate,
    BudgetOut,
    BudgetStatusItem,
    CategoryCreate,
    CategoryOut,
    ErrorResponse,
    LoginRequest,
    MonthlySummaryOut,
    PageTransactions,
    TokenOut,
    TransactionCreate,
    TransactionOut,
    TransactionUpdate,
    UserCreate,
    UserOut,
    WalletCreate,
    WalletOut,
)
from app.security import (
    MIN_SECRET_KEY_LENGTH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

logger = logging.getLogger(__name__)

# auto_error=False để tự trả mã 401 theo định dạng ErrorResponse thay vì mặc định của Starlette.
bearer_scheme = HTTPBearer(auto_error=False)
db_dependency = Annotated[Session, Depends(get_db)]

# Danh mục hệ thống mặc định (user_id=None) được tạo một lần khi khởi động ứng dụng.
DEFAULT_CATEGORIES = (
    ("Ăn uống", "expense", "utensils", "#F97316"),
    ("Di chuyển", "expense", "car", "#3B82F6"),
    ("Nhà ở", "expense", "house", "#8B5CF6"),
    ("Hóa đơn", "expense", "receipt", "#EF4444"),
    ("Mua sắm", "expense", "shopping-bag", "#EC4899"),
    ("Giải trí", "expense", "gamepad-2", "#06B6D4"),
    ("Sức khỏe", "expense", "heart-pulse", "#10B981"),
    ("Giáo dục", "expense", "book-open", "#6366F1"),
    ("Khác", "expense", "circle-ellipsis", "#64748B"),
    ("Lương", "income", "briefcase", "#22C55E"),
    ("Thưởng", "income", "gift", "#84CC16"),
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Khởi tạo bảng DB và nạp danh mục mặc định khi server bắt đầu chạy."""
    if len(settings.secret_key) < MIN_SECRET_KEY_LENGTH:
        logger.warning(
            "SECRET_KEY is missing or shorter than %d characters. "
            "Configure SECRET_KEY in .env before calling auth endpoints.",
            MIN_SECRET_KEY_LENGTH,
        )
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        for name, category_type, icon, color in DEFAULT_CATEGORIES:
            exists = session.scalar(
                select(Category.id).where(
                    Category.user_id.is_(None),
                    Category.name == name,
                    Category.type == category_type,
                )
            )
            if exists is None:
                session.add(
                    Category(
                        user_id=None,
                        name=name,
                        type=category_type,
                        icon=icon,
                        color=color,
                    )
                )
        session.commit()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="REST API for tracking personal income, expenses, wallets, and monthly budgets.",
    lifespan=lifespan,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException):
    """Chuẩn hóa toàn bộ HTTPException về cấu trúc {'detail': ..., 'code': ...}."""
    code_by_status = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": jsonable_encoder(exc.detail),
            "code": code_by_status.get(exc.status_code, "HTTP_ERROR"),
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    """Chuẩn hóa lỗi validate của Pydantic/FastAPI về mã VALIDATION_ERROR (422)."""
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(exc.errors()), "code": "VALIDATION_ERROR"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: db_dependency,
) -> User:
    """Xác thực Bearer JWT token và trả về người dùng đang đăng nhập."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="A valid bearer token is required")
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")
    return user


current_user_dependency = Annotated[User, Depends(get_current_user)]


def _visible_category(db: Session, category_id: int, user_id: int) -> Category:
    """Lấy danh mục thuộc hệ thống hoặc của user; trả 404 để tránh lộ ID người khác."""
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            (Category.user_id == user_id) | Category.user_id.is_(None),
        )
    )
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


def _owned_wallet(db: Session, wallet_id: int, user_id: int) -> Wallet:
    """Lấy ví thuộc sở hữu của user hiện tại; trả 404 nếu không tồn tại hoặc của người khác."""
    wallet = db.scalar(select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user_id))
    if wallet is None:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return wallet


def _owned_transaction(db: Session, transaction_id: int, user_id: int) -> Transaction:
    """Lấy giao dịch thuộc sở hữu của user hiện tại; trả 404 nếu không tìm thấy."""
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
        )
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return transaction


def _month_date_range(month: str) -> tuple[date, date]:
    """Đổi chuỗi 'YYYY-MM' thành khoảng nửa mở [ngày đầu tháng, ngày đầu tháng sau)."""
    year, month_number = (int(part) for part in month.split("-"))
    month_start = date(year, month_number, 1)
    month_end = date(year + (month_number == 12), month_number % 12 + 1, 1)
    return month_start, month_end


def _wallet_output(db: Session, wallet: Wallet) -> dict[str, int | str]:
    """Tính động số dư ví: initial_balance + tổng thu - tổng chi."""
    income = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.wallet_id == wallet.id,
            Transaction.type == "income",
        )
    )
    expense = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.wallet_id == wallet.id,
            Transaction.type == "expense",
        )
    )
    return {
        "id": wallet.id,
        "name": wallet.name,
        "initial_balance": wallet.initial_balance,
        "balance": wallet.initial_balance + income - expense,
    }


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    """Thông tin nhanh tại root URL kèm đường dẫn tài liệu Swagger UI."""
    return {
        "message": f"{settings.app_name} is running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Kiểm tra trạng thái hoạt động của dịch vụ."""
    return {"status": "ok"}


@app.post(
    "/api/v1/auth/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Auth"],
)
def register(payload: UserCreate, db: db_dependency):
    """Đăng ký tài khoản mới với email duy nhất và mật khẩu băm bcrypt."""
    email = payload.email.lower()
    full_name = payload.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=422, detail="Full name cannot be blank")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(email=email, full_name=full_name, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Phòng trường hợp 2 request đăng ký cùng lúc (race condition).
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from None
    db.refresh(user)
    return user


@app.post("/api/v1/auth/login", response_model=TokenOut, tags=["Auth"])
def login(payload: LoginRequest, db: db_dependency):
    """Xác thực email/mật khẩu và cấp phát JWT access token."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return TokenOut(access_token=create_access_token(user.id))


@app.get("/api/v1/auth/me", response_model=UserOut, tags=["Auth"])
def read_me(current_user: current_user_dependency):
    """Lấy thông tin hồ sơ của người dùng hiện tại."""
    return current_user


@app.get("/api/v1/wallets", response_model=list[WalletOut], tags=["Wallets"])
def list_wallets(db: db_dependency, current_user: current_user_dependency):
    """Liệt kê tất cả ví của người dùng kèm số dư hiện tại."""
    wallets = db.scalars(
        select(Wallet).where(Wallet.user_id == current_user.id).order_by(Wallet.id)
    ).all()
    return [_wallet_output(db, wallet) for wallet in wallets]


@app.post("/api/v1/wallets", response_model=WalletOut, status_code=201, tags=["Wallets"])
def create_wallet(payload: WalletCreate, db: db_dependency, current_user: current_user_dependency):
    """Tạo ví mới cho người dùng hiện tại."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Wallet name cannot be blank")
    wallet = Wallet(user_id=current_user.id, name=name, initial_balance=payload.initial_balance)
    db.add(wallet)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="A wallet with this name already exists"
        ) from None
    db.refresh(wallet)
    return _wallet_output(db, wallet)


@app.get("/api/v1/categories", response_model=list[CategoryOut], tags=["Categories"])
def list_categories(
    db: db_dependency,
    current_user: current_user_dependency,
    category_type: str | None = Query(default=None, alias="type", pattern="^(income|expense)$"),
):
    """Lấy danh sách danh mục hệ thống và danh mục riêng của người dùng."""
    query = select(Category).where(
        (Category.user_id == current_user.id) | Category.user_id.is_(None)
    )
    if category_type:
        query = query.where(Category.type == category_type)
    categories = db.scalars(query.order_by(Category.type, Category.name)).all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "type": item.type,
            "icon": item.icon,
            "color": item.color,
            "is_system": item.user_id is None,
        }
        for item in categories
    ]


@app.post("/api/v1/categories", response_model=CategoryOut, status_code=201, tags=["Categories"])
def create_category(
    payload: CategoryCreate, db: db_dependency, current_user: current_user_dependency
):
    """Tạo danh mục thu hoặc chi tùy chỉnh cho người dùng."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Category name cannot be blank")
    category = Category(
        user_id=current_user.id,
        name=name,
        type=payload.type,
        icon=payload.icon,
        color=payload.color,
    )
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This category already exists") from None
    db.refresh(category)
    return {
        "id": category.id,
        "name": category.name,
        "type": category.type,
        "icon": category.icon,
        "color": category.color,
        "is_system": False,
    }


@app.get("/api/v1/transactions", response_model=PageTransactions, tags=["Transactions"])
def list_transactions(
    db: db_dependency,
    current_user: current_user_dependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    transaction_type: str | None = Query(default=None, alias="type", pattern="^(income|expense)$"),
    category_id: int | None = Query(default=None, gt=0),
    wallet_id: int | None = Query(default=None, gt=0),
    date_from: date | None = None,
    date_to: date | None = None,
):
    """Lọc và phân trang danh sách giao dịch của người dùng theo nhiều tiêu chí."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")
    query = select(Transaction).where(Transaction.user_id == current_user.id)
    if transaction_type:
        query = query.where(Transaction.type == transaction_type)
    if category_id:
        query = query.where(Transaction.category_id == category_id)
    if wallet_id:
        query = query.where(Transaction.wallet_id == wallet_id)
    if date_from:
        query = query.where(Transaction.transaction_date >= date_from)
    if date_to:
        query = query.where(Transaction.transaction_date <= date_to)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@app.post(
    "/api/v1/transactions", response_model=TransactionOut, status_code=201, tags=["Transactions"]
)
def create_transaction(
    payload: TransactionCreate, db: db_dependency, current_user: current_user_dependency
):
    """Tạo giao dịch mới sau khi kiểm tra quyền sở hữu ví và khớp loại danh mục."""
    _owned_wallet(db, payload.wallet_id, current_user.id)
    category = _visible_category(db, payload.category_id, current_user.id)
    if category.type != payload.type:
        raise HTTPException(status_code=422, detail="Transaction type must match category type")
    transaction = Transaction(user_id=current_user.id, **payload.model_dump())
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@app.get(
    "/api/v1/transactions/{transaction_id}", response_model=TransactionOut, tags=["Transactions"]
)
def get_transaction(transaction_id: int, db: db_dependency, current_user: current_user_dependency):
    """Xem chi tiết một giao dịch thuộc sở hữu của người dùng."""
    return _owned_transaction(db, transaction_id, current_user.id)


@app.patch(
    "/api/v1/transactions/{transaction_id}", response_model=TransactionOut, tags=["Transactions"]
)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    db: db_dependency,
    current_user: current_user_dependency,
):
    """Cập nhật từng phần giao dịch và đảm bảo tính nhất quán ví/danh mục."""
    transaction = _owned_transaction(db, transaction_id, current_user.id)
    # exclude_unset=True giúp phân biệt trường không gửi lên với trường gửi rõ giá trị null.
    changes = payload.model_dump(exclude_unset=True)
    required_fields = {"wallet_id", "category_id", "type", "amount", "transaction_date"}
    if any(field in changes and changes[field] is None for field in required_fields):
        raise HTTPException(status_code=422, detail="Required transaction fields cannot be null")
    next_wallet_id = changes.get("wallet_id", transaction.wallet_id)
    next_category_id = changes.get("category_id", transaction.category_id)
    next_type = changes.get("type", transaction.type)
    _owned_wallet(db, next_wallet_id, current_user.id)
    category = _visible_category(db, next_category_id, current_user.id)
    if category.type != next_type:
        raise HTTPException(status_code=422, detail="Transaction type must match category type")
    for field, value in changes.items():
        setattr(transaction, field, value)
    db.commit()
    db.refresh(transaction)
    return transaction


@app.delete("/api/v1/transactions/{transaction_id}", status_code=204, tags=["Transactions"])
def delete_transaction(
    transaction_id: int, db: db_dependency, current_user: current_user_dependency
):
    """Xóa một giao dịch thuộc sở hữu của người dùng."""
    transaction = _owned_transaction(db, transaction_id, current_user.id)
    db.delete(transaction)
    db.commit()
    return Response(status_code=204)


@app.get("/api/v1/budgets", response_model=list[BudgetStatusItem], tags=["Budgets"])
def list_budget_status(
    db: db_dependency,
    current_user: current_user_dependency,
    month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
):
    """Theo dõi tiến độ chi tiêu so với hạn mức ngân sách của từng danh mục trong tháng."""
    month_start, month_end = _month_date_range(month)
    budgets = db.execute(
        select(Budget, Category.name)
        .join(Category, Category.id == Budget.category_id)
        .where(Budget.user_id == current_user.id, Budget.month == month)
        .order_by(Category.name)
    ).all()
    results = []
    for budget, category_name in budgets:
        spent = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.user_id == current_user.id,
                Transaction.category_id == budget.category_id,
                Transaction.type == "expense",
                Transaction.transaction_date >= month_start,
                Transaction.transaction_date < month_end,
            )
        )
        results.append(
            {
                "category_id": budget.category_id,
                "category_name": category_name,
                "month": budget.month,
                "limit_amount": budget.limit_amount,
                "spent": spent,
                "remaining": budget.limit_amount - spent,
                "percent_used": round(spent * 100 / budget.limit_amount, 2),
                "is_over_budget": spent > budget.limit_amount,
            }
        )
    return results


@app.post("/api/v1/budgets", response_model=BudgetOut, status_code=201, tags=["Budgets"])
def create_budget(payload: BudgetCreate, db: db_dependency, current_user: current_user_dependency):
    """Đặt hạn mức ngân sách tháng cho một danh mục chi tiêu (expense)."""
    category = _visible_category(db, payload.category_id, current_user.id)
    if category.type != "expense":
        raise HTTPException(status_code=422, detail="Budgets can only use expense categories")
    budget = Budget(user_id=current_user.id, **payload.model_dump())
    db.add(budget)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="A budget already exists for this category and month"
        ) from None
    db.refresh(budget)
    return {
        "id": budget.id,
        "category_id": budget.category_id,
        "month": budget.month,
        "limit_amount": budget.limit_amount,
    }


@app.get("/api/v1/reports/summary", response_model=MonthlySummaryOut, tags=["Reports"])
def monthly_summary(
    db: db_dependency,
    current_user: current_user_dependency,
    month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
):
    """Tổng hợp tổng thu, tổng chi và số dư ròng (thu - chi) trong một tháng."""
    month_start, month_end = _month_date_range(month)
    totals = db.execute(
        select(
            func.coalesce(
                func.sum(case((Transaction.type == "income", Transaction.amount), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((Transaction.type == "expense", Transaction.amount), else_=0)), 0
            ),
        ).where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_date >= month_start,
            Transaction.transaction_date < month_end,
        )
    ).one()
    return {
        "month": month,
        "income": totals[0],
        "expense": totals[1],
        "net": totals[0] - totals[1],
    }
