# Persona Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mỗi nhân vật (persona = 1 account Threads) là một agent tự do chạy vòng lặp ngủ/thức riêng, tự đăng bài, trả lời, đi bình luận, tự ghi chép; nội dung có link affiliate hoặc nhạy cảm đi qua hàng chờ duyệt trên Telegram; quản lý qua FastAPI.

**Architecture:** `src/persona_agent/` chứa logic thuần (thời gian, guard, ngân sách), bộ nhớ DB, dịch vụ hàng chờ, bộ tool LangChain có guard trong code, `PersonaLoop` (một lượt = một `create_react_agent` không giữ hội thoại) và `Supervisor` (runner, khoá một tiến trình). `src/telegram_bot/` là tiến trình thứ hai: đẩy bản nháp, nhận Duyệt/Sửa/Bỏ, lệnh `/pause` `/resume` `/status`; cảnh báo từ runner gửi bằng HTTP thẳng (`notify.py`). Mọi thao tác Threads đi qua `PublisherService`.

**Tech Stack:** Python ≥3.10, LangGraph 1.2 (`langgraph.prebuilt.create_react_agent`), langchain-core `StructuredTool`, SQLAlchemy 2 + Alembic, FastAPI, httpx, `python-telegram-bot>=21` (async, long polling), pytest + respx.

**Spec:** `docs/superpowers/specs/2026-11-19-persona-agent-design.md`

## Global Constraints

- Mặc định persona (đúng spec §8): `self_notes_max_chars=2000`, `timezone="Asia/Ho_Chi_Minh"`, `active_from=07:00`, `active_to=23:00`, `wake_min/wake_max=20/90` phút, `gap_min/gap_max=10/45` phút, `daily_posts=[1,3]`, `daily_replies=[5,20]`, `daily_comments=[5,15]`, `affiliate_window=5`, `affiliate_max_in_window=1`, `product_cooldown_days=7`, `max_steps=15`, `reflect_hour=22`, `paused=False`.
- Tool từ chối = trả chuỗi bắt đầu bằng `REFUSED: ` (không raise). Lỗi publisher = `ERROR (<TênLỗi>): <msg>` (giống `src/agents/tools/threads_tools.py`).
- `update_self_notes` tối đa **3 lần/ngày**. Hàng chờ hết hạn: post **48h**, reply **12h**.
- Tự dừng: `AuthExpired` hoặc `AccountInactive` → ngay; **3** lỗi `RateLimited`/`ThreadsApiError` liên tiếp; **5** lượt thức lỗi liên tiếp. Tự dừng = `paused=True` + `pause_reason` + cảnh báo Telegram.
- Supervisor đọc DB mỗi **60s**. Chỉ một runner (Postgres `pg_try_advisory_lock`, SQLite file lock); runner thứ hai thoát mã 1.
- Không bao giờ log/trả `access_token` hay `TELEGRAM_BOT_TOKEN` (kể cả URL `api.telegram.org/bot<token>` mà httpx log ở INFO).
- Thời gian lưu DB là UTC; SQLite trả datetime naive → luôn qua `as_utc()` trước khi so sánh. Mọi "hôm nay" tính theo múi giờ persona.
- Test không gọi LLM/Meta/Telegram thật: `ScriptedChatModel`, `FakePublisher`, `FakeBot`, đồng hồ giả, `random.Random(seed)`.
- Tên định danh tiếng Anh; comment/message lỗi tiếng Việt được. Chạy test: `uv run pytest`.
- Không có quote/repost/like trong bộ tool persona.

## Review Focus

1. **Khung giờ qua đêm** — `active_from=20:00, active_to=02:00`: 23:30 và 01:00 là giờ thức, 03:00 thì ngủ tới 20:00 cùng ngày. (Task 2)
2. **Ranh giới ngày theo múi giờ persona** — hành động lúc 23:30 giờ VN (16:30 UTC) tính vào hôm đó; 00:10 giờ VN hôm sau rút ngân sách mới, không dùng ngày UTC. (Task 2)
3. **Chữ `đ` khi so khớp không dấu** — NFD không tách `đ`; topic `"đảng"` phải khớp `"DANG"` và `"Đảng"`. (Task 2)
4. **Duyệt hai lần / duyệt khi Meta lỗi** — Telegram và API cùng duyệt một mục → lần hai `ApprovalNotPending` (409), không đăng trùng; Meta lỗi → `failed` kèm lỗi, không crash bot. (Task 4, 7, 8)
5. **Lộ token Telegram qua log httpx** — httpx log `HTTP Request: POST https://api.telegram.org/bot<token>/...` ở INFO; bot và `notify.py` phải hạ logger `httpx`/`httpcore` xuống WARNING và không đưa URL vào log lỗi. (Task 6, 7)

---

## File map

