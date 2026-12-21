# TicketDesk – Hệ thống tiếp nhận và xử lý yêu cầu hỗ trợ nội bộ

## 1. Thông tin dự án

- **Dự án:** Capstone – TicketDesk
- **Đơn vị thực tập:** Công ty Rainscale Việt Nam
- **Đơn vị theo dõi:** Trường Đại học Sư phạm Kỹ thuật
- **Mô tả:** Xây dựng hệ thống tiếp nhận, quản lý và xử lý các yêu cầu hỗ trợ nội bộ, giúp tối ưu quy trình trao đổi, phân công công việc và theo dõi tiến độ xử lý ticket.

---

## 2. Chức năng chính

### 2.1. Quản lý người dùng và phân quyền
- Hỗ trợ 3 vai trò: **Khách hàng (`customer`)**, **Nhân viên hỗ trợ (`agent`)**, **Quản lý (`manager`)**.
- Phân quyền truy cập và thao tác dựa trên vai trò (RBAC), chống lỗ hổng IDOR.

### 2.2. Quản lý vòng đời Ticket
- Tạo, chỉnh sửa, phân công (kèm khóa dòng `select_for_update`), đổi trạng thái (`Mới` → `Đang xử lý` → `Đã giải quyết` → `Đã đóng`).
- Trao đổi bình luận (hỗ trợ ghi chú nội bộ cho Agent/Manager) và lưu trữ lịch sử thay đổi (`TicketHistory`).

### 2.3. Quản lý tệp đính kèm
- Hỗ trợ tải lên tài liệu/hình ảnh (`PDF`, `PNG`, `JPG`, `JPEG`, `DOCX`), giới hạn dung lượng tối đa **10 MB**.

### 2.4. Tác vụ nền & Thông báo
- Gửi email thông báo qua **Celery + Redis** (`transaction.on_commit`, retry tự động).
- **Celery Beat** quét định kỳ 8h sáng hằng ngày để cảnh báo ticket quá hạn SLA.
- **Mailpit** (`http://localhost:8025`) để kiểm thử email ở môi trường dev.

### 2.5. Dashboard, Cache & Báo cáo
- Thống kê theo trạng thái, hiệu suất nhân viên, cảnh báo SLA (kèm **Redis Cache**).
- Xuất báo cáo Excel (`.xlsx`) đồng bộ hoặc chạy nền (`?async=true`).

### 2.6. Giao diện Web (Django Template + Bootstrap 5 + HTMX)
- 5 màn hình chính responsive: Đăng nhập/Đăng ký, Danh sách ticket (tìm kiếm/lọc động HTMX), Tạo ticket, Chi tiết ticket (đổi trạng thái/phân công HTMX), Bảng điều hành quản lý (Fetch API).

### 2.7. REST API & Tài liệu
- Xác thực **JWT** (`djangorestframework-simplejwt` với token rotation & blacklist).
- Phân trang, lọc (`django-filter`), tìm kiếm, sắp xếp.
- Tài liệu API tự động với **Swagger UI** & **Redoc**, kèm collection mẫu [`bruno_collection.json`](bruno_collection.json).

---

## 3. Công nghệ sử dụng

| Nhóm | Công nghệ |
|---|---|
| Backend | Python 3.12, Django, Django REST Framework, Gunicorn |
| Database | PostgreSQL 15/16 |
| Message Broker / Cache | Redis 7 |
| Background Tasks | Celery, Celery Beat |
| Frontend | Django Templates, Bootstrap 5, HTMX 2.0, Fetch API |
| Containerization & Proxy | Docker (multi-stage `uv`), Docker Compose, Nginx |
| CI/CD | GitHub Actions (Ruff, Mypy, Pytest, GHCR, Auto-deploy SSH) |
| Monitoring & Error Tracking | Sentry, `/healthz/` endpoint |

---

## 4. Hướng dẫn chạy dự án (Local / Docker)

### Cách 1: Chạy toàn bộ hệ thống bằng Docker Compose (Khuyên dùng)
```bash
cp .env.example .env
docker compose up -d --build
```
- **Web App:** `http://localhost:8000`
- **Bảng điều hành quản lý:** `http://localhost:8000/tickets/stats/`
- **Swagger UI:** `http://localhost:8000/api/docs/`
- **Redoc:** `http://localhost:8000/api/redoc/`
- **Mailpit (Email dev):** `http://localhost:8025`

Nạp dữ liệu mẫu (tùy chọn):
```bash
docker compose exec web python manage.py seed_data
docker compose exec web python manage.py seed_tickets --count 10000
```

### Cách 2: Chạy môi trường phát triển bằng `uv`
```bash
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

---

## 5. Tài liệu API (`/api/v1/`)

- **Swagger UI:** `http://localhost:8000/api/docs/`
- **OpenAPI Schema:** `http://localhost:8000/api/schema/`
- **Bruno / Postman Collection:** Import trực tiếp file [`bruno_collection.json`](bruno_collection.json).

Các nhóm endpoint chính:
- `POST /api/v1/auth/register`, `/login`, `/token/refresh`, `/logout`
- `GET /api/v1/users`, `PUT /api/v1/users/{id}/role`, `PATCH /api/v1/users/{id}/status`
- `GET/POST /api/v1/tickets`, `GET/PATCH /api/v1/tickets/{id}`, `PATCH /api/v1/tickets/{id}/assign`, `/status`
- `GET/POST /api/v1/tickets/{ticket_id}/comments`, `POST /api/v1/attachments`, `GET /api/v1/tickets/{ticket_id}/history`
- `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`
- `GET /api/v1/dashboard/stats`, `/sla-warnings`, `GET /api/v1/reports/tickets/export`
- `GET /api/v1/categories`, `/priorities`

---

## 6. Kiểm thử & Chất lượng code

```bash
uv run ruff check apps tests config
uv run ruff format --check apps tests config
uv run mypy apps
uv run pytest --cov=apps --cov-report=term-missing
```

---

## 7. Vận hành & Production

Xem chi tiết quy trình deploy, rollback, giám sát Sentry, xem log và backup/khôi phục dữ liệu tại [`docs/RUNBOOK.md`](docs/RUNBOOK.md).
