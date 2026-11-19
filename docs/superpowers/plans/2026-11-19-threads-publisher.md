# Threads Publisher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cho agent năng lực đăng bài và tương tác trên Threads qua Threads API chính thức, dùng được qua LangChain tools và endpoint FastAPI.

**Architecture:** Module `src/publisher/` với interface `ThreadsPublisher` (Protocol) độc lập backend; backend đầu tiên `official/` gọi `graph.threads.net` bằng `httpx`. `PublisherService` là điểm vào duy nhất cho tools và endpoints: load account, đảm bảo token, kiểm tra hạn mức, chọn backend qua factory. Backend cookie (hướng C) sau này chỉ cần thêm `src/publisher/cookie/` + một nhánh trong factory.

**Tech Stack:** Python ≥3.10, httpx (sync), pydantic v2, SQLAlchemy 2, Alembic, FastAPI, langchain-core tools, pytest + respx.

**Spec:** `docs/superpowers/specs/2026-11-19-threads-publisher-design.md`

## Global Constraints

- Base URL Graph: `https://graph.threads.net/v1.0` (version từ `settings.THREADS_API_VERSION`, mặc định `"v1.0"`). Endpoint token không có version: `https://graph.threads.net/oauth/access_token`, `https://graph.threads.net/access_token`, `https://graph.threads.net/refresh_access_token`. Authorize: `https://threads.net/oauth/authorize`.
- Text ≤ 500 ký tự (`len(text)` trên `str`); carousel 2–20 ảnh.
- Poll container media mỗi 3s, tối đa 60s.
- Refresh token khi còn < 7 ngày hạn **và** đã ≥ 24h kể từ lần cấp/refresh. Long-lived token = 60 ngày.
- Không bao giờ trả `access_token` qua API response; không log token (che `access_token=***`).
- Không đăng video. Không có tool `delete` cho agent.
- Ba kiểu `Post` cũ không được đụng; kiểu mới tên `ThreadsPost` nằm trong `src/publisher/base.py`.
- Code mới: comment/message lỗi tiếng Việt được, tên định danh tiếng Anh (theo style repo).
- Chạy test: `uv run pytest`.

## Review Focus

1. **Token thiếu/hết hạn giữa chừng** — account chưa kết nối hoặc Meta trả lỗi code 190 → endpoint 401 với message rõ ("chưa kết nối"/"token hết hạn"), tool trả text lỗi, không 500. (Task 2, 6, 8)
2. **Hết hạn mức đăng** — `quota_usage >= quota_total` → `RateLimited` *trước khi* gọi tạo container; reply dùng `reply_quota_usage`/`reply_config`. (Task 6)
3. **Đăng lại Idea đã đăng** — `is_executed=True` → 409, không tạo bài trùng. (Task 6)
4. **Datetime naive vs aware** — SQLite trả datetime naive; `ensure_token` phải coi naive là UTC, không crash khi so sánh. (Task 6)
5. **Container media lỗi/treo** — status `ERROR`/`EXPIRED` hoặc quá 60s → `ThreadsApiError` có `error_message` của Meta, không publish. (Task 3)

---

## File map

| File | Trách nhiệm |
|---|---|
| `src/publisher/base.py` | Kiểu dữ liệu chung, exceptions, `ThreadsPublisher` Protocol |
| `src/publisher/official/client.py` | HTTP thô + map lỗi + che token |
| `src/publisher/official/publisher.py` | `OfficialPublisher` cài đặt Protocol |
| `src/publisher/official/auth.py` | OAuth URL, state ký HMAC, đổi/refresh token |
| `src/publisher/factory.py` | `get_publisher(account)` |
| `src/publisher/service.py` | `PublisherService` |
| `src/agents/tools/threads_tools.py` | LangChain tools |
| `src/api/routers/threads.py`, `threads_auth.py`, `src/api/schemas/threads.py` | Endpoints |
| `alembic/versions/<rev>_add_threads_token_to_accounts.py` | Migration |
| `scripts/refresh_tokens.py` | Refresh hàng loạt |
| `tests/...` | Test |

---

### Task 1: Hạ tầng test, config, kiểu dữ liệu chung

