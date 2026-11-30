# Personal Expense API

REST API cá nhân để quản lý thu nhập, chi tiêu, ví tiền, danh mục và ngân sách
tháng. Dự án được triển khai riêng bằng **FastAPI**, tham khảo các yêu cầu chức
năng và mô hình dữ liệu của các dự án trong workspace nhưng tổ chức lại thành
một backend độc lập.

## Chức năng

- Đăng ký, đăng nhập bằng JWT và xem hồ sơ hiện tại.
- Quản lý ví; số dư được tính từ số dư đầu kỳ cộng thu nhập trừ chi tiêu.
- Danh mục thu/chi mặc định bằng tiếng Việt và danh mục tùy chỉnh.
- Tạo, sửa, xóa, lọc và phân trang giao dịch.
- Ngân sách theo danh mục/tháng, kèm số đã chi và trạng thái vượt hạn mức.
- Báo cáo tổng thu, tổng chi và số dư ròng theo tháng.
- Cô lập dữ liệu theo tài khoản; tiền lưu bằng số nguyên để tránh sai số float.
- Tài liệu Swagger UI tự sinh tại `/docs`.

## Chạy local (Windows PowerShell)

Yêu cầu Python 3.12+.

```powershell
cd Personal-Expense-API
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Thay `SECRET_KEY` trong `.env` bằng chuỗi bí mật ngẫu nhiên dài tối thiểu 32
ký tự, sau đó chạy:

```powershell
uvicorn app.main:app --reload
```

- API: <http://127.0.0.1:8000>
- Swagger UI: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

SQLite database `expense_tracker.db` và các bảng được tạo tự động khi ứng dụng
khởi động lần đầu.

## Kiểm thử và lint

```powershell
python -m pytest
python -m ruff check app tests
```

## Cấu hình

| Biến | Ý nghĩa | Mặc định |
|---|---|---|
| `APP_NAME` | Tên hiển thị trong OpenAPI | `Personal Expense API` |
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./expense_tracker.db` |
| `SECRET_KEY` | Bí mật ký access token (>= 32 ký tự) | Bắt buộc cho đăng nhập |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Thời hạn access token | `30` |

Không commit `.env` hoặc database cục bộ lên GitHub.

## Thiết kế và API

- [Đặc tả API](docs/api-specification.md)
- [Thiết kế cơ sở dữ liệu](docs/database-design.md)
- [Kiến trúc](docs/architecture.md)
