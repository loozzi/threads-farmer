# Persona Agent — hành vi tự chủ của nhân vật trên Threads

Ngày: 2026-11-19 · Trạng thái: chờ duyệt · Dựa trên: `2026-11-19-threads-publisher-design.md` (đã merge)

## 1. Mục đích

Người dùng chạy **nhiều nhân vật ảo song song**, mỗi nhân vật là một tài khoản Threads do người dùng
cấu hình. Mỗi nhân vật tự sống trên Threads: đăng bài, trả lời người bình luận/mention, chủ động đi
bình luận bài người khác để được biết đến, và thỉnh thoảng chia sẻ link affiliate **một cách tự nhiên**.
Mục tiêu là xây hình ảnh nhân vật, **không** phải spam link.

Publisher (đã có) cung cấp *năng lực*. Spec này bổ sung *hành vi*: ai quyết định làm gì, khi nào,
theo luật nào, và người dùng giám sát ra sao.

## 2. Mục tiêu / Không mục tiêu / Phản mục tiêu

**Mục tiêu**
- Mỗi nhân vật là một **agent tự do** (LLM + tool) chạy vòng lặp riêng: ngủ ngẫu nhiên → thức dậy →
  tự chọn việc (đăng, trả lời, đi bình luận, tự ghi chép) → ngủ tiếp.
- Persona 2 lớp: **lớp gốc** do người dùng viết (agent không sửa được) + **lớp tự ghi chép** do agent
  tự cập nhật, có lịch sử và khôi phục được.
- **Tần suất do người dùng cài cho từng nhân vật**, dạng khoảng ngẫu nhiên, trong khung giờ thức.
- **Duyệt kiểu lai (C):** bài/reply thường tự đăng; mọi nội dung có link affiliate hoặc bị đánh dấu
  nhạy cảm vào **hàng chờ duyệt** qua **Telegram**.
- Luật cứng nằm **trong code của tool**, không phụ thuộc LLM nhớ prompt.
- Bộ nhớ: đã nói gì với ai, đã đăng sản phẩm nào, khi nào.
- Tự dừng an toàn + báo Telegram khi Meta báo lỗi token/giới hạn liên tục.
- API quản lý (FastAPI) cho persona, hàng chờ, lịch sử ghi chép, nhật ký hành động.

**Không mục tiêu (lần này)**
- Đăng video; sinh ảnh (bài của agent là text, hoặc ảnh từ URL có sẵn của sản phẩm nếu có).
- Like (Threads API chính thức không có endpoint like).
- Backend cookie.
- Trang React mới (xem §9, quyết định của tôi).
- Chạy hàng trăm nhân vật (Celery/Redis) — kiến trúc để ngỏ, chưa làm.

**Phản mục tiêu (dù chạy được vẫn là thất bại)**
- Link affiliate xuất hiện trong bình luận vào bài người lạ, hoặc dày đặc trên profile.
- Các nhân vật của người dùng tương tác qua lại với nhau (dấu hiệu "cụm bot" → Meta khoá cả cụm).
- Nhịp hoạt động đều đặn như máy (đúng giờ, đúng khoảng cách).
- Nhân vật trôi khỏi lớp gốc sau vài tuần tự ghi chép.
- Lộ `access_token` hoặc token Telegram ra log/API.

## 3. Ràng buộc

- Dùng lại stack hiện có: LangGraph/LangChain, SQLAlchemy 2 + Alembic, FastAPI, httpx, pytest + respx.
- Mọi thao tác Threads đi qua `PublisherService` (đã kiểm tra trạng thái account, token, hạn mức Meta).
- LLM qua `get_llm(...)` như các node hiện tại.
- Múi giờ mặc định `Asia/Ho_Chi_Minh`.
- Test không gọi LLM thật hay Meta thật (fake LLM + `FakePublisher`).