| File | Trách nhiệm |
|---|---|
| `src/models/persona.py` | `Persona`, `PersonaProduct`, `PersonaNotesHistory` |
| `src/models/agent_activity.py` | `AgentAction`, `Interaction`, `DailyBudget` |
| `src/models/approval.py` | `ApprovalItem` (bảng `approval_queue`) |
| `alembic/versions/<rev>_add_persona_agent_tables.py` | Migration, `down_revision="cb0c9eadb818"` |
| `src/persona_agent/timeutil.py` | `as_utc`, giờ địa phương, ranh giới ngày, khung giờ thức |
| `src/persona_agent/guards.py` | URL, nhạy cảm, tỷ lệ affiliate, cooldown, gap, tương tác chéo |
| `src/persona_agent/budget.py` | Rút/đọc `daily_budgets`, đếm đã dùng, còn lại |
| `src/persona_agent/memory.py` | Ghi `agent_actions`/`interactions`, recall, self-notes + lịch sử, pause |
| `src/persona_agent/approvals.py` | `ApprovalService`: enqueue, approve, reject, set_edit, expire |
| `src/persona_agent/tools.py` | `ToolContext`, `fetch_inbox`, `build_persona_tools` |
| `src/persona_agent/context.py` | System prompt + user message mỗi lượt |
| `src/agents/prompts/persona/*.md` | `persona_system_prompt.md`, `persona_wake_prompt.md`, `persona_reflect_prompt.md` |
| `src/persona_agent/loop.py` | `LoopDeps`, `PersonaLoop` |
| `src/persona_agent/runner.py` | `Supervisor`, `acquire_runner_lock`, `main` |
| `src/telegram_bot/notify.py` | `send_admin_alert(text)` qua httpx |
| `src/telegram_bot/logic.py` | `BotPort`, `BotLogic` (thuần, test được) |
| `src/telegram_bot/__main__.py` | Adapter `python-telegram-bot` + job định kỳ |
| `src/api/routers/personas.py`, `approvals.py` | REST quản lý |
| `tests/persona_agent/fakes.py` | `ScriptedChatModel`, `FixedClock`, helper tạo persona |

---

### Task 1: Models, migration, settings

**Files:**
- Create: `src/models/persona.py`, `src/models/agent_activity.py`, `src/models/approval.py`, migration
- Modify: `src/models/__init__.py` (export model mới), `src/core/config.py`, `.env.example` (nếu có)
- Test: `tests/persona_agent/__init__.py`, `tests/persona_agent/test_models.py`

**Interfaces:**
- Produces:
  - `Persona` (`personas`): cột đúng spec §8; `account_id` FK `accounts.id` unique; `active_from/active_to: Time`; `daily_*`, `sensitive_topics`, `niche_keywords`: `JSON`; `llm_model: str|None`; `pause_reason: Text|None`; `created_at/updated_at: DateTime(timezone=True)` (`updated_at` có `onupdate`). Relationship `account` (lazy="joined") và `products` (secondary `persona_products`).
  - `PersonaProduct` (`persona_products`): PK ghép `(persona_id, product_id)`, FK `ondelete="CASCADE"`.
  - `PersonaNotesHistory`: `id, persona_id, notes: Text, source: String(10), created_at`.
  - `AgentAction`: `id, persona_id (index), kind: String(10), target_post_id, counterpart_username, text, product_id (FK products, nullable), result_post_id, detail: JSON (default dict), created_at (index)`.
  - `Interaction`: cột đúng spec §8, index `(persona_id, counterpart_username)`.
  - `ApprovalItem` (`approval_queue`): cột đúng spec §8; `telegram_message_id: String(500)` chứa các cặp `"<chat_id>:<message_id>"` ngăn bằng dấu phẩy (quyết định của tôi: một mục gửi tới mọi admin chat).
  - `DailyBudget`: `persona_id, date: Date, posts, replies, comments`; unique `(persona_id, date)`.
  - Settings: `TELEGRAM_BOT_TOKEN: SecretStr | None = None`, `TELEGRAM_ADMIN_CHAT_IDS: list[int] = []`, `PERSONA_LLM_PROVIDER: str = "openai"`, `PERSONA_LLM_MODEL: str = "gemini-advanced"`.

- [ ] **Step 1: Test** — `test_persona_defaults(db)`: tạo `Account(username="a")` + `Persona(account_id=acc.id, core_prompt="x")`, flush, assert mọi mặc định ở Global Constraints (`active_from == time(7,0)`, `daily_posts == [1,3]`, `sensitive_topics == []`, `self_notes == ""`). `test_persona_account_unique(db)`: persona thứ hai cùng account → `IntegrityError`. `test_persona_products_relationship(db)`: gán 2 product → `len(persona.products) == 2`. `test_settings_telegram_token_hidden`: `Settings(TELEGRAM_BOT_TOKEN="abc")`, `"abc" not in repr(s)`.
- [ ] **Step 2:** `uv run pytest tests/persona_agent/test_models.py -v` → FAIL (import).
- [ ] **Step 3:** Viết models + settings. Migration: `alembic revision --autogenerate -m "add persona agent tables"` trên một DB SQLite tạm đã `upgrade head`, rồi đọc lại file, sửa `server_default` cho cột NOT NULL có mặc định.
- [ ] **Step 4:** Test PASS; `DATABASE_URL=sqlite:///./tmp_mig.db uv run alembic upgrade head && ... alembic downgrade cb0c9eadb818` chạy không lỗi, xoá file tạm.
- [ ] **Step 5:** Commit `feat(persona): add persona agent models and migration`.

---

### Task 2: Thời gian, guard thuần, ngân sách

**Files:**
- Create: `src/persona_agent/__init__.py`, `timeutil.py`, `guards.py`, `budget.py`, `tests/persona_agent/fakes.py`
- Test: `tests/persona_agent/test_timeutil.py`, `test_guards.py`, `test_budget.py`

