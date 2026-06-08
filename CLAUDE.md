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

# Run app
uv run python -m src.main
```

Default `DATABASE_URL` falls back to SQLite (`sqlite:///./threads_farmer.db`) if not set — useful for local dev without Docker.

## Architecture

The system has two independent pipelines:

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

LLM access goes through `get_llm()` in `src/third_party/llm_factory.py` — it reads `LLM_PROVIDER` from settings and returns a `BaseChatModel`. Results are cached via `@lru_cache`. Switching providers is done via env var, not code changes.

### Key schema boundary

There are two distinct `Post` types — do not confuse them:

- `src/crawler/threads/schemas/threads.py` — raw API response (Pydantic), used by the crawler
- `src/agents/schemas/post.py` — agent-layer schema, used inside `PlanningState`
- `src/models/post.py` — SQLAlchemy ORM model for persistence

Same pattern applies to `Product` and `Idea`.

### Database sessions

Two session helpers in `src/core/database.py`:

- `get_db()` — generator for dependency injection (LangGraph nodes, FastAPI)
- `db_session()` — context manager for direct script usage

Both auto-commit on success and rollback on exception. `expire_on_commit=False` is set so ORM objects remain accessible after commit without re-querying.

## Configuration

All settings are in `src/core/config.py` via `pydantic-settings`. Loaded from `.env`. Key groups:

- `DATABASE_URL` + pool settings (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, etc.)
- `LLM_PROVIDER` = `"openai"` | `"gemini"` + provider-specific keys and model names
- `DEBUG=true` enables SQLAlchemy query echo