**Files:**
- Modify: `pyproject.toml` (thêm `httpx` vào dependencies; `[dependency-groups] dev = ["pytest", "respx"]`; `[tool.pytest.ini_options] testpaths = ["tests"]`)
- Modify: `src/core/config.py`, `.env.example` (thêm `THREADS_APP_ID: str = ""`, `THREADS_APP_SECRET: str = ""`, `THREADS_REDIRECT_URI: str = ""`, `THREADS_API_VERSION: str = "v1.0"`)
- Create: `src/publisher/__init__.py`, `src/publisher/official/__init__.py`, `src/publisher/base.py`
- Create: `tests/__init__.py`, `tests/conftest.py`, `tests/publisher/__init__.py`, `tests/publisher/test_base.py`

**Interfaces:**
- Produces (`src/publisher/base.py`):
  - `class ThreadsPost(BaseModel)`: `id: str`, `text: str | None = None`, `username: str | None = None`, `permalink: str | None = None`, `timestamp: datetime | None = None`, `media_type: str | None = None`, `media_url: str | None = None`, `has_replies: bool | None = None`, `replied_to_id: str | None = None`, `root_post_id: str | None = None`, `is_reply: bool | None = None`, `hide_status: str | None = None`
  - `class PublishedPost(BaseModel)`: `id: str`, `permalink: str | None = None`
  - `class Page(BaseModel, Generic[T])`: `items: list[T]`, `next_cursor: str | None = None`
  - `class PublishingLimit(BaseModel)`: `post_used: int`, `post_total: int`, `reply_used: int`, `reply_total: int`; properties `posts_left: int`, `replies_left: int`
  - Exceptions: `PublisherError(Exception)`; con: `AuthExpired`, `RateLimited`, `CapabilityNotSupported`, `ThreadsApiError(code: int | None, message: str)`, `AccountNotFound`, `AccountInactive`, `IdeaNotFound`, `IdeaAlreadyExecuted`, `ValidationFailed`
  - `class ThreadsPublisher(Protocol)` — đúng các method ở spec §5.2 với kiểu trên: `publish_text(text: str, link_attachment: str | None = None) -> PublishedPost`, `publish_image(image_url: str, text: str | None = None)`, `publish_carousel(image_urls: list[str], text: str | None = None)`, `reply(to_post_id: str, text: str, image_url: str | None = None)`, `quote(post_id: str, text: str)`, `repost(post_id: str)` (tất cả `-> PublishedPost`); `delete(post_id: str) -> None`; `get_my_posts(limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]`; `get_replies(...)`, `get_conversation(...)` cùng chữ ký có `post_id` đầu; `hide_reply(reply_id: str, hide: bool = True) -> None`; `get_mentions(limit, cursor) -> Page[ThreadsPost]`; `search(query: str, limit: int = 25) -> list[ThreadsPost]`; `get_post_insights(post_id: str) -> dict[str, int]`; `get_account_insights() -> dict[str, int]`; `get_publishing_limit() -> PublishingLimit`; `like(post_id: str) -> None`; `follow(user_id: str) -> None`
- Produces (`tests/conftest.py`): fixture `db` — SQLAlchemy `Session` trên `sqlite://` in-memory (`StaticPool`), `Base.metadata.create_all` với `import src.models`.

- [ ] **Step 1: Write failing test** `tests/publisher/test_base.py`
  - `test_publishing_limit_left`: `PublishingLimit(post_used=240, post_total=250, reply_used=1000, reply_total=1000)` → `posts_left == 10`, `replies_left == 0`.
  - `test_errors_share_base`: mỗi exception ở trên `issubclass(..., PublisherError)`; `ThreadsApiError(190, "x").code == 190`.
  - `test_page_generic`: `Page[ThreadsPost](items=[ThreadsPost(id="1")]).next_cursor is None`.
