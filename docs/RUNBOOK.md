# Runbook Vận hành TicketDesk

## 1. Thông tin hệ thống
- **VPS:** Google Cloud Compute Engine (`ticketdesk-vps`, zone `asia-southeast1-a`)
- **Public IP:** `34.142.160.144`
- **User vận hành:** `deploy` (đã tắt đăng nhập `root` và mật khẩu, dùng SSH key)
- **Thư mục triển khai:** `/srv/ticketdesk`
- **Nơi lưu secrets:** `/srv/ticketdesk/.env` (trên VPS) và GitHub Repository Secrets (`VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`)
- **Registry Docker:** `ghcr.io/vinhnguyenute/tttn_ticketdesk`

---

## 2. Quy trình Deploy & Rollback
### Deploy tự động
- Khi merge Pull Request hoặc push vào nhánh `main` / `master`, GitHub Actions tự động:
  1. Chạy `ruff`, `mypy`, `pytest` với PostgreSQL.
  2. Build Docker image và đẩy lên GHCR.
  3. SSH vào VPS chạy `/srv/ticketdesk/scripts/deploy.sh`.

### Deploy thủ công trên VPS
```bash
cd /srv/ticketdesk
./scripts/deploy.sh
```

### Rollback về phiên bản trước
1. Xem commit SHA của bản ổn định trước đó trên GitHub / GHCR.
2. Chạy với biến `IMAGE_TAG`:
   ```bash
   cd /srv/ticketdesk
   IMAGE_TAG=sha-<commit-ngan> docker compose -f docker-compose.prod.yml up -d
   curl -fsS http://127.0.0.1:8000/healthz/
   ```

---

## 3. Giám sát & Xem Log
- **Health check endpoint:** `GET /healthz/` (kiểm tra kết nối PostgreSQL, trả về `{"status": "ok"}`).
- **Sentry:** Theo dõi lỗi 500/exception theo thời gian thực qua `SENTRY_DSN` trong `.env`.
- **Xem log realtime trên VPS:**
  ```bash
  cd /srv/ticketdesk
  docker compose -f docker-compose.prod.yml logs -f web celery_worker celery_beat
  ```

---

## 4. Xử lý sự cố thường gặp
| Sự cố | Nguyên nhân | Cách xử lý |
| :--- | :--- | :--- |
| **Hết ổ đĩa trên VPS** | Docker image cũ / log tích tụ | Chạy `docker system prune -af` và kiểm tra dung lượng bằng `df -h`. |
| **Redis chết / Celery không chạy task** | Container `redis` hoặc `celery_worker` dừng | Chạy `docker compose -f docker-compose.prod.yml restart redis celery_worker`. |
| **Migration lỗi khi deploy** | Xung đột schema hoặc thiếu biến môi trường | Xem log `docker compose -f docker-compose.prod.yml logs web`, rollback `IMAGE_TAG` cũ nếu cần. |

---

## 5. Backup & Khôi phục Database
- **Lịch backup tự động (Crontab 2h sáng hằng ngày):**
  ```cron
  0 2 * * * /srv/ticketdesk/scripts/backup.sh
  ```
- **Chạy backup thủ công:**
  ```bash
  /srv/ticketdesk/scripts/backup.sh
  ```
- **Khôi phục từ file backup:**
  ```bash
  cd /srv/ticketdesk
  source .env
  docker compose -f docker-compose.prod.yml exec -T db \
    pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean < /srv/backup/ticketdesk_YYYY-MM-DD.dump
  ```
- **Lần diễn tập gần nhất:** *(Ghi nhận ngày thực hiện diễn tập backup → xóa → khôi phục trên VPS)*.