**Interfaces:**
- Consumes: models Task 1.
- Produces:
  - `timeutil.as_utc(dt: datetime) -> datetime` (naive → gắn UTC)
  - `timeutil.local_now(now_utc: datetime, tz: str) -> datetime`
  - `timeutil.local_day_bounds(now_utc, tz) -> tuple[datetime, datetime]` (UTC aware, [start, end))
  - `timeutil.in_active_hours(local: datetime, active_from: time, active_to: time) -> bool` (hỗ trợ qua đêm khi `active_from > active_to`)
  - `timeutil.seconds_until_active(local: datetime, active_from, active_to) -> float` (0 nếu đang thức)
  - `guards.contains_url(text: str) -> bool`
  - `guards.normalize(text: str) -> str` (bỏ dấu qua NFD + bỏ combining, `đ/Đ → d`, lower)
  - `guards.match_sensitive(text: str, topics: list[str]) -> str | None` (trả topic khớp; so khớp chuỗi con sau `normalize`)
  - `guards.is_affiliate_action(a: AgentAction) -> bool` (`product_id` khác None hoặc `detail.get("affiliate")`)
  - `guards.affiliate_ratio_ok(db, persona) -> bool`
  - `guards.product_cooldown_ok(db, persona, product_id: int, now: datetime) -> bool`
  - `guards.gap_ok(db, persona, now, gap_minutes: float) -> tuple[bool, float]` (bool, số phút còn phải chờ)
  - `guards.system_usernames(db) -> set[str]` (mọi `accounts.username`, lower)
  - `guards.already_commented(db, persona_id, post_id) -> bool`
  - `budget.PUBLIC_KINDS = ("post", "reply", "comment")`
  - `budget.get_budget(db, persona, now, rng: random.Random) -> DailyBudget` (rút `rng.randint(min,max)` cho từng loại nếu chưa có dòng hôm nay)
  - `budget.used_today(db, persona, now) -> dict[str, int]`
  - `budget.remaining(db, persona, now, rng) -> dict[str, int]` (không âm)
  - `tests/persona_agent/fakes.py`: `make_persona(db, username="p1", **overrides) -> Persona` (tạo Account có token giả `"SECRET_TKN"`, `threads_user_id="U1"`, hạn token +50 ngày), `FixedClock(dt)` với `.now()` và `.advance(**timedelta_kw)`.

Quy tắc đếm (spec §6): đếm trong Python trên các `agent_actions` của hôm nay —
`kind in PUBLIC_KINDS` và `detail.get("from_queue")` rỗng → loại đó; `kind == "queued"` → loại `detail["queue_kind"]` (`post`/`reply`). Bản nháp được duyệt ghi action có `from_queue` nên không bị đếm hai lần.
Tỷ lệ affiliate: lấy `affiliate_window` action `kind="post"` gần nhất, đếm affiliate + số `ApprovalItem(kind="post", reason="affiliate", status="pending")`; ok khi `< affiliate_max_in_window`.
Cooldown: không có action `post`/`reply` với `product_id` đó và không có `ApprovalItem` cùng `product_id` ở `pending`/`approved` trong `product_cooldown_days` ngày.
Gap: so với action public gần nhất (`kind in PUBLIC_KINDS`, kể cả `from_queue`).

- [ ] **Step 1: Test timeutil** —
  - `test_in_active_hours_normal`: 07:00–23:00; 06:59 False, 07:00 True, 22:59 True, 23:00 False.
  - `test_in_active_hours_overnight`: 20:00–02:00; 23:30 True, 01:00 True, 03:00 False, 19:59 False.
  - `test_seconds_until_active_overnight`: 03:00 với 20:00–02:00 → `17*3600`.
  - `test_seconds_until_active_after_close`: 23:30 với 07:00–23:00 → `7.5*3600`.
  - `test_local_day_bounds_vn`: `now=2026-11-19 16:30 UTC` (23:30 VN) → start `2026-11-18 17:00 UTC`, end `2026-11-19 17:00 UTC`.
  - `test_as_utc_naive`: `as_utc(datetime(2026,1,1)).tzinfo == timezone.utc`.
- [ ] **Step 2: Test guards thuần** —
  - `test_contains_url` tham số hoá: True cho `"https://a.b"`, `"xem www.shop.com"`, `"shopee.vn/abc"`, `"tiki.vn"`, `"bit.ly/x1"`, `"s.shopee.vn/AbC"`; False cho `"giá 3.5tr"`, `"v.v. và"`, `"ok.thanks"`, `"9.9 sale"`. TLD danh sách: `com, vn, net, org, io, co, me, ly, shop, store, link, app, xyz, info, biz, site, online`.
  - `test_match_sensitive_diacritics`: topics `["chính trị", "đảng"]`; `"CHINH TRI hôm nay"` → `"chính trị"`; `"Đảng viên"` → `"đảng"`; `"bàn chuyện dang dở"` → `"đảng"` (chấp nhận false positive, ghi rõ trong docstring); `"ăn sáng"` → None.
- [ ] **Step 3: Test guards DB + budget** (`db`, `make_persona`, giờ `NOW = 2026-11-19 05:00 UTC`) —
  - `test_affiliate_ratio_blocks_when_one_in_window`: 4 post thường + 1 post `product_id` → False; thêm 5 post thường mới hơn → True.
  - `test_affiliate_ratio_counts_pending_queue`: 0 post affiliate, 1 `ApprovalItem` pending affiliate → False.
  - `test_product_cooldown`: post product 1 cách 6 ngày → False; cách 8 ngày → True; product 2 → True.
  - `test_gap_ok`: action public 5 phút trước, gap 10 → `(False, 5.0)`; gap 4 → `(True, 0.0)`; action `kind="queued"` không tính.
  - `test_system_usernames_lowercase`: account `"Bob"` → `{"bob", ...}`.
  - `test_get_budget_draws_once`: `Random(1)` hai lần gọi cùng ngày → cùng dòng, giá trị trong khoảng cấu hình; `FixedClock.advance(days=1)` → dòng mới.
  - `test_used_today_counts_queued_not_double`: 1 post, 1 queued `queue_kind="reply"`, 1 reply `from_queue=7` → `{"post":1,"reply":1,"comment":0}`.
  - `test_used_today_timezone_boundary`: action lúc `2026-11-19 16:30 UTC` không tính vào `now=2026-11-19 17:10 UTC` (00:10 VN hôm sau).
