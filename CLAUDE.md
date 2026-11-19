# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
uv sync

# Run migrations
alembic upgrade head
alembic revision --autogenerate -m "<description>"

# Start database (PostgreSQL via Docker)
docker-compose up -d

# Run crawler manually
uv run python -m src.crawler.threads_scraper

# Run API server (FastAPI + uvicorn, auto-reload)
uv run python -m src.main
# Docs available at http://localhost:8001/docs

# Seed products table with sample data
uv run python -m scripts.seed_products

# Export all DB tables to JSONL (default: ./exports/)
uv run python -m scripts.export_db
uv run python -m scripts.export_db --output-dir ./backup/2026-06-08
uv run python -m scripts.export_db --tables posts products ideas

# Import JSONL back into DB
uv run python -m scripts.import_db

# Refresh Threads API tokens close to expiry (run daily)
uv run python -m scripts.refresh_tokens

# Run persona agents (one supervisor for all non-paused personas)
uv run python -m src.persona_agent.runner

# Run Telegram approval bot
uv run python -m src.telegram_bot

# Tests (pytest + respx, in-memory SQLite)
uv run pytest
```

Default `DATABASE_URL` falls back to SQLite (`sqlite:///./threads_farmer.db`) if not set — useful for local dev without Docker.

## Architecture

The system has two independent pipelines, a publisher module and a persona agent:

### 1. Crawler pipeline (`src/crawler/`)

`ThreadsCrawler` (`src/crawler/threads/core/threads_crawler.py`) is a raw HTTP client against the Meta Graph API. It supports unauthenticated (public feed) and cookie-authenticated modes, and optional proxy.

`threads_scraper.py` (at `src/crawler/`) orchestrates the crawl: paginates `get_news_feed`, fetches replies per post via `get_detail_post`, then upserts everything into `posts` via PostgreSQL `ON CONFLICT DO UPDATE`. The upsert updates engagement counts (likes, replies, reposts) on conflict.

### 2. Planning Agent pipeline (`src/agents/`)

A LangGraph graph with `PlanningState` as the shared state (defined in `src/agents/schemas/state.py`). All nodes read from and write to this state:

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

Node files live in `src/agents/nodes/planning/`. Each node is a standalone function that takes and returns `PlanningState`.

**Graph inputs** (passed to `ainvoke`): `profile_id`, `idea_limit`, `idea_style`, `token_usage: []`.

**Scoring dimensions** (`ScoredIdea`): `relevance_score`, `tone_score`, `creativity_score`, `affiliate_naturalness_score`, `virality_hook_score`, `cta_clarity_score`.

### 3. Publisher (`src/publisher/`)

Write side for Threads (posting, replying, quoting, reposting, reading replies/mentions, search, insights).

- `base.py` — the `ThreadsPublisher` Protocol, shared result models (`ThreadsPost`, `PublishedPost`, `Page[T]`, `PublishingLimit`) and the `PublisherError` hierarchy (`AuthExpired`, `RateLimited`, `CapabilityNotSupported`, `ThreadsApiError`, ...).
- `official/` — the official Threads Graph API backend: `client.py` (httpx, maps Meta error codes, redacts `access_token` from logs), `publisher.py` (container → poll → publish), `auth.py` (OAuth URL, HMAC state, long-lived token exchange/refresh).
- `factory.get_publisher(account)` chooses the backend from `accounts.backend` (`official`; `cookie` is reserved and raises `CapabilityNotSupported`).
- `service.PublisherService(db)` is the only entry point used by callers: checks the account status, validates/refreshes the token, checks quota before posting, increments `post_count`, and `publish_idea` marks an idea as executed.

Consumers: `src/api/routers/threads.py` + `threads_auth.py` (REST, exceptions → HTTP status via `register_publisher_error_handlers`), and `src/agents/tools/build_threads_tools(account_id)` (LangChain tools that return errors as text). Never return or log `access_token`.

### 4. Persona agent (`src/persona_agent/`)

One free agent (`langchain.agents.create_agent`) per `Persona` (one account each). The user-written `core_prompt` always wins over the agent-editable `self_notes` (history in `persona_notes_history`).