- [ ] **Step 2:** `uv sync && uv run pytest tests/publisher/test_base.py -v` → FAIL (ImportError).
- [ ] **Step 3:** Implement các file trên.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(publisher): add base types, config and test setup`.

---

### Task 2: `OfficialThreadsClient` — HTTP thô và map lỗi

**Files:**
- Create: `src/publisher/official/client.py`
- Test: `tests/publisher/official/test_client.py` (+ `__init__.py`)

**Interfaces:**
- Consumes: exceptions từ Task 1.
- Produces:
  - `class OfficialThreadsClient(access_token: str, *, base_url: str | None = None, proxy: str | None = None, timeout: float = 30.0)`; `base_url` mặc định `f"https://graph.threads.net/{settings.THREADS_API_VERSION}"`.
  - `get(path: str, params: dict | None = None) -> dict`, `post(path: str, data: dict | None = None) -> dict`, `delete(path: str) -> dict`, `close() -> None`; context manager.
  - Mọi request gắn `access_token` vào query params.
  - `redact(url: str) -> str` (hàm module-level): thay giá trị `access_token=...` bằng `***`.

Map lỗi (body Meta dạng `{"error": {"code", "message", "error_subcode"}}`):
- `code == 190` hoặc HTTP 401 → `AuthExpired`
- `code in {4, 17, 32, 613}` hoặc HTTP 429 → `RateLimited`
- lỗi khác / non-JSON → `ThreadsApiError(code, message)`
- `httpx.TransportError` → `ThreadsApiError(None, str(e))`

Log ở mức debug `method redact(url) status`, dùng `src.core.logger` nếu có hàm `get_logger`, nếu không thì `logging.getLogger(__name__)`.

- [ ] **Step 1: Write failing tests** (dùng `respx.mock(base_url="https://graph.threads.net/v1.0")`)
  - `test_get_sends_token`: route `GET /me` trả `{"id": "1"}`; `client.get("/me", {"fields": "id"})` == `{"id": "1"}`; request bắt được có `access_token=TKN` trong params.
  - `test_error_190_raises_auth_expired`: trả 400 `{"error": {"code": 190, "message": "expired"}}` → `pytest.raises(AuthExpired)`.
  - `test_rate_limit_codes`: tham số hoá `[4, 17, 32, 613]` → `RateLimited`.
  - `test_other_error`: code 100 → `ThreadsApiError` với `.code == 100`, `.message == "bad"`.
  - `test_transport_error`: route `side_effect=httpx.ConnectError("x")` → `ThreadsApiError`.
  - `test_redact`: `redact("https://x/me?fields=id&access_token=SECRET")` không chứa `SECRET`, có `access_token=***`.
  - `test_token_not_in_logs(caplog)`: `caplog.set_level(DEBUG)`, gọi `get` → `"TKN" not in caplog.text`.
- [ ] **Step 2:** `uv run pytest tests/publisher/official/test_client.py -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(publisher): add official threads http client`.

---

### Task 3: `OfficialPublisher`

**Files:**
- Create: `src/publisher/official/publisher.py`
- Test: `tests/publisher/official/test_publisher.py`

**Interfaces:**
- Consumes: `OfficialThreadsClient`, kiểu và exceptions Task 1.
- Produces: `class OfficialPublisher(client: OfficialThreadsClient, user_id: str, *, poll_interval: float = 3.0, poll_timeout: float = 60.0, sleep: Callable[[float], None] = time.sleep)` thoả `ThreadsPublisher`.

Mapping Meta (builder đối chiếu docs hiện hành):
- Fields bài: `POST_FIELDS = "id,text,username,permalink,timestamp,media_type,media_url,has_replies,is_reply,hide_status,replied_to,root_post"`; `replied_to.id` → `replied_to_id`, `root_post.id` → `root_post_id`. Phân trang: `paging.cursors.after` → `next_cursor` (chỉ khi có `paging.next`).
- Tạo container: `POST /{user_id}/threads` với `media_type` ∈ `TEXT|IMAGE|CAROUSEL`, `text`, `image_url`, `reply_to_id`, `quote_post_id`, `link_attachment`; item carousel: `media_type=IMAGE, image_url, is_carousel_item=true`; cha: `media_type=CAROUSEL, children="id1,id2"`.
- Poll (chỉ khi có ảnh): `GET /{container_id}` `fields=status,error_message`; `FINISHED` → tiếp; `ERROR`/`EXPIRED` → `ThreadsApiError(None, error_message)`; hết `poll_timeout` → `ThreadsApiError(None, "container timeout")`.
- Publish: `POST /{user_id}/threads_publish` `creation_id` → `{"id"}`; sau đó `GET /{id}` `fields=permalink` để điền `permalink` (lỗi ở bước này thì bỏ qua, permalink=None).
- `repost`: `POST /{post_id}/repost` → `{"id"}`. `delete`: `DELETE /{post_id}`.
- `get_my_posts`: `GET /{user_id}/threads`; `get_replies`: `GET /{post_id}/replies`; `get_conversation`: `GET /{post_id}/conversation`; `get_mentions`: `GET /{user_id}/mentions`; `search`: `GET /keyword_search` `q`, `search_type=TOP`.
- `hide_reply`: `POST /{reply_id}/manage_reply` `hide=true|false`.
- Insights bài: `GET /{post_id}/insights` `metric=views,likes,replies,reposts,quotes,shares`; tài khoản: `GET /{user_id}/threads_insights` `metric=views,likes,replies,reposts,quotes,followers_count`. Kết quả `data[]` → `{name: values[0].value}` hoặc `total_value.value`.
- Hạn mức: `GET /{user_id}/threads_publishing_limit` `fields=quota_usage,config,reply_quota_usage,reply_config` → `data[0]`.
- Validate trước khi gọi mạng: text rỗng (cho `publish_text`/`reply`/`quote`) hoặc > 500 → `ValidationFailed`; carousel ngoài 2–20 → `ValidationFailed`.
- `like`, `follow` → `CapabilityNotSupported("Threads API chính thức không hỗ trợ like/follow")`.

- [ ] **Step 1: Write failing tests** (respx; `sleep=lambda s: None`; với timeout test dùng `poll_timeout=0.0`)
  - `test_publish_text_two_steps`: container trả `{"id": "C1"}`, publish trả `{"id": "P1"}`, `GET /P1` trả permalink → `PublishedPost(id="P1", permalink=...)`; container route nhận `media_type=TEXT`, `text=...`; **không** gọi route status.
  - `test_reply_sets_reply_to_id`: `reply("P0", "hi")` → body container có `reply_to_id=P0`.
  - `test_quote_sets_quote_post_id`.
  - `test_publish_image_polls_until_finished`: status trả `IN_PROGRESS` rồi `FINISHED` → publish được gọi 1 lần.
  - `test_publish_image_error_status`: status `ERROR` + `error_message="bad image"` → `ThreadsApiError` chứa `"bad image"`, route publish **không** được gọi.
  - `test_publish_image_timeout`: status luôn `IN_PROGRESS`, `poll_timeout=0.0` → `ThreadsApiError`.
  - `test_carousel_children`: 2 URL → 2 item container `is_carousel_item=true`, cha có `children="I1,I2"`.
  - `test_validation`: text 501 ký tự, text `""`, carousel 1 ảnh và 21 ảnh → `ValidationFailed`, `respx` không có call nào.
  - `test_text_500_vietnamese_ok`: `"ạ" * 500` qua validate (không raise).
  - `test_get_replies_maps_page`: response có `data=[{"id":"R1","replied_to":{"id":"P1"}}]`, `paging={"cursors":{"after":"A"},"next":"..."}` → `items[0].replied_to_id == "P1"`, `next_cursor == "A"`.
  - `test_insights_map`: `data=[{"name":"views","values":[{"value":10}]},{"name":"likes","total_value":{"value":3}}]` → `{"views":10,"likes":3}`.
  - `test_publishing_limit`: `data=[{"quota_usage":5,"config":{"quota_total":250},"reply_quota_usage":2,"reply_config":{"quota_total":1000}}]` → `PublishingLimit(5,250,2,1000)`.
  - `test_hide_reply_sends_flag`: `hide=False` → body `hide=false`.
  - `test_like_follow_not_supported`.
- [ ] **Step 2:** `uv run pytest tests/publisher/official/test_publisher.py -v` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(publisher): add official threads publisher`.

