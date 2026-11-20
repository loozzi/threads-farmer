# Threads Farmer

An AI-powered agent system that crawls Threads (Meta) posts, analyzes social trends, and automatically generates scored content ideas for affiliate marketing — with a FastAPI backend and a React web UI to manage the whole pipeline.

> **Quick start (Vietnamese):** step-by-step guide to running the persona agent: [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md)

## Overview

The system has three parts:

1. **Crawler** — pulls posts from the Threads news feed (Meta Graph API) and upserts them into PostgreSQL
2. **Planning Agent** — a LangGraph pipeline that analyzes posts + products and generates scored content ideas
3. **Web UI + REST API** — FastAPI backend (port 8001) and a Vite/React frontend (Material 3 style) to browse data, manage products and Threads accounts, pick posts to analyze, and trigger generation

## How It Works

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
        __start__([<p>__start__</p>]):::first
        analysis_profile_insight_node(analysis_profile_insight_node)
        analysis_social_insight_node(analysis_social_insight_node)
        generate_idea_node(generate_idea_node)
        get_posts_node(get_posts_node)
        get_products_node(get_products_node)
        get_profile_node(get_profile_node)
        scoring_idea_node(scoring_idea_node)
        __end__([<p>__end__</p>]):::last
        __start__ --> get_posts_node;
        __start__ --> get_products_node;
        __start__ --> get_profile_node;
        analysis_profile_insight_node --> generate_idea_node;
        analysis_social_insight_node --> generate_idea_node;
        generate_idea_node --> scoring_idea_node;
        get_posts_node --> analysis_social_insight_node;
        get_products_node --> analysis_social_insight_node;
        get_profile_node --> analysis_profile_insight_node;
        scoring_idea_node --> __end__;
        classDef default fill:#f2f0ff,line-height:1.2
        classDef first fill-opacity:0
        classDef last fill:#bfb6fc
```

The **Planning Agent** runs a multi-step pipeline:

1. **get_profile** — load target profile metadata
2. **get_posts** — load posts from DB; if the caller passes `selected_post_ids`, only those posts are analyzed, otherwise top posts by engagement are picked automatically
3. **get_products** — load products available for promotion
4. **analysis_profile_insight** — LLM analyzes the profile's style and audience
5. **analysis_social_insight** — LLM extracts trending topics and patterns from posts
6. **generate_idea** — LLM generates content ideas (Text / Image / Carousel)
7. **scoring_idea** — LLM scores each idea on six dimensions: relevance, tone, creativity, affiliate naturalness, virality hook, CTA clarity

Token usage is tracked per node, logged to `logs/token_usage/`, and returned as a summary table in the API response.

## Tech Stack

| Layer | Library |
|---|---|
| Agent orchestration | LangGraph + LangChain |
| LLM providers | OpenAI (`gpt-4o-mini`) / Google Gemini (`gemini-2.0-flash`) |
| Threads crawler | Custom HTTP client (Meta Graph API) |
| API | FastAPI + Uvicorn |
| ORM / Migrations | SQLAlchemy 2.0 / Alembic |
| Config | Pydantic Settings |
| Frontend | React 19 + Vite + TypeScript + MUI (Material 3 monochrome theme) |
| Python | 3.10+ |

## REST API

Interactive docs at `http://localhost:8001/docs`. All routes are prefixed `/api/v1`.