- `tools.build_persona_tools(ToolContext)` — the only way the agent acts. Every write tool runs code guards (`guards.py`, `budget.py`, `timeutil.py`) first and returns `REFUSED: <reason>` (logged as an `agent_actions` row with `kind="refused"`) instead of raising. Affiliate/URL/sensitive content returns `QUEUED: ...` via the approval queue.
- `approvals.ApprovalService` — the queue (`approval_items`), shared by the Telegram bot (`src/telegram_bot/logic.py`) and the REST API (`src/api/routers/approvals.py`). Approval by a human bypasses gap/active-hours/budget guards.
- `loop.PersonaLoop` — wake → build context (`context.py`) → run agent → sleep a random interval; auto-pauses on `AuthExpired`/`AccountInactive`, 3 API errors in a row, or 5 failed wakes, and alerts via `telegram_bot.notify`.
- `runner.Supervisor` — single process (advisory lock 727001 / file lock) that syncs running loops with non-paused personas every minute.
- Persona prompts live in `src/agents/prompts/persona/`. Tests use `tests/persona_agent/fakes.py` (`make_persona`, `FixedClock`, `FakePublisher`, `ScriptedChatModel`).

### Prompts

Prompt files are `.md` files under `src/agents/prompts/<module>/`. They are loaded by `load_prompt(module, prompt_name)` in `src/agents/prompts/prompt_manager.py` — each node calls this directly and uses `.format(...)` for interpolation. System and user prompts are separate files (e.g. `generate_idea_system_prompt.md` / `generate_idea_prompt.md`).

### LLM access

`get_llm()` in `src/third_party/llm_factory.py` returns a cached `BaseChatModel` keyed by `(provider, model, temperature)` via `@lru_cache`. The nodes currently call `get_llm(provider='openai', model='gemini-advanced')` — this intentionally uses an OpenAI-compatible client pointed at a proxy that serves a Gemini model. To switch providers globally, change `LLM_PROVIDER` in `.env` and update the `get_llm(...)` calls in the affected nodes.

### Token tracking

Each node calls `extract_usage(raw, "node_name")` from `src/agents/utils/token_tracker.py` and appends the result to `state["token_usage"]` (an `Annotated[List, operator.add]` field — LangGraph merges all node contributions automatically). After the graph run, `write_token_log()` saves a JSON file to `logs/token_usage/<profile>_<timestamp>.json`, and `summarize_token_usage()` returns a Markdown table returned by the ideas API and shown in the web UI.

### Key schema boundary

There are two distinct `Post` types — do not confuse them:

- `src/crawler/threads/schemas/threads.py` — raw API response (Pydantic), used by the crawler
- `src/agents/schemas/post.py` — agent-layer schema, used inside `PlanningState`
- `src/models/post.py` — SQLAlchemy ORM model for persistence

Same pattern applies to `Product` and `Idea`. `src/publisher/base.py::ThreadsPost` is a fourth post type — the official Threads API response, used only by the publisher.

### Database sessions

Two session helpers in `src/core/database.py`:

- `get_db()` — generator for dependency injection (LangGraph nodes, FastAPI)
- `db_session()` — context manager for direct script usage

Both auto-commit on success and rollback on exception. `expire_on_commit=False` is set so ORM objects remain accessible after commit without re-querying.

### UI

`src/main.py` is the FastAPI app (routers under `src/api/routers/`, prefix `/api/v1`). The frontend is a React/Vite app in `src/view/` that talks to that API — there is no Gradio UI.

## Configuration

All settings are in `src/core/config.py` via `pydantic-settings`. Loaded from `.env`. Key groups:

- `DATABASE_URL` + pool settings (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `DB_POOL_PRE_PING`)
- `LLM_PROVIDER` = `"openai"` | `"gemini"` + provider-specific keys and model names
- `OPENAI_BASE_URL` / `GEMINI_BASE_URL` — set these to route through a proxy or custom endpoint
- `THREADS_APP_ID` / `THREADS_APP_SECRET` / `THREADS_REDIRECT_URI` / `THREADS_API_VERSION` — Meta app for the official Threads API (see README "Connecting to the Threads API")
- `TELEGRAM_BOT_TOKEN` (secret — never log it) / `TELEGRAM_ADMIN_CHAT_IDS` — approval bot and alerts; an empty token disables alerts
- `PERSONA_LLM_PROVIDER` / `PERSONA_LLM_MODEL` / `PERSONA_LLM_TEMPERATURE` (default 0.8) — default LLM for personas (`personas.llm_model` overrides the model per persona; the temperature only applies to personas)
- `DEBUG=true` enables SQLAlchemy query echo