---

### Task 4: OAuth & token (`auth.py`)

**Files:**
- Create: `src/publisher/official/auth.py`
- Test: `tests/publisher/official/test_auth.py`

**Interfaces:**
- Produces:
  - `SCOPES: list[str] = ["threads_basic","threads_content_publish","threads_manage_replies","threads_read_replies","threads_manage_mentions","threads_manage_insights","threads_keyword_search","threads_delete"]`
  - `class TokenInfo(BaseModel)`: `access_token: str`, `expires_at: datetime` (aware UTC), `user_id: str | None = None`
  - `sign_state(account_id: int) -> str` — `f"{account_id}.{hmac_sha256(THREADS_APP_SECRET, str(account_id)).hexdigest()}"`; `verify_state(state: str) -> int` (sai → `ValueError`; dùng `hmac.compare_digest`)
  - `build_authorize_url(account_id: int) -> str` — params `client_id`, `redirect_uri`, `scope` (nối dấu phẩy), `response_type=code`, `state`
  - `exchange_code(code: str) -> TokenInfo` — POST oauth/access_token (`client_id, client_secret, grant_type=authorization_code, redirect_uri, code`) được short token + `user_id`, rồi gọi `exchange_long_lived`
  - `exchange_long_lived(short_token: str) -> TokenInfo` — GET `/access_token?grant_type=th_exchange_token&client_secret&access_token`; `expires_at = now + expires_in`
  - `refresh(long_token: str) -> TokenInfo` — GET `/refresh_access_token?grant_type=th_refresh_token&access_token`
  - `fetch_me(access_token: str) -> tuple[str, str]` — `(id, username)` qua `OfficialThreadsClient.get("/me", {"fields": "id,username"})`
  - `needs_refresh(expires_at: datetime | None, refreshed_at: datetime | None, now: datetime) -> bool` — True khi `expires_at - now < 7 ngày` và `now - refreshed_at >= 24h` (naive = UTC; `expires_at` None → False; `refreshed_at` None → coi như đủ 24h)
  - Lỗi HTTP: tái dùng map lỗi Task 2 (gọi qua một `OfficialThreadsClient` với `base_url="https://graph.threads.net"` hoặc hàm map lỗi tách ra từ client — builder chọn, miễn không lặp logic).
  - Thiếu `THREADS_APP_ID`/`THREADS_APP_SECRET` → `ValidationFailed("Chưa cấu hình THREADS_APP_ID/THREADS_APP_SECRET")`.