| Method | Path | Description |
|---|---|---|
| POST | `/ideas/generate` | Run the planning agent (`profile_id`, `idea_limit`, `idea_style`, optional `post_ids`) |
| GET | `/ideas` | List ideas — filter by profile, category, executed state, search; sort by any score |
| GET / DELETE | `/ideas/{id}` | Get / delete one idea |
| PATCH | `/ideas/{id}/execute` | Mark an idea as posted to Threads |
| GET / POST | `/products` | List (search, paginate) / create products |
| DELETE | `/products/{id}` | Delete a product |
| GET | `/posts` | List crawled posts — filter by username, sort by engagement |
| POST | `/crawler/run` | Trigger crawler in the background (`num_posts`, optional cookies) |
| GET / POST | `/accounts` | List (search, status filter) / create Threads accounts |
| GET / PUT / DELETE | `/accounts/{id}` | Get / partial-update / delete an account |
| GET / POST | `/personas` | List / create personas (one per account) |
| GET / PATCH / DELETE | `/personas/{id}` | Get / partial-update (re-validated as a whole; `paused` pauses/resumes) / delete |
| PUT | `/personas/{id}/products` | Replace the products the persona may promote |
| GET | `/personas/{id}/notes-history` | History of `self_notes` (who changed it: `agent` / `user`) |
| POST | `/personas/{id}/notes-history/{hid}/revert` | Restore an earlier `self_notes` |
| GET | `/personas/{id}/actions` | Action log — filter `kind`, `since`, `limit` (≤ 200) |
| GET | `/approvals` | Approval queue — `status` (default `pending`), `persona_id` |
| POST | `/approvals/{id}/approve` | Publish a draft, optional `{"edited_text": ...}`; Meta errors return `status: "failed"` |
| POST | `/approvals/{id}/reject` | Discard a draft |

## Web UI

The frontend lives in `src/view/` — left sidebar navigation, light/dark monochrome theme, resizable table columns everywhere.

| Page | Features |
|---|---|
| Dashboard | Quick stats (ideas, pending ideas, products, crawled posts), latest ideas, top posts by likes |
| Ideas | Filter/sort/search table, detail dialog with full content and per-dimension scores, mark-as-posted, delete |
| Generate | Pick posts to analyze via checkboxes (selection survives paging), choose a Threads account from the DB (auto-fills profile and style) or enter manually, results table + token usage summary |
| Products | Search, create, delete affiliate products |
| Posts | Browse crawled posts, sort by engagement, full caption dialog |
| Accounts | Manage Threads accounts: username, display name, manually-pasted cookie, post count, content style, status (active / inactive / banned) |
| Crawler | Trigger a background crawl with optional auth cookies |

## Project Structure

```
src/
├── agents/
│   ├── graphs/                 # LangGraph graph definition
│   ├── nodes/planning/         # Node implementations (one file per node)
│   ├── schemas/                # PlanningState, Idea, ScoredIdea, Post, Product
│   ├── prompts/                # Prompt templates (.md, system/user pairs)
│   └── utils/token_tracker.py  # Per-node token usage tracking
├── api/
│   ├── routers/                # ideas, products, posts, crawler, accounts
│   ├── schemas/                # Request/response Pydantic models
│   └── deps.py                 # get_db dependency
├── crawler/
│   ├── threads_scraper.py      # Crawl orchestration + DB upsert
│   └── threads/
│       ├── core/threads_crawler.py   # ThreadsCrawler — HTTP client
│       ├── schemas/                  # Pydantic models for raw API responses
│       └── utils/                    # Payloads, parsers, constants
├── models/                     # SQLAlchemy ORM: Post, Product, Idea, Account
├── core/
│   ├── config.py               # Settings (pydantic-settings, loaded from .env)
│   ├── database.py             # Engine, pool, session helpers
│   └── logger.py               # Structured logger
├── third_party/
│   └── llm_factory.py          # get_llm() — cached BaseChatModel by provider
├── view/                       # React frontend (Vite + TS + MUI)
│   └── src/
│       ├── pages/              # Dashboard, Ideas, Generate, Products, Posts, Accounts, Crawler
│       ├── components/         # ResizableTable, IdeaDetailDialog, Layout, ...
│       └── api/                # Typed fetch client
└── main.py                     # FastAPI app entrypoint
scripts/
├── seed_products.py            # Seed sample products
├── export_db.py                # Export all tables to JSONL
└── import_db.py                # Import JSONL back into DB
```