- [ ] **Step 4:** Chạy 3 file test → FAIL; viết code; chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(persona): add time, guard and budget logic`.

---

### Task 3: Bộ nhớ

**Files:**
- Create: `src/persona_agent/memory.py`
- Test: `tests/persona_agent/test_memory.py`

**Interfaces:**
- Produces:
  - `record_action(db, persona_id: int, kind: str, *, now: datetime, **fields) -> AgentAction` (`fields` là cột `AgentAction`; `detail` mặc định `{}`)
  - `record_interaction(db, persona_id, *, counterpart_username, their_post_id, their_text, our_post_id, our_text, now) -> Interaction`
  - `recall(db, persona_id, username: str, limit: int = 10) -> list[Interaction]` (mới nhất trước, so username không phân biệt hoa thường)
  - `handled_post_ids(db, persona_id, ids: Iterable[str]) -> set[str]` (id có trong `interactions.their_post_id` hoặc `ApprovalItem.target_post_id` status `pending`)
  - `notes_changes_today(db, persona, now) -> int` (đếm action `kind="notes"` hôm nay)
  - `set_self_notes(db, persona, notes: str, source: str, now) -> None`: thêm `PersonaNotesHistory(notes=<bản cũ>, source=source)` rồi ghi đè `persona.self_notes`. Lịch sử lưu **bản trước khi đổi**.
  - `revert_self_notes(db, persona, history_id: int, now) -> None` (gọi `set_self_notes(..., history.notes, "revert")`; `LookupError` nếu history không thuộc persona)
  - `pause_persona(db, persona, reason: str) -> None`, `resume_persona(db, persona) -> None` (xoá `pause_reason`)

- [ ] **Step 1: Test** — `test_set_self_notes_keeps_previous`: notes `"a"` → `set("b","agent")` → `self_notes=="b"`, history có 1 dòng `notes=="a"`, `source=="agent"`. `test_revert`: tiếp `revert(history_id)` → `self_notes=="a"`, history mới nhất `notes=="b"`, `source=="revert"`. `test_revert_foreign_history_raises`. `test_recall_case_insensitive_newest_first`. `test_handled_post_ids` (một id từ interaction, một từ pending approval, một id lạ không có). `test_pause_resume`.
- [ ] **Step 2:** FAIL → viết → PASS.
- [ ] **Step 3:** Commit `feat(persona): add persona memory helpers`.

---

### Task 4: Dịch vụ hàng chờ duyệt

**Files:**
- Create: `src/persona_agent/approvals.py`
- Test: `tests/persona_agent/test_approvals.py`

**Interfaces:**
- Consumes: `PublisherService.publish(account_id, text=...)`, `PublisherService.reply(account_id, to_post_id, text)`, `memory.record_action`, `memory.record_interaction`.
- Produces:
  - `EXPIRY = {"post": timedelta(hours=48), "reply": timedelta(hours=12)}`
  - `class ApprovalError(Exception)`, `ApprovalNotFound(ApprovalError)`, `ApprovalNotPending(ApprovalError)`
  - `@dataclass DecisionResult: item: ApprovalItem; error: str | None`
  - `class ApprovalService(db, service: PublisherService, now: Callable[[], datetime])`:
    - `enqueue(persona, *, kind, text, reason, target_post_id=None, product_id=None, agent_note=None, counterpart_username=None, their_text=None) -> ApprovalItem` — tạo item `pending`, `expires_at = now + EXPIRY[kind]`, ghi action `kind="queued"` với `detail={"queue_kind": kind, "approval_id": id, "reason": reason, "affiliate": reason=="affiliate", "counterpart_username": ..., "their_text": ...}`.
    - `set_edit(item_id, text) -> ApprovalItem` (chỉ khi pending)
    - `approve(item_id, edited_text: str | None = None) -> DecisionResult` — kiểm tra pending và chưa quá hạn (quá hạn → đánh `expired`, raise `ApprovalNotPending`); text = `edited_text or item.edited_text or item.text`; đăng qua service; thành công → `approved`, `result_post_id`, `decided_at`, action `kind=item.kind` với `detail={"from_queue": item.id, "affiliate": ...}`, reply thì thêm `record_interaction` (lấy `counterpart_username`/`their_text` từ `detail` của action `queued` có `approval_id` tương ứng); `PublisherError` → `failed`, `DecisionResult(error=f"{type(e).__name__}: {e}")`, không raise.
    - `reject(item_id) -> ApprovalItem`
    - `expire_due() -> list[ApprovalItem]` (pending có `as_utc(expires_at) <= now` → `expired`)
    - `list(status: str | None = "pending", persona_id: int | None = None) -> list[ApprovalItem]`

Duyệt bởi người bỏ qua guard gap/giờ thức/ngân sách (quyết định của tôi: người đã quyết). Không flush quá sớm: trước khi gọi Meta đánh dấu không đổi; sau đó cập nhật trong cùng session.

- [ ] **Step 1: Test** (dùng `PublisherService(db, publisher_factory=lambda a: fake, now=...)` như `tests/api/test_threads_router.py`) —
  - `test_enqueue_sets_expiry_and_action`: post → `expires_at == NOW+48h`; reply → `+12h`; có action `queued` đúng `queue_kind`.
  - `test_approve_post_uses_edited_text`: `set_edit("mới")` → approve → `fake.calls[-1] == ("publish_text", "mới", None)`, status `approved`, `result_post_id=="P1"`, action `post` có `detail["from_queue"]`.
  - `test_approve_reply_records_interaction`.
  - `test_approve_twice_raises_not_pending`: approve lần 2 → `ApprovalNotPending`, `len(fake.calls)==1`.
  - `test_approve_meta_error_marks_failed`: `fake.raise_on["publish_text"] = ThreadsApiError(...)` → `result.error` bắt đầu `"ThreadsApiError"`, status `failed`.
  - `test_approve_expired_item`: clock +49h → `ApprovalNotPending`, status `expired`.
  - `test_expire_due`, `test_reject`.
- [ ] **Step 2:** FAIL → viết → PASS.
- [ ] **Step 3:** Commit `feat(persona): add approval queue service`.

---

### Task 5: Bộ tool persona

**Files:**
- Create: `src/persona_agent/tools.py`
- Test: `tests/persona_agent/test_tools.py`

**Interfaces:**
- Consumes: Task 2–4; `ThreadsPublisher.get_my_posts/get_replies/get_mentions/get_conversation/search`.
- Produces:
  - `@dataclass ToolContext`: `persona_id: int`, `gap_minutes: float`, `rng: random.Random`, `now: Callable[[], datetime]`, `session_factory` (mặc định `db_session`), `service_factory` (mặc định `PublisherService`), `inbox_ids: set[str]` (rỗng), `seen_posts: dict[str, ThreadsPost]` (rỗng), `publisher_errors: list[PublisherError]`, `api_error_streak: int = 0`, `ended: bool = False`.
  - `fetch_inbox(ctx: ToolContext) -> list[ThreadsPost]` — mentions + replies của 5 bài gần nhất (`get_my_posts(5)`), bỏ bài của chính persona, bỏ `handled_post_ids`; thêm id vào `ctx.inbox_ids`, bài vào `ctx.seen_posts`.
  - `build_persona_tools(ctx: ToolContext) -> list[BaseTool]` với tên và chữ ký:
    `check_inbox()`, `read_thread(post_id: str)`, `search_posts(keyword: str)`, `recall(username: str)`, `list_my_products()`, `get_status()`, `publish_post(text: str, product_id: int | None = None, note: str = "")`, `reply(post_id: str, text: str, needs_review: bool = False, note: str = "")`, `comment(post_id: str, text: str)`, `update_self_notes(notes: str)`, `skip(reason: str)`.

Mỗi lần gọi tool mở session riêng qua `ctx.session_factory()`, bắt `PublisherError` bên ngoài `with` (như `threads_tools.run`). Lỗi publisher: thêm vào `ctx.publisher_errors`; `RateLimited`/`ThreadsApiError` → `ctx.api_error_streak += 1`; ghi thành công lên Threads → `api_error_streak = 0`; trả `ERROR (...)`. `read_thread`/`search_posts` lưu bài vào `ctx.seen_posts`. Kết quả đọc trả JSON (id, username, text, timestamp, root_post_id) để LLM đọc.

Thứ tự guard cho tool ghi public (`publish_post`, `reply`, `comment`), dừng ở lý do đầu tiên:
1. `paused` → `REFUSED: nhân vật đang tạm dừng`
2. ngoài giờ thức → `REFUSED: ngoài giờ thức`
3. `gap_ok` sai → `REFUSED: cần chờ thêm {n} phút sau hành động trước`
4. ngân sách loại đó hết → `REFUSED: hết lượt {kind} hôm nay`
5. riêng từng tool:
   - `publish_post`: `product_id` không thuộc `persona.products` → REFUSED; có `product_id` hoặc `contains_url` → `affiliate_ratio_ok` sai → REFUSED; có `product_id` và `product_cooldown_ok` sai → REFUSED; qua hết → `enqueue(reason="affiliate")`, trả `QUEUED: bản nháp #{id} chờ duyệt`. Khớp nhạy cảm (không affiliate) → `enqueue(reason="sensitive")`.
   - `reply`: `post_id not in ctx.inbox_ids` → `REFUSED: chỉ trả lời mục trong inbox (gọi check_inbox trước)`; URL → `enqueue(reason="affiliate")`; nhạy cảm → `sensitive`; `needs_review` → `agent_flag`.
   - `comment`: URL → REFUSED; `post_id not in ctx.seen_posts` → `REFUSED: đọc bài trước (search_posts/read_thread)`; tác giả là chính mình → REFUSED (dùng reply); tác giả ∈ `system_usernames` → REFUSED; `already_commented` → REFUSED; nhạy cảm → REFUSED.