- [ ] **Step 1: Write failing tests** (monkeypatch `settings` APP_ID="app", APP_SECRET="sec", REDIRECT_URI="https://x/cb")
  - `test_state_roundtrip`: `verify_state(sign_state(7)) == 7`; chuỗi bị sửa → `ValueError`.
  - `test_authorize_url`: chứa `client_id=app`, `response_type=code`, `threads_manage_replies`, `state=7.`.
  - `test_exchange_code_then_long_lived`: mock 2 route → `TokenInfo.user_id == "U1"`, `access_token == "LONG"`, `expires_at` ≈ now + 5184000s (±60s).
  - `test_refresh`.
  - `test_needs_refresh` tham số hoá: (còn 3 ngày, refreshed 2 ngày trước) → True; (còn 3 ngày, refreshed 1 giờ trước) → False; (còn 30 ngày) → False; datetime naive → không raise.
  - `test_missing_config_raises`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(publisher): add threads oauth and token helpers`.

---

### Task 5: Migration & model `accounts`

**Files:**
- Modify: `src/models/account.py`
- Create: `alembic/versions/<rev>_add_threads_token_to_accounts.py` (`down_revision = '5b3338a7cc47'`)
- Modify: `src/api/schemas/account.py`
- Test: `tests/api/test_account_schema.py` (+ `tests/api/__init__.py`)

**Interfaces:**
- Produces (cột `Account`): `backend: str` (String(20), not null, default/server_default `"official"`), `threads_user_id: str | None` (String(64)), `access_token: str | None` (Text), `token_expires_at: datetime | None` (`DateTime(timezone=True)`), `token_refreshed_at: datetime | None` (`DateTime(timezone=True)`).
- `AccountResponse`: thêm `backend: str`, `threads_user_id: str | None`, `token_expires_at: datetime | None`, `has_token: bool` (computed từ `access_token`); **không** có field `access_token`. `CreateAccountRequest`/`UpdateAccountRequest`: thêm `backend: Literal["official","cookie"]` (create default `"official"`, update optional). Không thêm token vào request schema — token chỉ vào qua endpoint auth (Task 8).

- [ ] **Step 1: Write failing test**
  - `test_account_response_hides_token(db)`: tạo `Account(username="a", access_token="SECRET")`, `AccountResponse.model_validate(acc).model_dump_json()` không chứa `"SECRET"`, `has_token is True`, `backend == "official"`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Sửa model + schema; tạo migration bằng `uv run alembic revision --autogenerate -m "add threads token to accounts"`, kiểm tra file chỉ gồm 5 `add_column` (+ `server_default` cho `backend`) và `downgrade` drop đúng 5 cột.
- [ ] **Step 4:** `uv run pytest tests/api -v` → PASS; `DATABASE_URL=sqlite:///./scratch_mig.db uv run alembic upgrade head && DATABASE_URL=sqlite:///./scratch_mig.db uv run alembic downgrade -1` chạy không lỗi; xoá `scratch_mig.db`.
- [ ] **Step 5:** Commit `feat(accounts): add threads token columns`.

