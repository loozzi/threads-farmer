# Threads Farmer

An AI-powered agent system that crawls Threads (Meta) posts, analyzes social trends, and automatically generates scored content ideas for product promotion.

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
2. **get_posts** — fetch recent Threads posts via crawler
3. **get_products** — load products available for promotion
4. **analysis_profile_insight** — LLM analyzes the profile's style and audience
5. **analysis_social_insight** — LLM extracts trending topics and patterns from posts
6. **generate_idea** — LLM generates content ideas (Text / Image / Carousel)
7. **scoring_idea** — LLM scores each idea by relevance, engagement potential, and product fit

## Tech Stack

| Layer | Library |
|---|---|
| Agent orchestration | LangGraph + LangChain |
| LLM providers | OpenAI (`gpt-4o-mini`) / Google Gemini (`gemini-2.0-flash`) |
| Threads crawler | Custom HTTP client (Meta Graph API) |
| ORM | SQLAlchemy 2.0 |
| Migrations | Alembic |
| Config | Pydantic Settings |
| Python | 3.10+ |

## Project Structure

```
src/
├── agents/
│   ├── nodes/
│   │   └── planning/           # LangGraph node implementations
│   │       ├── get_profile_node.py
│   │       ├── get_posts_node.py
│   │       ├── get_products_node.py
│   │       ├── analysis_profile_insight_node.py
│   │       ├── analysis_social_insight_node.py
│   │       ├── generate_idea_node.py
│   │       └── scoring_idea_node.py
│   ├── schemas/
│   │   ├── state.py            # PlanningState (LangGraph global state)
│   │   ├── idea.py             # Idea Pydantic model
│   │   ├── scored_idea.py      # ScoredIdea Pydantic model
│   │   ├── post.py             # Post schema (agent layer)
│   │   └── product.py          # Product schema (agent layer)
│   └── prompts/                # Prompt templates
├── crawler/
│   └── threads/
│       ├── core/
│       │   └── threads_crawler.py   # ThreadsCrawler — HTTP client for Threads API
│       ├── schemas/                 # Pydantic models for raw API responses
│       └── utils/                   # Payloads, parsers, constants
├── models/
│   ├── base.py                 # DeclarativeBase with created_at / updated_at
│   ├── post.py                 # Post ORM model
│   ├── product.py              # Product ORM model
│   └── idea.py                 # Idea ORM model
├── core/
│   ├── config.py               # Settings (pydantic-settings, loaded from .env)
│   ├── database.py             # Engine, pool, session helpers
│   └── logger.py               # Structured logger
├── third_party/
│   ├── llm_factory.py          # get_llm() — returns BaseChatModel by provider
│   ├── openai_client.py
│   └── gemini_client.py
└── main.py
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
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/threads_farmer
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

# LLM — "openai" or "gemini"
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini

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

**5. Run**

```bash
python -m src.main
```

## LangGraph State

`PlanningState` is the global state passed between all nodes:

```python
class PlanningState(MessagesState):
    profile_id: str

    raw_posts: List[Post]
    raw_products: List[Product]

    profile_insight: str | None
    social_insight: str | None

    ideas: List[Idea]
    scored_ideas: List[ScoredIdea]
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
| Post | posts | Raw Threads post content |
| Product | products | Products available for promotion |
| Idea | ideas | Generated and scored content ideas |

### Idea fields

| Column | Type | Notes |
|---|---|---|
| profile_id | String | Target profile |
| title | Text | Content idea title |
| category | String | `Image` / `Text` / `Carousel` |
| content | Text | Full post content |
| image_candidates | JSON | List of image description candidates |
| product_url | String | Promoted product link |
| scores | JSON | Scoring breakdown from LLM |
| scheduled_at | DateTime | Planned publish time |
| is_executed | Boolean | Whether idea has been posted |
| executed_at | DateTime | Actual publish time |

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