6. Không vào hàng chờ → đăng qua `PublisherService` (`publish` / `reply`), ghi action (`post`/`reply`/`comment`, `result_post_id`, `counterpart_username`, `affiliate` trong detail), reply/comment ghi thêm `record_interaction`. Trả `OK: đã đăng {result_id}`.
- Mỗi REFUSED cũng ghi action `kind="refused"` với `detail={"tool": name, "reason": ...}`.
- `update_self_notes`: paused → REFUSED; `len(notes) > self_notes_max_chars` → REFUSED; `notes_changes_today >= 3` → REFUSED; ok → `set_self_notes(source="agent")` + action `notes`.
- `skip`: `ctx.ended = True`, trả `OK`.
- `get_status`: JSON `{local_time, remaining, pending_approvals, wait_minutes}`.
- `list_my_products`: JSON `[{id, name, price, product_url, last_mentioned_at}]`.

- [ ] **Step 1: Test** (dùng `make_persona`, `FakePublisher` qua `service_factory=lambda db: PublisherService(db, publisher_factory=lambda a: fake, now=clock.now)`, `session_factory=lambda: nullcontext(db)`, `NOW` là 10:00 giờ VN) — một test cho mỗi luật:
  - `test_tool_names` đúng 11 tên.
  - `test_comment_with_url_refused`, `test_comment_on_system_persona_refused`, `test_comment_twice_refused`, `test_comment_requires_seen_post`, `test_comment_sensitive_refused`.
  - `test_reply_requires_inbox`, `test_reply_with_url_queued` (không có call publisher, có `ApprovalItem` reason `affiliate`), `test_reply_needs_review_queued` (`agent_flag`), `test_reply_ok_records_interaction`.
  - `test_publish_with_product_queued`, `test_publish_product_not_assigned_refused`, `test_publish_affiliate_ratio_refused`, `test_publish_product_cooldown_refused`.
  - `test_budget_exhausted_refused` (ngân sách `posts=1`, đã 1 post), `test_queued_counts_toward_budget`.
  - `test_gap_refused`, `test_outside_active_hours_refused` (clock 03:00 VN), `test_paused_refused`.
  - `test_update_self_notes_too_long`, `test_update_self_notes_limit_3_per_day`.
  - `test_publisher_error_tracked`: `fake.raise_on["publish_text"]=RateLimited("x")` → trả `"ERROR (RateLimited)"`, `ctx.api_error_streak == 1`, `ctx.publisher_errors` có 1 phần tử; tool không raise.
  - `test_fetch_inbox_filters_handled_and_self`.