## Setup

**1. Clone and install dependencies**

```bash
git clone <repo-url>
cd threads-farmer
uv sync
```

**2. Configure environment**

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Database (falls back to sqlite:///./threads_farmer.db if unset)
DATABASE_URL=postgresql://user:password@localhost:5432/threads_farmer
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

# LLM — "openai" or "gemini"
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
# OPENAI_BASE_URL=...   # route through a proxy / custom endpoint

# Or Gemini
# LLM_PROVIDER=gemini
# GOOGLE_API_KEY=...
# GEMINI_MODEL=gemini-2.0-flash
```

**3. Start database (Docker)**

```bash
docker-compose up -d
```

**4. Run migrations**

```bash
alembic upgrade head
```

**5. Run the API server** (port 8001, auto-reload)

```bash
uv run python -m src.main
```

**6. Run the frontend** (port 5173, proxies `/api` to 8001)

```bash
cd src/view
npm install
npm run dev
```

**Optional — seed sample products and run the crawler:**

```bash
uv run python -m scripts.seed_products
uv run python -m src.crawler.threads_scraper
```

## LangGraph State

`PlanningState` is the global state passed between all nodes:

```python
class PlanningState(MessagesState):
    profile_id: str
    idea_limit: int
    idea_style: str
    selected_post_ids: List[int]      # empty → auto-pick by engagement

    raw_posts: List[Post]
    raw_products: List[Product]
    profile_posts: List[Post]

    profile_insight: str | None
    social_insight: str | None

    ideas: List[Idea]
    scored_ideas: List[ScoredIdea]

    token_usage: Annotated[List[dict], operator.add]   # merged across nodes
```

## Threads Crawler

`ThreadsCrawler` supports both authenticated and unauthenticated modes:

```python
from src.crawler.threads.core.threads_crawler import ThreadsCrawler
from src.crawler.threads.schemas.utils import Cookies

# Unauthenticated (public feed only)
crawler = ThreadsCrawler()

# Authenticated
crawler = ThreadsCrawler(cookies=Cookies(csrftoken="...", ...))

# Methods
crawler.get_news_feed(limit=20)
crawler.search_by_keyword("ai marketing", limit=10)
crawler.get_detail_post(post_id="...", limit=10)
```

Proxy support:

```python
crawler = ThreadsCrawler(proxy="http://proxy-host:port")
```

## Connecting to the Threads API

Posting and interacting go through the **official Threads API** (`src/publisher/`). Reading the feed is still handled by the crawler. Personal use does not require App Review: the app stays in Development mode and the agent's account is added as a tester.

**1. Create a Meta app**

- Go to [developers.facebook.com/apps](https://developers.facebook.com/apps) → *Create app* → use case **Access the Threads API**.
- In *Use cases → Access the Threads API → Customize*, enable the scopes:
  `threads_basic`, `threads_content_publish`, `threads_manage_replies`, `threads_read_replies`,
  `threads_manage_mentions`, `threads_manage_insights`, `threads_keyword_search`, `threads_delete`.
- Copy the *Threads app ID* / *Threads app secret* into `.env`:

```env
THREADS_APP_ID=...
THREADS_APP_SECRET=...
THREADS_REDIRECT_URI=https://<your-domain>/api/v1/threads/auth/callback   # only needed for OAuth
```

**2. Add the account as a Threads Tester**

- *App roles → Roles → Add people → Threads Tester* → enter the Threads username.
- On the Threads app (logged in as that account): *Settings → Account → Website permissions → Invites* → accept.

**3. Connect a token to an account** (the account must already exist in `accounts`, with `username` matching the Threads handle)

Option A, the quickest: use the *User Token Generator* in the app dashboard to generate a token, then:

```bash
curl -X POST localhost:8001/api/v1/threads/auth/<account_id>/token \
  -H 'Content-Type: application/json' \
  -d '{"access_token": "<token>", "long_lived": false}'
```

`long_lived: false` exchanges a short-lived token for a 60-day one. Pass `true` if the token is already long-lived. The server checks that the token belongs to the correct username; it never returns the token in responses.

Option B, OAuth: `THREADS_REDIRECT_URI` must be HTTPS (use `ngrok http 8001` for local dev) and be registered in *Redirect callback URLs*. Open the URL from `GET /api/v1/threads/auth/<account_id>/url`, log in, and Meta redirects back to `/callback`, which saves the token.

**4. Keep the token alive**

Tokens last 60 days. Run daily (cron):

```bash
uv run python -m scripts.refresh_tokens
```

Each publish call also refreshes the token automatically when it is within 7 days of expiry.

**5. Manual smoke test**

```bash
curl -X POST localhost:8001/api/v1/threads/<account_id>/posts \
  -H 'Content-Type: application/json' -d '{"text": "hello from the agent"}'
# → {"id": "<post_id>", ...}
curl -X POST localhost:8001/api/v1/threads/<account_id>/posts/<post_id>/reply \
  -H 'Content-Type: application/json' -d '{"text": "replying to myself"}'
curl localhost:8001/api/v1/threads/<account_id>/publishing-limit
```

Limits: text ≤ 500 characters, 250 posts and 1000 replies per 24h. Like/follow are not available in the official API (`501`).

**Using it from an agent**

```python
from src.agents.tools import build_threads_tools

tools = build_threads_tools(account_id=1)   # 11 LangChain tools: publish, reply, quote, repost, read, search, insights...
llm_with_tools = llm.bind_tools(tools)
```

Errors are returned to the LLM as text (`"ERROR (RateLimited): ..."`) and never raised.

## Persona Agent

Each persona is a free LangGraph agent bound to **one** Threads account. It wakes at random intervals during its active hours, reads its inbox, replies, comments on niche posts, writes its own posts and keeps short self-notes. Every write goes through hard guards in code; affiliate and sensitive content goes to an approval queue that a human decides on Telegram (or via the API).

### 1. Create a persona

1. Connect the Threads account first (see "Connecting to the Threads API").
2. Open `http://localhost:8001/docs` → `POST /api/v1/personas` with `account_id` and `core_prompt` (the persona's voice — written by you, the agent can never edit it). Everything else has defaults.
3. Assign products it may promote: `PUT /api/v1/personas/{id}/products` with `{"product_ids": [1, 2]}`.

The agent may rewrite its own `self_notes` (≤ `self_notes_max_chars`), but `core_prompt` always wins. Every change is kept in `notes-history` and can be reverted.

### 2. Run it

```bash
uv run python -m src.persona_agent.runner   # one supervisor runs every non-paused persona
uv run python -m src.telegram_bot           # approval bot
```

The runner takes a lock (Postgres advisory lock, or a file lock on SQLite), so a second runner exits instead of double-posting. It picks up personas added, paused or resumed within a minute.

### 3. Telegram approval

```env
TELEGRAM_BOT_TOKEN=123456:ABC...        # from @BotFather
TELEGRAM_ADMIN_CHAT_IDS=[123456789]     # who may approve
PERSONA_LLM_PROVIDER=openai
PERSONA_LLM_MODEL=gemini-advanced       # per-persona override: personas.llm_model
PERSONA_LLM_TEMPERATURE=0.8            # creativity for personas only
```

To find your chat id: send any message to the bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and read `message.chat.id`. Never commit or share the token.

Each draft is pushed to every admin with buttons **✅ Duyệt** (publish), **✏️ Sửa** (send the new text as the next message, then press Duyệt) and **🗑 Bỏ** (reject). Drafts expire after 48h (posts) / 12h (replies). Commands: `/status`, `/pause <username>`, `/resume <username>`.

### Guards (enforced in code, returned to the agent as `REFUSED: ...`)

| Guard | Default | Behaviour |
|---|---|---|
| Active hours | `active_from=07:00`, `active_to=23:00`, `timezone=Asia/Ho_Chi_Minh` | No actions outside; overnight windows supported |
| Wake interval | `wake_min=20`, `wake_max=90` minutes | Random sleep between wakes |
| Gap between public actions | `gap_min=10`, `gap_max=45` minutes | Random gap drawn per wake |
| Daily budget | `daily_posts=[1,3]`, `daily_replies=[5,20]`, `daily_comments=[5,15]` | A random number in range is drawn once per local day |
| Affiliate ratio | `affiliate_window=5`, `affiliate_max_in_window=1` | At most 1 affiliate post among the last 5 posts (pending drafts count) |
| Product cooldown | `product_cooldown_days=7` | Same product not promoted twice within 7 days |
| Links | — | Posts/replies with a URL or a product go to the approval queue; comments with a link are refused |
| Sensitive topics | `sensitive_topics=[]` | Matched without diacritics; posts/replies are queued, comments refused |
| Comments | — | Must have read the post first; never on own posts, other personas of the system, or the same post twice |
| Steps per wake | `max_steps=15` | Upper bound on agent tool calls per wake |
| Reflection | `reflect_hour=22` | Once a day the agent reviews its day and may update self-notes |

### Auto-pause and resume

A persona pauses itself (and alerts admins on Telegram) when the token expires or the account is inactive, after 3 Threads API errors in a row, or after 5 failed wakes in a row. The reason is stored in `pause_reason`. After fixing the cause, resume with `/resume <username>` on Telegram or `PATCH /api/v1/personas/{id}` with `{"paused": false}`.

## Database Models

| Model | Table | Description |
|---|---|---|
| Post | posts | Raw Threads post content (upserted by crawler) |
| Product | products | Products available for promotion |
| Idea | ideas | Generated and scored content ideas |
| Account | accounts | Threads accounts used for posting |

### Idea fields

| Column | Type | Notes |
|---|---|---|
| profile_id | String | Target profile |
| title | Text | Content idea title |
| category | String | `Image` / `Text` / `Carousel` |
| content | Text | Full post content |
| image_candidates | JSON | List of image description candidates |
| product_url | String | Promoted product link |
| scores | JSON | Per-dimension scoring breakdown from LLM |
| scheduled_at | DateTime | Planned publish time |
| is_executed | Boolean | Whether idea has been posted |
| executed_at | DateTime | Actual publish time |

### Account fields

| Column | Type | Notes |
|---|---|---|
| username | String | Unique Threads handle |
| display_name | String | Display name |
| cookie | Text | Auth cookie, pasted manually by the user |
| added_at | DateTime | When the account was added |
| post_count | Integer | Number of posts published |
| style | Text | Content style — auto-fills `idea_style` when generating |
| status | String | `active` / `inactive` / `banned` |
| backend | String | `official` (Threads API) / `cookie` (not implemented yet) |
| threads_user_id | String | Threads user id, populated when the token is connected |
| access_token | Text | Long-lived token — never returned by the API |
| token_expires_at / token_refreshed_at | DateTime | Used for automatic refresh |

## Scripts

```bash
# Export all DB tables to JSONL (default: ./exports/)
uv run python -m scripts.export_db
uv run python -m scripts.export_db --output-dir ./backup/2026-06-08
uv run python -m scripts.export_db --tables posts products ideas

# Import JSONL back into DB
uv run python -m scripts.import_db

# Refresh Threads tokens that are close to expiry
uv run python -m scripts.refresh_tokens

# Tests
uv run pytest
```

## Session Patterns

```python
# Generator — for dependency injection (FastAPI, LangGraph nodes)
from src.core.database import get_db

for db in get_db():
    ideas = db.query(Idea).all()

# Context manager — for scripts and services
from src.core.database import db_session

with db_session() as db:
    db.add(idea)
```
