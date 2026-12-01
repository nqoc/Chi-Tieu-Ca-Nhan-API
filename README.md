# Personal Expense API

REST API quản lý tài chính cá nhân bằng **FastAPI**, **SQLAlchemy 2.0** và **SQLite** (hỗ trợ chuyển sang PostgreSQL qua biến môi trường `DATABASE_URL`). Dự án hỗ trợ đăng ký/đăng nhập JWT, quản lý nhiều ví tiền, danh mục thu/chi, ghi nhận giao dịch, theo dõi ngân sách hàng tháng và thống kê thu chi.

## Tính năng chính

- **Xác thực JWT & bảo mật mật khẩu**: Đăng ký, đăng nhập bằng `bcrypt` + JWT `HS256`, xem hồ sơ cá nhân (`/api/v1/auth/me`).
- **Quản lý ví tiền**: Tạo và liệt kê ví; số dư thực tế được tính động (`initial_balance + tổng thu - tổng chi`), tránh lệch dữ liệu.
- **Danh mục thu/chi**: Tự động khởi tạo 11 danh mục mặc định tiếng Việt khi chạy server, đồng thời cho phép tạo danh mục tùy chỉnh.
- **Quản lý giao dịch**: Tạo, xem, sửa từng phần (`PATCH`), xóa, lọc theo loại/danh mục/ví/khoảng ngày và phân trang.
- **Ngân sách tháng**: Thiết lập hạn mức chi tiêu theo danh mục và tháng (`YYYY-MM`), tự động tính `spent`, `remaining`, `percent_used` và `is_over_budget`.
- **Báo cáo tổng hợp**: Thống kê tổng thu, tổng chi và số dư ròng (`net`) theo tháng.
- **Cô lập dữ liệu & an toàn tiền tệ**: Dữ liệu tách biệt theo từng tài khoản (trả `404` nếu truy cập tài nguyên người khác); tiền lưu bằng số nguyên (`int` / `BigInteger`) và từ chối số thực (`float`).

## Cấu trúc thư mục

```text
Personal-Expense-API/
├── app/
│   ├── config.py        # Đọc cấu hình từ .env và biến môi trường
│   ├── database.py      # Cấu hình SQLAlchemy engine, session và SQLite foreign keys
│   ├── main.py          # Khởi tạo FastAPI, lifespan, exception handler và toàn bộ route
│   ├── models.py        # ORM models: User, Wallet, Category, Transaction, Budget
│   ├── schemas.py       # Pydantic schemas kiểm tra input/output
│   └── security.py      # Băm mật khẩu bcrypt và tạo/giải mã JWT
├── docs/
│   ├── api-specification.md
│   ├── architecture.md
│   └── database-design.md
├── tests/
│   ├── conftest.py      # Fixture DB SQLite in-memory cho pytest
│   └── test_api.py      # Bộ kiểm thử tích hợp các endpoint
├── .env.example         # File mẫu cấu hình biến môi trường
├── pyproject.toml       # Cấu hình pytest và ruff
├── requirements.txt     # Danh sách thư viện Python
└── README.md
```

## Hướng dẫn cài đặt và chạy local (Windows PowerShell)

Yêu cầu: **Python 3.12+**.

```powershell
cd Personal-Expense-API
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Mở file `.env` vừa tạo và đặt `SECRET_KEY` thành một chuỗi ngẫu nhiên có **độ dài tối thiểu 32 ký tự** (ví dụ tạo nhanh bằng PowerShell/Python):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

> **Lưu ý quan trọng**: Hãy sửa file `.env` (không sửa `.env.example` và không commit `.env` hoặc file `.db` lên GitHub). Nếu thiếu `.env` hoặc `SECRET_KEY` ngắn hơn 32 ký tự, API đăng nhập/xác thực JWT sẽ báo lỗi `RuntimeError`.

Chạy server phát triển:

```powershell
uvicorn app.main:app --reload
```

Sau khi chạy thành công, truy cập:

- Root info: <http://127.0.0.1:8000/>
- Swagger UI (thử API trực tiếp): <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

Cơ sở dữ liệu SQLite `expense_tracker.db` và 11 danh mục mặc định sẽ được tự động tạo ở lần khởi động đầu tiên.

## Danh sách API Endpoints chính

| Method | Đường dẫn | Xác thực | Mô tả |
|---|---|---:|---|
| `GET` | `/` | Không | Thông tin nhanh và link `/docs`, `/health` |
| `GET` | `/health` | Không | Kiểm tra tình trạng hoạt động |
| `POST` | `/api/v1/auth/register` | Không | Đăng ký tài khoản mới |
| `POST` | `/api/v1/auth/login` | Không | Đăng nhập nhận JWT `access_token` |
| `GET` | `/api/v1/auth/me` | Có | Xem thông tin tài khoản hiện tại |
| `GET`, `POST` | `/api/v1/wallets` | Có | Liệt kê ví kèm số dư / tạo ví mới |
| `GET`, `POST` | `/api/v1/categories` | Có | Xem danh mục hệ thống + cá nhân / tạo danh mục |
| `GET`, `POST` | `/api/v1/transactions` | Có | Lọc & phân trang giao dịch / tạo giao dịch |
| `GET`, `PATCH`, `DELETE` | `/api/v1/transactions/{id}` | Có | Xem, sửa từng phần hoặc xóa giao dịch |
| `GET`, `POST` | `/api/v1/budgets` | Có | Xem tiến độ ngân sách tháng / tạo ngân sách |
| `GET` | `/api/v1/reports/summary` | Có | Báo cáo tổng thu, tổng chi, số dư ròng theo tháng |

## Kiểm thử và kiểm tra code (Lint)

```powershell
python -m pytest -v
python -m ruff check app tests
```

## Cấu hình biến môi trường

| Biến | Ý nghĩa | Mặc định |
|---|---|---|
| `APP_NAME` | Tên hiển thị trên Swagger / OpenAPI | `Personal Expense API` |
| `DATABASE_URL` | Chuỗi kết nối SQLAlchemy | `sqlite:///./expense_tracker.db` |
| `SECRET_KEY` | Khóa bí mật ký JWT HS256 (**>= 32 ký tự**) | Bắt buộc cấu hình trong `.env` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Thời hạn của access token (phút) | `30` |

## Xử lý lỗi thường gặp

- **`500` hoặc `RuntimeError: SECRET_KEY must be configured with at least 32 characters`**: Chưa tạo file `.env` từ `.env.example`, hoặc `SECRET_KEY` trong `.env` có độ dài nhỏ hơn 32 ký tự.
- **`422 VALIDATION_ERROR` khi nhập tiền**: API chỉ nhận số nguyên dương (`10000`, `85000`), không nhận số thập phân (`12.5`) hoặc chuỗi.
- **`422 VALIDATION_ERROR` khi tạo giao dịch/ngân sách**: `type` của giao dịch phải khớp với `type` của danh mục (`income` hoặc `expense`), và ngân sách chỉ áp dụng cho danh mục `expense`.
- **`404 NOT_FOUND` với ID có thật**: Tài nguyên thuộc về người dùng khác nên bị ẩn để đảm bảo quyền riêng tư.

## Tài liệu thiết kế chi tiết

- [Đặc tả API](docs/api-specification.md)
- [Thiết kế cơ sở dữ liệu](docs/database-design.md)
- [Kiến trúc hệ thống](docs/architecture.md)