- [ ] **Step 2:** FAIL → viết → PASS.
- [ ] **Step 3:** Commit `feat(persona): add guarded persona tools`.

---

### Task 6: Context, prompt, vòng lặp, runner, cảnh báo

**Files:**
- Create: `src/persona_agent/context.py`, `loop.py`, `runner.py`, `src/agents/prompts/persona/persona_system_prompt.md`, `persona_wake_prompt.md`, `persona_reflect_prompt.md`, `src/telegram_bot/__init__.py`, `src/telegram_bot/notify.py`
- Modify: `tests/persona_agent/fakes.py` (thêm `ScriptedChatModel`)
- Test: `tests/persona_agent/test_context.py`, `test_loop.py`, `test_runner.py`, `tests/telegram_bot/test_notify.py`

**Interfaces:**
- Consumes: `load_prompt("persona", name)`, `get_llm`, Task 2–5.
- Produces:
  - `context.build_system_prompt(persona) -> str` — prompt hệ thống (luật chung: là một người thật với cá tính, không spam, link chỉ khi thật sự hợp, tôn trọng `REFUSED`, gọi `skip` khi không có gì đáng làm, lớp gốc thắng khi mâu thuẫn; `{core_prompt}`; `{self_notes}`; `{niche_keywords}`).
  - `context.build_wake_message(db, persona, now, *, inbox_count: int | None, reflect: bool, rng) -> str` — giờ địa phương, ngân sách còn lại, số inbox (`"?"` nếu None), kết quả duyệt có `decided_at` sau lần `wake` trước (gồm `edited_text` nếu khác `text`), 5 action `post` gần nhất; nối `persona_reflect_prompt.md` khi `reflect`.
  - `ScriptedChatModel(BaseChatModel)` trong fakes: nhận `list[AIMessage]`, trả lần lượt, `bind_tools` trả self; hết kịch bản → `AIMessage("xong")`.
  - `@dataclass LoopDeps`: `session_factory`, `service_factory`, `llm_factory: Callable[[Persona], BaseChatModel]` (mặc định `get_llm(provider=settings.PERSONA_LLM_PROVIDER, model=persona.llm_model or settings.PERSONA_LLM_MODEL)`), `now`, `sleep: Callable[[float], Awaitable[None]]` (mặc định `asyncio.sleep`), `rng: random.Random`, `alert: Callable[[str], None]` (mặc định `notify.send_admin_alert`).
  - `class PersonaLoop(persona_id: int, deps: LoopDeps)`: `consecutive_failures: int`, `api_error_streak: int`; `next_sleep_seconds(persona, now) -> float` (ngoài giờ → `seconds_until_active + uniform(0, wake_min*60)`; trong giờ → `uniform(wake_min, wake_max)*60`); `async wake_once() -> str` trả `"paused"|"asleep"|"done"|"error"`; `async run_forever()` (bắt đầu bằng một lần ngủ ngẫu nhiên `uniform(0, wake_max*60)`, rồi lặp wake → sleep; `CancelledError` thoát sạch).
  - `wake_once`: load persona; paused → `"paused"`; ngoài giờ → `"asleep"`; rút `gap_minutes = uniform(gap_min, gap_max)`; `reflect = local.hour >= reflect_hour` và chưa có action `wake` hôm nay với `detail["reflect"]`; ghi action `wake`; `fetch_inbox` (lỗi → `inbox_count=None`); `create_react_agent(llm, tools, prompt=system)` rồi `ainvoke({"messages": [HumanMessage(msg)]}, {"recursion_limit": 2*max_steps + 1})`; `GraphRecursionError` coi như kết thúc bình thường. Sau lượt: copy `ctx.api_error_streak` sang loop (streak giữ qua các lượt). Có `AuthExpired`/`AccountInactive` trong `ctx.publisher_errors` → pause; `api_error_streak >= 3` → pause. Ngoại lệ khác → action `error` (`detail={"error": repr ngắn}`), `consecutive_failures += 1`, `>= 5` → pause; lượt thành công reset về 0. Pause luôn gọi `memory.pause_persona` + `deps.alert(f"⏸ {username}: {reason}")`.
  - `runner.acquire_runner_lock(engine, lock_path: str = ".persona_runner.lock") -> object | None` — Postgres: connection riêng giữ `pg_try_advisory_lock(727001)`; khác: `fcntl.flock(LOCK_EX | LOCK_NB)` trên file; trả handle hoặc None.
  - `class Supervisor(deps: LoopDeps, poll_seconds: float = 60)`: `tasks: dict[int, asyncio.Task]`; `async sync_once()` — persona không paused và `account.status == "active"` → có task; còn lại → cancel; `async run()`.
  - `runner.main()`: cấu hình logging, lock (None → log + `sys.exit(1)`), `asyncio.run(Supervisor(LoopDeps()).run())`. Chạy: `uv run python -m src.persona_agent.runner`.
  - `notify.send_admin_alert(text: str, *, client: httpx.Client | None = None) -> None` — POST `https://api.telegram.org/bot{token}/sendMessage` cho từng `TELEGRAM_ADMIN_CHAT_IDS`; token None → no-op; lỗi → `logger.warning("Gửi cảnh báo Telegram thất bại: %s", type(e).__name__)` (không in URL). Module gọi `logging.getLogger("httpx").setLevel(logging.WARNING)` và `httpcore` tương tự khi import.