## 4. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| A. Lập lịch + graph theo loại việc | Worker đọc lịch trong DB, chạy graph `post`/`reply`/`outreach`/`reflect` | Dễ kiểm soát, ít "người" hơn |
| **B. Agent tự do mỗi nhân vật (đã chọn)** | Mỗi nhân vật một vòng lặp, LLM tự chọn tool | Giống người nhất, ít code; tốn token hơn, khó đoán hơn |
| C. A + Celery/Redis | Hàng đợi phân tán | Thừa hạ tầng cho vài chục nhân vật |

Người dùng chọn **B**. Để giữ an toàn của B, **mọi luật cứng nằm trong tool** (§6): tool từ chối và
trả lý do bằng chữ, agent đọc lý do và tự điều chỉnh.

## 5. Kiến trúc

```
python -m src.persona_agent.runner      (tiến trình 1: các agent)
  Supervisor ── mỗi persona active → 1 asyncio task: PersonaLoop
      PersonaLoop: ngoài giờ thức → ngủ tới giờ thức
                   ngủ ngẫu nhiên [wake_min, wake_max] phút
                   thức dậy → build context → chạy agent (≤ max_steps tool call) → ghi log
  Supervisor định kỳ (mỗi 60s) đọc DB: thêm task cho persona mới bật, huỷ task persona bị tắt/pause.

python -m src.telegram_bot              (tiến trình 2: duyệt + báo động)
  Gửi bản nháp mới trong approval_queue → nút Duyệt / Sửa / Bỏ
  Duyệt → PublisherService đăng → cập nhật queue + agent_actions

FastAPI (đã có)                          (quản lý)
  /api/v1/personas, /api/v1/approvals, /api/v1/personas/{id}/actions, ...
```

Cấu trúc thư mục mới: `src/persona_agent/` (`runner.py`, `loop.py`, `context.py`, `tools.py`,
`guards.py`, `budget.py`, `memory.py`), `src/telegram_bot/`, prompt ở
`src/agents/prompts/persona/`.

Agent mỗi lần thức dậy là một lượt `create_react_agent` (LangGraph prebuilt) **không giữ hội thoại
giữa các lượt**; sự liên tục đến từ context dựng từ DB (§7). Nhờ vậy khởi động lại tiến trình không
mất gì.

## 6. Tool của agent và luật cứng (guard)

Mỗi tool gắn cố định với một persona. Từ chối = trả chuỗi `REFUSED: <lý do>` (không raise).

| Tool | Làm gì | Guard trong code |
|---|---|---|
| `check_inbox()` | Reply/mention mới chưa xử lý (lọc theo memory) | — |
| `read_thread(post_id)` | Đọc bài + các reply | — |
| `search_posts(keyword)` | Tìm bài công khai theo từ khoá ngách | — |
| `recall(username)` | Các lần đã nói chuyện với người này | — |
| `list_my_products()` | Sản phẩm affiliate gán cho persona + lần gần nhất được nhắc | — |
| `get_status()` | Ngân sách hôm nay còn lại, hàng chờ đang chờ, giờ hiện tại | — |
| `publish_post(text, product_id?)` | Đăng bài mới | budget `posts`; khoảng cách tối thiểu; có `product_id` hoặc có URL → **hàng chờ** sau khi qua guard tỷ lệ + cooldown sản phẩm |
| `reply(post_id, text, needs_review?)` | Trả lời trong thread **của chính mình** hoặc mention mình | budget `replies`; có URL → **hàng chờ** (chỉ khi người kia hỏi; agent ghi lý do); khớp chủ đề nhạy cảm hoặc `needs_review=true` → **hàng chờ** |
| `comment(post_id, text)` | Bình luận bài **người khác** (outreach) | budget `comments`; **cấm URL** (từ chối); tác giả là persona khác của hệ thống → từ chối; đã bình luận bài này rồi → từ chối; khớp chủ đề nhạy cảm → từ chối |
| `update_self_notes(notes)` | Ghi đè lớp tự ghi chép | ≤ `self_notes_max_chars`; lưu bản cũ vào lịch sử; tối đa 3 lần/ngày |
| `skip(reason)` | Không làm gì, kết thúc lượt | — |