---

### Task 6: Factory & `PublisherService`

**Files:**
- Create: `src/publisher/factory.py`, `src/publisher/service.py`
- Test: `tests/publisher/test_service.py`

**Interfaces:**
- Consumes: Task 1–5.
- Produces:
  - `get_publisher(account: Account) -> ThreadsPublisher` — `backend == "official"` → `OfficialPublisher(OfficialThreadsClient(account.access_token), account.threads_user_id)`; `"cookie"` → `CapabilityNotSupported("Backend cookie chưa được cài đặt")`.
  - `class PublisherService(db: Session, *, publisher_factory: Callable[[Account], ThreadsPublisher] = get_publisher, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc))`
    - `get_account(account_id: int) -> Account` — không có → `AccountNotFound`
    - `ensure_token(account: Account) -> None` — `access_token` hoặc `threads_user_id` rỗng → `AuthExpired("Tài khoản chưa kết nối Threads")`; `token_expires_at <= now` → `AuthExpired("Token đã hết hạn, cần kết nối lại")`; `needs_refresh(...)` → `auth.refresh`, ghi `access_token`, `token_expires_at`, `token_refreshed_at=now`, `db.flush()`
    - `for_account(account_id: int) -> ThreadsPublisher` — `get_account`; `status != "active"` → `AccountInactive`; `ensure_token`; trả `publisher_factory(account)`
    - `publish(account_id: int, *, text: str | None = None, image_urls: list[str] | None = None, link_attachment: str | None = None) -> PublishedPost` — 0 ảnh → `publish_text`, 1 → `publish_image`, ≥2 → `publish_carousel`; kiểm tra `get_publishing_limit().posts_left <= 0` → `RateLimited` trước; thành công → `post_count += 1`
    - `reply(account_id: int, to_post_id: str, text: str, image_url: str | None = None) -> PublishedPost` — kiểm tra `replies_left <= 0` → `RateLimited` trước
    - `publish_idea(account_id: int, idea_id: int) -> PublishedPost` — idea không có → `IdeaNotFound`; `is_executed` → `IdeaAlreadyExecuted`; đăng `idea.content` + ảnh đầu tiên của `image_candidates` (nếu có); set `is_executed=True`, `executed_at=now()`
    - `connect_token(account_id: int, access_token: str, long_lived: bool = False) -> Account` — `long_lived=False` → `auth.exchange_long_lived`; `True` → `expires_at = now + 60 ngày`; gọi `auth.fetch_me` → lưu `threads_user_id`; nếu `username` trả về khác `account.username` (so sánh không phân biệt hoa thường, bỏ `@`) → `ValidationFailed`; set `token_refreshed_at=now`
    - `connect_oauth(state: str, code: str) -> Account` — `verify_state` → `exchange_code` → lưu như trên
  - Các thao tác còn lại (quote, repost, delete, đọc) gọi thẳng `for_account(id).<method>` — không cần wrapper.

