# Hướng dẫn chạy persona agent từ đầu

Làm theo thứ tự. Mỗi bước có một lệnh hoặc request để kiểm tra trước khi sang bước tiếp theo.
Chi tiết kỹ thuật xem thêm trong [README](../README.md).

## 0. Cần có

- Python 3.13 và [uv](https://docs.astral.sh/uv/)
- Docker (để chạy PostgreSQL). Không có Docker thì dùng SQLite, nhưng production nên dùng Postgres.
- Một endpoint LLM theo chuẩn OpenAI (OpenAI, hoặc proxy/custom base URL)
- Một tài khoản Threads cho mỗi persona
- Một tài khoản Meta developer (để tạo app Threads API)
- Telegram (để duyệt bản nháp)

## 1. Cài đặt

```bash
git clone git@github.com:loozzi/threads-farmer.git
cd threads-farmer
uv sync
cp .env.example .env
```

## 2. Điền `.env`

Các biến bắt buộc:

```env
# Database: giữ nguyên nếu dùng docker-compose
DATABASE_URL=postgresql://threads:threads@localhost:5432/threads_farmer

# LLM: client OpenAI, có thể trỏ base URL tới proxy của bạn
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://your-proxy.example.com/v1   # để trống nếu dùng OpenAI gốc

# Model dành cho persona
PERSONA_LLM_PROVIDER=openai
PERSONA_LLM_MODEL=gemini-advanced   # tên model mà endpoint của bạn phục vụ
PERSONA_LLM_TEMPERATURE=0.8

# Threads API (bước 5)
THREADS_APP_ID=...
THREADS_APP_SECRET=...

# Telegram (bước 7)
TELEGRAM_BOT_TOKEN=...
TELEGRAM_ADMIN_CHAT_IDS=[123456789]
```

> Không commit `.env`. Không chia sẻ `OPENAI_API_KEY`, `THREADS_APP_SECRET`, `TELEGRAM_BOT_TOKEN` hay access token Threads.

## 3. Khởi động database và chạy migration

```bash
docker compose up -d          # Postgres ở cổng 5432
uv run alembic upgrade head   # tạo toàn bộ bảng
```

Kiểm tra: lệnh `uv run alembic current` in ra một revision có kèm `(head)`.

## 4. Chạy API server

```bash
uv run python -m src.main     # http://localhost:8001/docs
```

Giữ terminal này mở. Các bước sau gọi API qua Swagger tại `/docs` hoặc bằng `curl`.

Tùy chọn: chạy giao diện web bằng `cd src/view && npm install && npm run dev` (cổng 5173).

## 5. Kết nối tài khoản Threads

**5.1. Tạo Meta app** tại [developers.facebook.com/apps](https://developers.facebook.com/apps):

- Chọn use case **Access the Threads API**.
- Bật đủ các scope: `threads_basic`, `threads_content_publish`, `threads_manage_replies`, `threads_read_replies`, `threads_manage_mentions`, `threads_manage_insights`, `threads_keyword_search`, `threads_delete`.
- Copy *Threads app ID* và *Threads app secret* vào `.env`, rồi khởi động lại API server.

**5.2. Thêm tài khoản làm tester**

- Vào *App roles → Roles → Add people → Threads Tester* và nhập username Threads.
- Trên app Threads của tài khoản đó, vào *Settings → Account → Website permissions → Invites* và chấp nhận lời mời.

App để ở Development mode, dùng cá nhân thì không cần App Review.

**5.3. Tạo account trong hệ thống** (`username` phải trùng handle Threads):

```bash
curl -X POST localhost:8001/api/v1/accounts \
  -H 'Content-Type: application/json' \
  -d '{"username": "ten_threads_cua_ban", "backend": "official"}'
# → ghi lại "id" (account_id)
```

**5.4. Gắn token**: lấy token từ *User Token Generator* trong dashboard của app, rồi gửi lên:

```bash
curl -X POST localhost:8001/api/v1/threads/auth/<account_id>/token \
  -H 'Content-Type: application/json' \
  -d '{"access_token": "<token>", "long_lived": false}'
```

`long_lived: false` đổi token ngắn hạn thành token 60 ngày. Server kiểm tra token có đúng username không, và không bao giờ trả token về trong response.

**5.5. Kiểm tra**:

```bash
curl localhost:8001/api/v1/threads/<account_id>/publishing-limit
```

Nếu trả về quota (chưa có bài đăng thật nào) thì đã kết nối xong.

## 6. Tạo persona

```bash
curl -X POST localhost:8001/api/v1/personas \
  -H 'Content-Type: application/json' \
  -d '{
    "account_id": <account_id>,
    "core_prompt": "Bạn là Linh, 26 tuổi, dân văn phòng ở Sài Gòn, mê skincare tối giản. Viết ngắn, thân mật, hay tự giễu, không dùng hashtag.",
    "niche_keywords": ["skincare", "kem chống nắng", "da dầu"],
    "sensitive_topics": ["chính trị", "tôn giáo"]
  }'
# → ghi lại "id" (persona_id)
```

`core_prompt` là giọng văn do bạn viết; agent không bao giờ sửa được phần này. Các trường khác đều có giá trị mặc định (giờ hoạt động 07:00–23:00, giới hạn số bài mỗi ngày, v.v.; xem bảng Guards trong README).

Gắn các sản phẩm affiliate mà persona được phép giới thiệu. Sản phẩm phải có sẵn trong bảng `products`: thêm qua `POST /api/v1/products`, hoặc chạy `uv run python -m scripts.seed_products` để có dữ liệu mẫu.

```bash
curl -X PUT localhost:8001/api/v1/personas/<persona_id>/products \
  -H 'Content-Type: application/json' -d '{"product_ids": [1, 2]}'
```

## 7. Cài bot Telegram

1. Nhắn `/newbot` cho [@BotFather](https://t.me/BotFather), rồi copy token vào `TELEGRAM_BOT_TOKEN`.
2. Nhắn một tin bất kỳ cho bot vừa tạo.
3. Mở `https://api.telegram.org/bot<TOKEN>/getUpdates`, lấy `message.chat.id` và điền vào `TELEGRAM_ADMIN_CHAT_IDS=[<chat_id>]` (có thể điền nhiều id).

## 8. Chạy

Mở 3 terminal (hoặc dùng systemd/tmux/pm2):

```bash
uv run python -m src.main                  # API (nếu chưa chạy)
uv run python -m src.telegram_bot          # bot duyệt bản nháp
uv run python -m src.persona_agent.runner  # chạy mọi persona chưa bị pause
```

Chỉ chạy **một** runner. Runner thứ hai sẽ tự thoát nhờ lock, nên không có chuyện đăng trùng.

Theo dõi:

- `/status` trên Telegram: số hành động hôm nay của từng persona.
- `GET /api/v1/personas/<id>/actions`: lịch sử hành động, kể cả các lần bị guard từ chối (`refused`).
- Bài có link hoặc sản phẩm sẽ được gửi về Telegram kèm 3 nút **✅ Duyệt / ✏️ Sửa / 🗑 Bỏ**. Bạn cũng có thể duyệt qua `GET /api/v1/approvals` và `POST /api/v1/approvals/<id>/approve`.

## 9. Bảo trì

Gia hạn token Threads mỗi ngày bằng cron:

```cron
0 3 * * * cd /path/to/threads-farmer && uv run python -m scripts.refresh_tokens
```

Persona tự pause khi token hết hạn, khi gặp 3 lỗi API liên tiếp, hoặc khi 5 lần wake liên tiếp đều lỗi. Khi đó bạn nhận cảnh báo trên Telegram. Sửa nguyên nhân xong thì bật lại bằng `/resume <username>`, hoặc `PATCH /api/v1/personas/<id>` với body `{"paused": false}`.

Muốn tạm dừng một persona: `/pause <username>`.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân / cách xử lý |
|---|---|
| `alembic upgrade` không kết nối được DB | Postgres chưa chạy (`docker compose ps`) hoặc `DATABASE_URL` sai |
| Gắn token báo sai username | `accounts.username` khác handle Threads của token |
| Đăng bài lỗi `AuthExpired` | Token hết hạn: gắn lại token (bước 5.4) rồi `/resume` |
| Bot không gửi tin | Sai `TELEGRAM_BOT_TOKEN`, chưa nhắn cho bot lần nào, hoặc chat id chưa có trong `TELEGRAM_ADMIN_CHAT_IDS` |
| Persona không làm gì | Đang ngoài giờ hoạt động, đã hết budget trong ngày, hoặc đang bị pause: xem `GET /api/v1/personas/<id>` và `/actions` |
| Runner thoát ngay | Đang có một runner khác giữ lock |
| Lỗi LLM 401/404 | Sai `OPENAI_API_KEY`, sai `OPENAI_BASE_URL`, hoặc `PERSONA_LLM_MODEL` không có trên endpoint |