- [ ] **Step 1: Test context** — `test_system_prompt_contains_layers` (core, self_notes, câu "lớp gốc thắng"); `test_wake_message_reports_decisions` (item approved có edited_text và item rejected sau wake trước xuất hiện; item quyết định trước wake trước thì không); `test_wake_message_reflect_section` chỉ có khi `reflect=True`.
- [ ] **Step 2: Test loop** (`FixedClock`, `sleep` giả ghi lại số giây, `alert` giả ghi lại chuỗi) —
  - `test_wake_runs_scripted_tools`: kịch bản `check_inbox` → `publish_post(text="chào")` → text cuối; assert `fake.calls` có `publish_text`, có action `wake` và `post`.
  - `test_reflect_only_once_per_day`: 22:30 hai lượt → chỉ lượt đầu `detail["reflect"] is True`.
  - `test_auth_expired_pauses`: `fake.raise_on["publish_text"]=AuthExpired("x")` → persona paused, `alert` được gọi 1 lần, không chứa `"SECRET_TKN"`.
  - `test_three_rate_limits_across_wakes_pause`: mỗi lượt một `RateLimited`; sau lượt 3 mới paused.
  - `test_five_llm_errors_pause`: LLM giả raise `RuntimeError` → action `error` × 5, paused ở lượt 5, không raise ra ngoài.
  - `test_next_sleep_seconds`: trong giờ nằm trong `[wake_min*60, wake_max*60]`; 03:00 với 07:00–23:00 ≥ `4*3600`.
  - `test_paused_persona_skips_llm`: LLM factory không được gọi.
- [ ] **Step 3: Test runner** — `test_lock_second_acquire_fails(tmp_path)` (engine SQLite, lần 2 → None); `test_supervisor_sync_starts_and_cancels`: 2 persona → 2 task; pause một → `sync_once` → còn 1 (dùng `LoopDeps` với `sleep` treo `asyncio.Event().wait`).
- [ ] **Step 4: Test notify** (respx) — `test_alert_posts_to_each_admin`; `test_alert_noop_without_token`; `test_alert_error_does_not_log_token(caplog)`: respx trả 500/raise `ConnectError` → không raise, `"abc123" not in caplog.text`.
- [ ] **Step 5:** FAIL → viết prompt + code → PASS. Kiểm tra toàn bộ: `uv run pytest`.
- [ ] **Step 6:** Commit `feat(persona): add persona loop, runner and alerts`.

---

### Task 7: Telegram bot

**Files:**
- Create: `src/telegram_bot/logic.py`, `src/telegram_bot/__main__.py`
- Modify: `pyproject.toml` (`python-telegram-bot>=21,<23`), `uv.lock` (`uv add`)
- Test: `tests/telegram_bot/__init__.py`, `tests/telegram_bot/test_logic.py`

**Interfaces:**
- Consumes: `ApprovalService` (Task 4), `memory.pause_persona/resume_persona`, `budget.remaining`.
- Produces:
  - `class BotPort(Protocol)`: `async send(chat_id: int, text: str, buttons: list[tuple[str, str]] | None = None) -> int` (trả message_id); `async edit(chat_id: int, message_id: int, text: str, buttons=None) -> None`.
  - `class BotLogic(bot: BotPort, *, admin_chat_ids: list[int], session_factory, approval_factory: Callable[[Session], ApprovalService])`:
    - `render(item: ApprovalItem) -> tuple[str, list[tuple[str, str]]]` — tên nhân vật, loại, bài gốc (`target_post_id` + `their_text` trong action queued nếu có), nội dung (`edited_text` nếu có), sản phẩm, lý do, ghi chú agent; nút `("✅ Duyệt", f"ap:{id}")`, `("✏️ Sửa", f"ed:{id}")`, `("🗑 Bỏ", f"rj:{id}")`.
    - `async push_pending()` — item `pending` chưa có `telegram_message_id` → gửi tới mọi admin, lưu `"chat:msg,..."`.
    - `async on_callback(chat_id: int, data: str) -> str` (text trả lời ngắn): chat không phải admin → `"Không có quyền"`; `ap` → approve, sửa mọi tin nhắn của item thành trạng thái cuối (thành công: `"✅ Đã đăng {result_post_id}"`, lỗi: `"❌ Lỗi: {error}"`); `ed` → `self.editing[chat_id] = id`, trả `"Gửi nội dung mới cho bản nháp #{id}"`; `rj` → reject + sửa tin; `ApprovalError` → `"Bản nháp không còn chờ duyệt"`.
    - `async on_text(chat_id: int, text: str) -> str | None` — nếu đang sửa: `set_edit`, xoá trạng thái, gửi lại bản render mới (có nút), trả `"Đã lưu bản sửa, bấm Duyệt để đăng"`; không đang sửa → None.
    - `async on_command(chat_id: int, command: str, args: list[str]) -> str` — `/pause <username>`, `/resume <username>`, `/status` (mỗi persona: username, paused/lý do, còn lại hôm nay, số pending); username không có → `"Không tìm thấy nhân vật"`; không phải admin → `"Không có quyền"`.
    - `async expire_job()` — `expire_due()` rồi sửa tin của từng item thành `"⌛ Hết hạn"`.
  - `__main__.py`: `Application.builder().token(settings.TELEGRAM_BOT_TOKEN.get_secret_value())`, adapter `PTBBot(BotPort)` (InlineKeyboardMarkup), `CallbackQueryHandler`, `CommandHandler` cho `pause`/`resume`/`status`, `MessageHandler(filters.TEXT & ~filters.COMMAND)`, `job_queue.run_repeating` cho `push_pending` (15s) và `expire_job` (300s); hạ logger `httpx`/`httpcore`/`telegram` xuống WARNING trước khi chạy; thiếu token → log lỗi rõ và thoát 1. Chạy: `uv run python -m src.telegram_bot`. Cần extra `python-telegram-bot[job-queue]`.