- [ ] **Step 1: Write failing tests** (fixture `db`; `FakePublisher` ghi lại call, `get_publishing_limit` cấu hình được; monkeypatch `auth.refresh`/`auth.exchange_long_lived`/`auth.fetch_me`)
  - `test_for_account_not_found` → `AccountNotFound`.
  - `test_for_account_inactive` (`status="banned"`) → `AccountInactive`.
  - `test_missing_token` → `AuthExpired`.
  - `test_expired_token` → `AuthExpired`.
  - `test_refresh_when_due_with_naive_datetime`: lưu `token_expires_at` naive còn 3 ngày, `token_refreshed_at` naive 2 ngày trước → `auth.refresh` được gọi 1 lần, token mới được lưu.
  - `test_publish_routes_by_image_count`: 0/1/3 ảnh → `publish_text`/`publish_image`/`publish_carousel`; `post_count` tăng 3.
  - `test_publish_blocked_when_quota_exhausted`: `posts_left == 0` → `RateLimited`, FakePublisher không ghi call publish nào, `post_count` không đổi.
  - `test_reply_blocked_when_reply_quota_exhausted`.
  - `test_publish_idea_marks_executed`: idea có `image_candidates=["u1","u2"]` → `publish_image("u1", content)`; `is_executed True`, `executed_at` set.
  - `test_publish_idea_twice` → `IdeaAlreadyExecuted`, chỉ 1 lần publish.
  - `test_connect_token_username_mismatch` → `ValidationFailed`, token không được lưu.
  - `test_connect_token_ok`: lưu `threads_user_id`, `access_token`, `token_expires_at`.
  - `test_factory_cookie_not_supported`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(publisher): add publisher service and factory`.

---

### Task 7: LangChain tools

**Files:**
- Create: `src/agents/tools/__init__.py`, `src/agents/tools/threads_tools.py`
- Test: `tests/agents/test_threads_tools.py` (+ `tests/agents/__init__.py`)

**Interfaces:**
- Consumes: `PublisherService`, `db_session`.
- Produces: `build_threads_tools(account_id: int, *, session_factory: Callable[[], ContextManager[Session]] = db_session, service_factory: Callable[[Session], PublisherService] = PublisherService) -> list[BaseTool]`, tạo bằng `StructuredTool.from_function`. Tên & tham số:
  - `threads_publish_post(text: str, image_urls: list[str] | None = None, link_attachment: str | None = None)` → `service.publish`
  - `threads_reply(post_id: str, text: str)` → `service.reply`
  - `threads_quote(post_id: str, text: str)`, `threads_repost(post_id: str)`
  - `threads_get_my_posts(limit: int = 10, cursor: str | None = None)`, `threads_get_replies(post_id: str, limit: int = 25, cursor: str | None = None)`, `threads_get_mentions(limit: int = 25, cursor: str | None = None)`, `threads_search(query: str, limit: int = 10)`
  - `threads_get_insights(post_id: str | None = None)` — None → account insights
  - `threads_hide_reply(reply_id: str, hide: bool = True)`, `threads_get_publishing_limit()`
- Mỗi tool mở một session mới, gọi service, trả `json.dumps(result.model_dump(mode="json"), ensure_ascii=False)` (dict/list thì dump thẳng; `None` → `"OK"`). Bắt `PublisherError` → trả `f"ERROR ({type(e).__name__}): {e}"`. Không có tool delete/like/follow. Description mỗi tool viết tiếng Anh, ngắn, nêu giới hạn 500 ký tự với tool đăng.

- [ ] **Step 1: Write failing tests** (fake service + `contextlib.nullcontext` session)
  - `test_tool_names`: tập tên == 11 tên trên; không có tên chứa `delete`, `like`, `follow`.
  - `test_publish_returns_json`: fake trả `PublishedPost(id="P1")` → `json.loads(out)["id"] == "P1"`.
  - `test_error_returned_as_text`: fake raise `RateLimited("hết quota")` → output bắt đầu `"ERROR (RateLimited)"`, không raise.
  - `test_insights_switch`: `post_id=None` gọi account insights; có `post_id` gọi post insights.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(agents): add threads langchain tools`.

---

### Task 8: Endpoints FastAPI

**Files:**
- Create: `src/api/schemas/threads.py`, `src/api/routers/threads.py`, `src/api/routers/threads_auth.py`
- Modify: `src/main.py` (include 2 router với prefix `/api/v1`; gọi `register_publisher_error_handlers(app)`)
- Test: `tests/api/test_threads_router.py`