Guard chung cho mọi tool ghi: persona không pause, đang trong giờ thức, và khoảng cách với hành động
công khai trước ≥ ngẫu nhiên trong `[gap_min, gap_max]` phút (rút một lần mỗi lượt).

- **Phát hiện URL:** regex `https?://`, `www.`, và domain dạng `x.y/...` (danh sách TLD phổ biến).
- **Chủ đề nhạy cảm:** danh sách từ khoá trong cấu hình persona (so khớp không dấu, không phân biệt
  hoa thường) + agent tự đặt `needs_review`.
- **Tỷ lệ affiliate:** trong `affiliate_window` bài đã đăng gần nhất (mặc định 5), số bài affiliate
  (đã đăng + đang chờ) < `affiliate_max_in_window` (mặc định 1).
- **Cooldown sản phẩm:** cùng `product_id` không được nhắc lại trong `product_cooldown_days` (mặc định 7).
- **Ngân sách ngày:** đầu mỗi ngày (theo giờ persona) rút ngẫu nhiên mục tiêu cho mỗi loại trong khoảng
  cấu hình; đếm từ `agent_actions` của hôm nay; bản nháp vào hàng chờ **cũng tính** vào ngân sách.
- **Tương tác chéo:** danh sách username của mọi account trong bảng `accounts`.
- Hạn mức Meta vẫn do `PublisherService` kiểm tra như cũ.

## 7. Context mỗi lượt thức dậy

System prompt (file `.md`) = luật chung + **lớp gốc** + **lớp tự ghi chép** (gốc thắng khi mâu thuẫn).
User message tóm tắt: giờ hiện tại, ngân sách còn lại, số mục inbox mới, kết quả duyệt từ lần trước
(bài nào được duyệt/bỏ, kèm sửa đổi của người dùng nếu có), 5 bài gần nhất của chính mình.
Agent dùng tool để đọc thêm. `max_steps` mặc định 15 tool call/lượt.

**Tự ghi chép (reflect):** lượt đầu tiên sau `reflect_hour` (mặc định 22h) mỗi ngày, user message
nhắc agent xem lại ngày hôm nay và cập nhật lớp tự ghi chép nếu muốn. Agent cũng có thể gọi
`update_self_notes` bất cứ lúc nào (giới hạn 3 lần/ngày).

## 8. Dữ liệu (bảng mới)

- `personas`: `id`, `account_id` (FK unique), `core_prompt` (text), `self_notes` (text),
  `self_notes_max_chars` (2000), `timezone`, `active_from`/`active_to` (giờ, mặc định 07:00–23:00),
  `wake_min`/`wake_max` (phút, 20/90), `gap_min`/`gap_max` (phút, 10/45),
  `daily_posts` / `daily_replies` / `daily_comments` (JSON `[min,max]`, mặc định `[1,3]`/`[5,20]`/`[5,15]`),
  `affiliate_window` (5), `affiliate_max_in_window` (1), `product_cooldown_days` (7),
  `sensitive_topics` (JSON list), `niche_keywords` (JSON list, gợi ý cho `search_posts`),
  `max_steps` (15), `reflect_hour` (22), `llm_model` (nullable; mặc định dùng model của hệ thống), `paused` (bool), `pause_reason`, `created_at`, `updated_at`.
- `persona_products`: `persona_id`, `product_id` (nhiều–nhiều).
- `persona_notes_history`: `persona_id`, `notes`, `source` (`agent`/`user`/`revert`), `created_at`.
- `agent_actions`: `persona_id`, `kind` (`post`/`reply`/`comment`/`queued`/`refused`/`notes`/`wake`/`error`),
  `target_post_id`, `counterpart_username`, `text`, `product_id`, `result_post_id`, `detail` (JSON),
  `created_at`. Đây vừa là nhật ký vừa là nguồn đếm ngân sách.
