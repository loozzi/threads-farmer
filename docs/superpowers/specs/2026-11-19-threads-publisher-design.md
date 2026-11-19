# Threads Publisher — năng lực đăng bài & tương tác cho agent

Ngày: 2026-11-19 · Trạng thái: chờ duyệt

## 1. Mục đích

Người dùng muốn xây một **nhân vật ảo** (virtual creator) do agent điều khiển, sống trên Threads:
đăng bài, trò chuyện, xây dựng hình ảnh bản thân; link affiliate chỉ xuất hiện tự nhiên khi phù hợp —
**không** phải bot spam link.

Hệ thống hiện tại chỉ **đọc** Threads (`ThreadsCrawler`) và **lên ý tưởng** (planning graph).
Spec này bổ sung lớp **năng lực ghi/tương tác**. *Hành vi* (khi nào đăng, trả lời ai, nói gì,
có cần người duyệt không) **được quyết định ở giai đoạn sau** và nằm ngoài phạm vi.

## 2. Mục tiêu / Không mục tiêu / Phản mục tiêu

**Mục tiêu**
- Kết nối một tài khoản Threads (trong bảng `accounts`) với Threads API chính thức của Meta.
- Các năng lực: đăng bài (text, ảnh, carousel), reply, quote, repost, xoá bài; đọc reply/conversation
  của bài mình; ẩn/hiện reply; đọc mentions; tìm theo keyword; đọc insights; xem hạn mức đăng.
- Mỗi năng lực dùng được qua **hai cửa**: LangChain tool (cho agent sau này) và endpoint FastAPI
  (để test tay ở `/docs`).
- Kiến trúc cho phép **thêm backend cookie (hướng C)** sau này mà không sửa tool/endpoint.

**Không mục tiêu**
- Logic hành vi / lịch đăng / vòng lặp tự động / hàng chờ duyệt.
- Persona, prompt cho nhân vật.
- Backend cookie (chỉ chừa chỗ).
- Webhooks realtime (polling qua API đủ cho giai đoạn này).
- UI React (chỉ cần endpoint; UI làm sau).

**Phản mục tiêu** (dù chạy được vẫn coi là thất bại)
- Access token bị lộ qua API response hoặc log.
- Tài khoản bị khoá do vượt rate limit vì không kiểm tra hạn mức.
- Tool/endpoint gắn chặt vào Meta API khiến thêm backend cookie phải viết lại.

## 3. Ràng buộc (từ Meta Threads API)

> Builder cần đối chiếu lại docs hiện hành tại https://developers.facebook.com/docs/threads khi code.

- Base URL: `https://graph.threads.net/v1.0`.
- Cần tạo Meta app với use case "Access the Threads API". Dùng cá nhân: để app ở **development mode**
  và thêm tài khoản agent làm **Threads Tester** — không cần App Review.
- Scopes: `threads_basic` (bắt buộc), `threads_content_publish`, `threads_manage_replies`,
  `threads_read_replies`, `threads_manage_mentions`, `threads_manage_insights`,
  `threads_keyword_search`, `threads_delete`.
  - Lưu ý: chưa qua review thì keyword search có thể chỉ trả về bài của chính mình.
- Đăng bài 2 bước: `POST /{user_id}/threads` tạo container → `POST /{user_id}/threads_publish`
  với `creation_id`. Media (ảnh/video) cần chờ container xử lý xong (poll `GET /{container_id}?fields=status`).
- Reply = tạo container với `reply_to_id`. Quote = `quote_post_id`.
- Giới hạn: text ≤ 500 ký tự; ~250 bài và ~1000 reply / 24h (kiểm tra qua
  `GET /{user_id}/threads_publishing_limit`).
- Token: short-lived (1h) → đổi sang long-lived (60 ngày) qua `th_exchange_token`;
  refresh qua `th_refresh_token` (token phải ≥ 24h tuổi và chưa hết hạn).
- OAuth redirect URI phải là HTTPS.

## 4. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| **A. Tự viết client Threads API chính thức** ✅ | Module mới, gọi HTTP trực tiếp | Ổn định, ít rủi ro khoá, kiểm soát hoàn toàn. Không có like/follow. |
| B. Bọc thư viện `threadspipepy` | Như A nhưng dùng lib | Ít code client hơn nhưng phụ thuộc lib nhỏ 1 người duy trì; phần tool/endpoint/token vẫn phải tự làm. |
| C. Mở rộng `ThreadsCrawler` dùng cookie | GraphQL nội bộ | Có like/follow, tận dụng cookie sẵn; endpoint hay vỡ, rủi ro khoá cao nhất. |

**Người dùng chọn A**, với yêu cầu tương lai có thể thêm module theo hướng C.

## 5. Thiết kế

### 5.1 Cấu trúc module

