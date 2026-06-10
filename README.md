# Threads Farmer

An AI-powered agent system that crawls Threads (Meta) posts, analyzes social trends, and automatically generates scored content ideas for affiliate marketing — with a FastAPI backend and a React web UI to manage the whole pipeline.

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

## Scripts

```bash
# Export all DB tables to JSONL (default: ./exports/)
uv run python -m scripts.export_db
uv run python -m scripts.export_db --output-dir ./backup/2026-06-08
uv run python -m scripts.export_db --tables posts products ideas

# Import JSONL back into DB
uv run python -m scripts.import_db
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
