# Threads Farmer

An AI-powered agent system for collecting and storing posts from Threads (Meta).

## Tech Stack

- **LangGraph / LangChain** — agent orchestration and LLM integration
- **SQLAlchemy 2.0** — ORM with connection pooling
- **Pydantic Settings** — type-safe configuration via `.env`
- **Alembic** — database migrations
- **Python 3.10+**

## Project Structure

```
src/
├── core/
│   ├── config.py       # Settings (pydantic-settings)
│   └── database.py     # Engine, pool, session helpers
├── models/
│   ├── base.py         # DeclarativeBase with created_at / updated_at
│   └── post.py         # Post ORM model
├── agents/
│   ├── nodes/          # LangGraph node definitions
│   ├── prompts/        # Prompt templates
│   └── schemas/        # Pydantic schemas for agent I/O
├── third_party/        # External API clients (Threads, etc.)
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

Edit `.env` with your values:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/threads_farmer
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
```

**3. Run database migrations**

```bash
alembic upgrade head
```

Or bootstrap directly (development only):

```python
from src.core.database import create_tables
create_tables()
```

**4. Run**

```bash
python -m src.main
```

## Session Usage

Two patterns are available depending on context:

```python
# Generator — for dependency injection (FastAPI, LangGraph nodes)
from src.core.database import get_db

for db in get_db():
    posts = db.query(Post).all()

# Context manager — for direct usage in scripts / services
from src.core.database import db_session

with db_session() as db:
    db.add(post)
```

## Database Models

| Model | Table  | Description          |
|-------|--------|----------------------|
| Post  | posts  | Threads post content |

### Post fields

| Column               | Type       | Notes                          |
|----------------------|------------|--------------------------------|
| post_id              | String     | Unique, indexed                |
| code                 | String     |                                |
| username / user_pk   | String     | Indexed                        |
| is_verified          | Boolean    |                                |
| caption              | Text       |                                |
| media_type           | Integer    | 1=image, 8=carousel, 19=text   |
| image_url            | Text       | Nullable                       |
| carousel_media       | JSON       | List of media dicts            |
| likes / replies / reposts / quotes / reshares | Integer | Engagement counts |
| thread_info          | JSON       | Thread metadata                |
| taken_at             | BigInteger | Unix timestamp                 |
| created_at / updated_at | DateTime | Auto-managed by Base          |