```
src/publisher/
  __init__.py
  base.py              # ThreadsPublisher (Protocol) + kiểu dữ liệu chung + exceptions
  factory.py           # get_publisher(account) -> ThreadsPublisher
  service.py           # nghiệp vụ: lấy account, đảm bảo token còn hạn, gọi publisher
  official/
    __init__.py
    client.py          # OfficialThreadsClient: HTTP thô tới graph.threads.net
    auth.py            # OAuth URL, đổi code, đổi long-lived, refresh
    publisher.py       # OfficialPublisher(ThreadsPublisher) dùng client
    schemas.py         # Pydantic cho response của Meta
  # cookie/            # (tương lai — hướng C)
src/agents/tools/
  threads_tools.py     # LangChain tools, gọi qua service
src/api/routers/
  threads.py           # endpoint /api/v1/threads/...
  threads_auth.py      # endpoint OAuth /api/v1/threads/auth/...
```

### 5.2 Giao diện chung (điểm mở rộng cho hướng C)

`base.py` định nghĩa `ThreadsPublisher` (typing `Protocol`) với các method:

- `publish_text(text, link_attachment=None) -> PublishedPost`
- `publish_image(image_url, text=None) -> PublishedPost`
- `publish_carousel(image_urls, text=None) -> PublishedPost`
- `reply(to_post_id, text, image_url=None) -> PublishedPost`
- `quote(post_id, text) -> PublishedPost`
- `repost(post_id) -> PublishedPost`
- `delete(post_id) -> None`
- `get_my_posts(limit, cursor) -> Page[ThreadsPost]`
- `get_replies(post_id, limit, cursor) -> Page[ThreadsPost]`  (reply trực tiếp)
- `get_conversation(post_id, limit, cursor) -> Page[ThreadsPost]` (toàn bộ cây)
- `hide_reply(reply_id, hide: bool) -> None`
- `get_mentions(limit, cursor) -> Page[ThreadsPost]`
- `search(query, limit) -> list[ThreadsPost]`
- `get_post_insights(post_id) -> dict[str, int]`
- `get_account_insights() -> dict[str, int]`
- `get_publishing_limit() -> PublishingLimit`
- `like(post_id)`, `follow(user_id)` — **có trong interface**; `OfficialPublisher` raise
  `CapabilityNotSupported`. Backend cookie sau này sẽ implement.

Kiểu dữ liệu chung (`PublishedPost`, `ThreadsPost`, `Page`, `PublishingLimit`) là Pydantic, độc lập
với backend. Đây là **kiểu thứ tư** tên gần giống `Post` — đặt trong `src/publisher/base.py`, không
trộn với `src/crawler/.../threads.py`, `src/agents/schemas/post.py`, `src/models/post.py`.

Exceptions: `PublisherError` (gốc), `AuthExpired`, `RateLimited`, `CapabilityNotSupported`,
`ThreadsApiError(code, message)`.

`factory.get_publisher(account)` chọn backend theo cột `accounts.backend`
(`"official"` mặc định; `"cookie"` dành cho tương lai).

### 5.3 Client chính thức

- Dùng `httpx.Client` (sync) — `httpx` đã có trong lockfile; thêm vào dependency trực tiếp.
  Timeout mặc định 30s; hỗ trợ proxy tuỳ chọn giống crawler.
- Một hàm `_request(method, path, params/data)` chung: gắn `access_token`, parse lỗi Meta
  (`error.code`, `error.message`) → map sang exceptions (token hết hạn → `AuthExpired`;
  rate limit → `RateLimited`).
- Media: sau khi tạo container ảnh/video/carousel, poll `status` mỗi 3s tối đa 60s
  (`FINISHED` → publish; `ERROR`/timeout → raise). Text post publish ngay.
- Validate trước khi gọi: text ≤ 500 ký tự, carousel 2–20 item.
- Không log access token; khi log URL thì che tham số `access_token`.

### 5.4 Token & tài khoản

Migration Alembic thêm vào `accounts`:

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `backend` | String(20), default `"official"` | chọn publisher |
| `threads_user_id` | String(64), nullable | id Threads của tài khoản |
| `access_token` | Text, nullable | long-lived token |
| `token_expires_at` | DateTime, nullable | |
| `token_refreshed_at` | DateTime, nullable | |

Cách đưa token vào (hỗ trợ cả hai):
1. **Dán tay**: `POST /api/v1/threads/auth/{account_id}/token` nhận token (lấy từ
   "User Token Generator" trong Meta dashboard). Nếu là short-lived thì đổi sang long-lived;
   gọi `GET /me?fields=id,username` để lưu `threads_user_id` và kiểm tra username khớp.
2. **OAuth**: `GET /api/v1/threads/auth/{account_id}/url` trả link authorize (state = account_id
   ký HMAC bằng app secret); `GET /api/v1/threads/auth/callback` đổi code → long-lived → lưu.
   Dùng được khi có HTTPS (ngrok, domain).