**Interfaces:**
- Consumes: `PublisherService`, `AccountResponse`.
- Produces:
  - `src/api/routers/threads.py`: `router = APIRouter(prefix="/threads/{account_id}", tags=["Threads"])` với đúng các route ở spec §5.7; `register_publisher_error_handlers(app: FastAPI) -> None`.
  - Body schemas: `CreatePostRequest(text: str | None, image_urls: list[str] = [], link_attachment: str | None)`, `TextRequest(text: str)`, `HideReplyRequest(hide: bool = True)`. Response dùng thẳng `PublishedPost`, `Page[ThreadsPost]`, `list[ThreadsPost]`, `dict[str, int]`, `PublishingLimit`. Query `limit` (1–100, mặc định 25), `cursor`.
  - `src/api/routers/threads_auth.py`, `prefix="/threads/auth"`, tags `["Threads Auth"]`: `GET /{account_id}/url` → `{"url": str}`; `POST /{account_id}/token` body `ConnectTokenRequest(access_token: str, long_lived: bool = False)` → `AccountResponse`; `GET /callback?code&state` → `AccountResponse` (state sai → 400).
  - Dependency: `def get_service(db: Session = Depends(get_db)) -> PublisherService`.
  - Error handlers: `AccountNotFound` 404, `IdeaNotFound` 404, `AccountInactive` 409, `IdeaAlreadyExecuted` 409, `ValidationFailed` 422, `AuthExpired` 401, `RateLimited` 429, `CapabilityNotSupported` 501, `ThreadsApiError` 502, `PublisherError` còn lại 400. Body `{"detail": str(e)}`.
  - Lưu ý: `get_db` commit sau khi handler xong; handler phải không nuốt lỗi để rollback xảy ra.

- [ ] **Step 1: Write failing tests** (`TestClient(app)`, `app.dependency_overrides[get_service]` → service với fake publisher trên fixture `db`)
  - `test_create_post_ok`: `POST /api/v1/threads/1/posts {"text":"hi"}` → 200, `id == "P1"`.
  - `test_status_mapping` tham số hoá: fake raise từng exception → status code đúng bảng trên.
  - `test_no_token_401`: account không token → 401, `"chưa kết nối"` trong detail.
  - `test_publish_idea_twice_409`.
  - `test_connect_token_response_hides_token`: response không chứa chuỗi token, `has_token true`.
  - `test_callback_bad_state_400`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS; `uv run python -m src.main` khởi động, `/docs` liệt kê tags Threads và Threads Auth.
- [ ] **Step 5:** Commit `feat(api): add threads publish and auth endpoints`.

---

### Task 9: Script refresh token & tài liệu

**Files:**
- Create: `scripts/refresh_tokens.py`
- Modify: `README.md`, `CLAUDE.md`, `.env.example` (nếu Task 1 chưa đủ)
- Test: `tests/scripts/test_refresh_tokens.py` (+ `__init__.py`)

**Interfaces:**
- Produces: `refresh_all(db: Session, *, now: datetime | None = None) -> dict[str, int]` trả `{"refreshed": n, "skipped": n, "failed": n}`; lặp qua account `backend == "official"` có token, dùng `PublisherService.ensure_token`; `AuthExpired` → `failed` (log username, không log token). `main()` dùng `db_session()` và in kết quả. Chạy: `uv run python -m scripts.refresh_tokens`.

- [ ] **Step 1: Write failing test** `test_refresh_all_counts`: 3 account (cần refresh / chưa cần / hết hạn) → `{"refreshed":1,"skipped":1,"failed":1}`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement.
- [ ] **Step 4:** PASS; `uv run pytest` toàn bộ PASS.
- [ ] **Step 5:** Docs:
  - README: mục "Kết nối Threads API" — tạo Meta app (use case *Access the Threads API*), thêm tài khoản làm Threads Tester và chấp nhận lời mời trong app Threads (Settings → Account → Website permissions), chọn scopes, lấy token bằng User Token Generator → `POST /api/v1/threads/auth/{id}/token`; hoặc OAuth với `THREADS_REDIRECT_URI` HTTPS (ngrok). Smoke test thủ công: đăng 1 bài text rồi reply chính nó.
  - CLAUDE.md: thêm mục "3. Publisher (`src/publisher/`)" mô tả Protocol/factory/service, nhắc `ThreadsPost` là kiểu thứ tư, lệnh `scripts.refresh_tokens`, `uv run pytest`.
- [ ] **Step 6:** Commit `feat(scripts): add token refresh script and docs`.