- `interactions`: `persona_id`, `counterpart_username`, `their_post_id`, `their_text`, `our_post_id`,
  `our_text`, `created_at` — nguồn cho `recall` và lọc inbox đã xử lý.
- `approval_queue`: `persona_id`, `kind` (`post`/`reply`), `target_post_id`, `text`, `product_id`,
  `reason` (`affiliate`/`sensitive`/`agent_flag`), `agent_note`, `status`
  (`pending`/`approved`/`rejected`/`expired`/`failed`), `edited_text`, `telegram_message_id`,
  `result_post_id`, `created_at`, `decided_at`, `expires_at` (post: 48h; reply: 12h).
- `daily_budgets`: `persona_id`, `date`, `posts`, `replies`, `comments` (mục tiêu đã rút).

## 9. Duyệt & báo động qua Telegram; quản lý qua API

- Cấu hình: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_CHAT_IDS` (chỉ các chat này được bấm). Không log token.
- Mỗi bản nháp: tên nhân vật, loại, bài gốc (nếu reply), nội dung, sản phẩm, lý do, ghi chú của agent.
  Nút **Duyệt** → đăng (dùng `edited_text` nếu có); **Sửa** → người dùng gửi tin nhắn kèm nội dung
  mới rồi bấm Duyệt; **Bỏ** → `rejected`. Hết hạn → `expired`, sửa tin nhắn Telegram.
- Duyệt mà Meta lỗi → `failed`, báo lại lỗi trên Telegram.
- **Tự dừng:** `AuthExpired`, `AccountInactive`, hoặc 3 lỗi `RateLimited`/`ThreadsApiError` liên tiếp
  → `paused=true` + `pause_reason` + tin nhắn Telegram. Lệnh `/pause <username>`, `/resume <username>`,
  `/status` trên Telegram.
- **API (FastAPI):** CRUD persona (gồm cấu hình + gán sản phẩm), xem/khôi phục lịch sử ghi chép,
  danh sách hàng chờ + duyệt/bỏ (cùng logic với Telegram), nhật ký hành động có lọc.
- **Quyết định của tôi:** trang React cho các API này để giai đoạn sau; lần này quản lý qua `/docs`
  và Telegram. Lý do: giữ phạm vi; API đủ để React gọi sau.

## 10. Lỗi & khởi động lại

- Lỗi LLM/ngoại lệ không mong đợi trong một lượt: ghi `agent_actions(kind=error)`, lượt kết thúc,
  vòng lặp ngủ tiếp (không chết task). 5 lượt lỗi liên tiếp → tự dừng + báo.
- Khởi động lại runner: mọi trạng thái trong DB; vòng lặp bắt đầu bằng một lần ngủ ngẫu nhiên.
- Chỉ chạy **một** runner (khoá advisory Postgres / file lock với SQLite); runner thứ hai thoát.

## 11. Kiểm thử

- Guard: từng luật ở §6 có test riêng (URL trong comment, tương tác chéo, tỷ lệ, cooldown, ngân sách,
  khoảng cách, giờ thức, nhạy cảm, độ dài ghi chép).
- Loop: fake LLM gọi chuỗi tool định sẵn; đồng hồ giả; kiểm tra ngủ/thức, reflect, tự dừng.
- Telegram: handler duyệt/sửa/bỏ/hết hạn với fake bot + `FakePublisher`.
- API: router test như các router hiện có.

## 12. Để lại cho người xây

- Thư viện Telegram (gợi ý `python-telegram-bot` v21, async, long polling).
- Chi tiết prompt hệ thống của persona (viết theo §6–7).
- Cách supervisor phát hiện thay đổi cấu hình (đọc lại mỗi lượt là đủ).
- Quote/repost không có trong bộ tool lần này (quyết định của tôi: ít giá trị, thêm rủi ro); thêm sau dễ.