Refresh: `service.ensure_token(account)` được gọi trước mỗi thao tác — nếu token còn < 7 ngày
và ≥ 24h tuổi thì refresh và lưu. Thêm script `uv run python -m scripts.refresh_tokens`
để refresh hàng loạt (chạy bằng cron nếu muốn).

**Bảo mật**: `AccountResponse` **không** trả `access_token`; thay bằng `has_token: bool`
và `token_expires_at`. (Cookie hiện đang bị trả ra trong `AccountResponse` — giữ nguyên để không
phá UI hiện có, ghi nhận là nợ kỹ thuật.)

Config mới trong `src/core/config.py` / `.env.example`:
`THREADS_APP_ID`, `THREADS_APP_SECRET`, `THREADS_REDIRECT_URI`, `THREADS_API_VERSION="v1.0"`.

### 5.5 Service

`src/publisher/service.py` là nơi duy nhất tool và endpoint gọi vào:

```python
with db_session() as db:
    svc = PublisherService(db)
    post = svc.for_account(account_id).publish_text("...")
```

`for_account` load `Account`, kiểm tra `status == "active"`, `ensure_token`, trả publisher từ factory.
Sau khi đăng bài gốc thành công, tăng `accounts.post_count`.

Nếu đăng từ một `Idea` (`POST /threads/{account_id}/publish-idea/{idea_id}`): đăng `idea.content`
(+ ảnh đầu tiên trong `image_candidates` nếu có), set `is_executed=True`, `executed_at=now`.

### 5.6 LangChain tools

`src/agents/tools/threads_tools.py`: hàm `build_threads_tools(account_id) -> list[BaseTool]` trả các
tool đã bind sẵn tài khoản (agent không tự chọn account): `threads_publish_post`, `threads_reply`,
`threads_quote`, `threads_repost`, `threads_get_my_posts`, `threads_get_replies`,
`threads_get_mentions`, `threads_search`, `threads_get_insights`, `threads_hide_reply`,
`threads_get_publishing_limit`.
`delete` **không** đưa vào tool cho agent ở giai đoạn này (chỉ có endpoint).
Tool trả về chuỗi/JSON ngắn gọn cho LLM; lỗi được bắt và trả thành thông báo lỗi dạng text
(không raise) để agent tự xử lý.

### 5.7 Endpoints

Router `threads.py`, prefix `/api/v1/threads/{account_id}`:
`POST /posts` (text|image|carousel), `POST /posts/{post_id}/reply`, `POST /posts/{post_id}/quote`,
`POST /posts/{post_id}/repost`, `DELETE /posts/{post_id}`, `GET /posts`, `GET /posts/{post_id}/replies`,
`GET /posts/{post_id}/conversation`, `POST /replies/{reply_id}/hide` (body `{hide: bool}`),
`GET /mentions`, `GET /search?q=`, `GET /posts/{post_id}/insights`, `GET /insights`,
`GET /publishing-limit`, `POST /publish-idea/{idea_id}`.

Map exceptions → HTTP: `AuthExpired` 401, `RateLimited` 429, `CapabilityNotSupported` 501,
`ThreadsApiError` 502, account không tồn tại 404, account không active 409.

### 5.8 Kiểm thử

Hiện repo chưa có test. Thêm `pytest` + `respx` (mock httpx) vào dev dependencies, thư mục `tests/`:
- client: tạo container + publish, poll media, map lỗi, che token trong log, validate độ dài.
- auth: đổi token, refresh đúng điều kiện 24h/7 ngày.
- service: chọn backend, chặn account không active, cập nhật `post_count`, publish-idea.
- tools: trả lỗi dạng text thay vì raise.
- Smoke test thật (thủ công, có hướng dẫn trong README): đăng 1 bài text + reply chính nó bằng
  tài khoản tester.

## 6. Quyết định đã chốt (từ người dùng)

- Dùng Threads API chính thức (hướng A), viết module riêng.
- Kiến trúc phải mở rộng được sang backend cookie (hướng C) sau này.
- Giai đoạn này chỉ làm năng lực; hành vi quyết định sau.

## 7. Quyết định của tôi (người dùng có thể sửa)

- `httpx` sync thay vì `requests` (dễ chuyển async sau, test bằng `respx`).
- Hỗ trợ cả dán token tay lẫn OAuth callback.
- Refresh token lười (trước mỗi thao tác) + script hàng loạt; không chạy scheduler nền.
- Tool cho agent không có `delete`.
- Chưa hỗ trợ đăng video (chỉ text, ảnh, carousel ảnh); thêm sau nếu cần.
- Không trả `access_token` qua API.
- Bỏ qua webhooks, UI React ở giai đoạn này.

## 8. Để lại cho builder

- Tên field/metric chính xác của insights và mentions theo docs hiện hành.
- Mã lỗi cụ thể của Meta cho token hết hạn / rate limit.
- Chi tiết phân trang (cursor `after`).