- [ ] **Step 1: Test** (`FakeBot` ghi lại send/edit, trả message_id tăng dần; `ApprovalService` với `FakePublisher`) —
  - `test_push_pending_sends_once_to_each_admin` (2 admin → 2 send, gọi lần 2 không gửi lại, `telegram_message_id == "1:1,2:2"`).
  - `test_approve_callback_publishes_and_edits`.
  - `test_edit_flow`: `ed:` → `on_text("bản mới")` → `ap:` → `fake.calls[-1][1] == "bản mới"`.
  - `test_reject_callback`, `test_double_approve_reports_not_pending`.
  - `test_approve_meta_error_shows_error` (tin nhắn bị sửa chứa `"❌ Lỗi"`).
  - `test_non_admin_ignored` (không có call publisher).
  - `test_expire_job_edits_messages`.
  - `test_pause_resume_status_commands`.
- [ ] **Step 2:** FAIL → `uv add "python-telegram-bot[job-queue]>=21,<23"` → viết → PASS.
- [ ] **Step 3:** Chạy thử khởi động không token: `uv run python -m src.telegram_bot` → thoát 1 với thông báo thiếu `TELEGRAM_BOT_TOKEN`.
- [ ] **Step 4:** Commit `feat(telegram): add approval bot`.

---

### Task 8: API quản lý

**Files:**
- Create: `src/api/routers/personas.py`, `src/api/routers/approvals.py`, `src/api/schemas/persona.py`
- Modify: `src/main.py` (include router)
- Test: `tests/api/test_personas_router.py`, `tests/api/test_approvals_router.py`

**Interfaces:**
- Consumes: Task 3, 4.
- Produces (prefix `/api/v1`):
  - `POST /personas` (201): body `account_id`, `core_prompt` + mọi trường cấu hình tuỳ chọn; account không có → 404; account đã có persona → 409.
  - `GET /personas`, `GET /personas/{id}`, `PATCH /personas/{id}` (mọi trường cấu hình, `self_notes` → `set_self_notes(source="user")`, `paused=false` → `resume_persona`), `DELETE /personas/{id}` (204).
  - `PUT /personas/{id}/products` body `{"product_ids": [..]}` → thay toàn bộ; id không tồn tại → 404.
  - `GET /personas/{id}/notes-history`, `POST /personas/{id}/notes-history/{history_id}/revert`.
  - `GET /personas/{id}/actions?kind=&since=&limit=50` (mới nhất trước, `limit` ≤ 200).
  - `GET /approvals?status=pending&persona_id=`, `POST /approvals/{id}/approve` body `{"edited_text": str | null}` → `DecisionResult` (lỗi Meta → 200 với `status="failed"` và `error`), `POST /approvals/{id}/reject`.
  - Dependency `get_approval_service(db=Depends(get_db)) -> ApprovalService` để test override. `ApprovalNotFound` → 404, `ApprovalNotPending` → 409.
  - `PersonaOut` có `username` (từ account) nhưng **không** có trường token nào.
  - Validation (422): `min <= max` cho `wake_*`, `gap_*`, `daily_*` (2 phần tử, ≥0); `wake_min >= 1`; `timezone` hợp lệ theo `ZoneInfo`; `0 <= reflect_hour <= 23`; `max_steps` 1–50; `self_notes` ≤ `self_notes_max_chars`.

- [ ] **Step 1: Test** — `test_create_persona_defaults`, `test_create_duplicate_409`, `test_create_unknown_account_404`, `test_patch_validation_422` (`wake_min=100, wake_max=10`; `timezone="Mars/X"`), `test_patch_self_notes_writes_history`, `test_resume_clears_reason`, `test_set_products`, `test_revert_notes`, `test_actions_filter_kind`, `test_persona_out_has_no_token` (`"SECRET_TKN" not in r.text`), `test_approve_endpoint`, `test_approve_twice_409`, `test_approve_meta_error_returns_failed`, `test_reject_endpoint`, `test_list_approvals_filter`.
- [ ] **Step 2:** FAIL → viết → PASS; `uv run pytest` toàn bộ PASS.
- [ ] **Step 3:** Commit `feat(api): add persona and approval endpoints`.

---

### Task 9: Tài liệu

**Files:**
- Modify: `README.md`, `CLAUDE.md`

- [ ] **Step 1:** README: mục "Persona agent" — tạo persona qua `/docs`, gán sản phẩm, chạy `uv run python -m src.persona_agent.runner` và `uv run python -m src.telegram_bot`, cấu hình `TELEGRAM_BOT_TOKEN`/`TELEGRAM_ADMIN_CHAT_IDS` (lấy chat id bằng cách nhắn bot rồi xem `getUpdates`), bảng các guard và giá trị mặc định, cách tự dừng và `/resume`.
- [ ] **Step 2:** CLAUDE.md: thêm 2 lệnh chạy vào Commands; mục kiến trúc "4. Persona agent (`src/persona_agent/`)" (ToolContext/guard trả `REFUSED:`, loop/supervisor, approvals dùng chung cho Telegram và API); thêm `TELEGRAM_*`, `PERSONA_LLM_*` vào Configuration; sửa mục UI: `src/main.py` là FastAPI, giao diện là React/Vite ở `src/view` (không phải Gradio).
- [ ] **Step 3:** `uv run pytest` PASS. Commit `docs: document persona agent`.
