"""
Import JSON Lines files into the database.

- Posts:    upsert on post_id (updates engagement counts)
- Products: upsert on id
- Ideas:    upsert on id

Usage:
    uv run python -m scripts.import_db
    uv run python -m scripts.import_db --input-dir ./backup/2026-06-08
    uv run python -m scripts.import_db --tables posts products ideas
    uv run python -m scripts.import_db --dry-run
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from src.core.config import settings
from src.core.database import SessionLocal, engine
from src.core.logger import get_logger
from src.models import Base, Post, Product, Idea

logger = get_logger(__name__)

TABLES: dict[str, type] = {
    "posts": Post,
    "products": Product,
    "ideas": Idea,
}

# Columns to update on conflict (excluding immutable identity columns)
UPSERT_UPDATE_COLS: dict[str, list[str]] = {
    "posts": ["likes", "replies", "reposts", "quotes", "reshares", "caption", "updated_at"],
    "products": ["name", "price", "commission_rate", "sold_count", "product_url", "updated_at"],
    "ideas": [
        "title", "category", "content", "image_candidates", "product_url",
        "scheduled_at", "scores", "is_executed", "executed_at", "updated_at",
    ],
}

CONFLICT_COLS: dict[str, list[str]] = {
    "posts": ["post_id"],
    "products": ["id"],
    "ideas": ["id"],
}

BATCH_SIZE = 500
IS_SQLITE = "sqlite" in settings.DATABASE_URL


def _build_upsert(model, rows: list[dict]):
    if IS_SQLITE:
        stmt = sqlite_insert(model).values(rows)
    else:
        stmt = pg_insert(model).values(rows)

    table_name = model.__tablename__
    update_cols = UPSERT_UPDATE_COLS[table_name]
    conflict_cols = CONFLICT_COLS[table_name]

    update_dict = {col: stmt.excluded[col] for col in update_cols if hasattr(stmt.excluded, col)}

    if IS_SQLITE:
        return stmt.on_conflict_do_update(
            index_elements=conflict_cols,
            set_=update_dict,
        )
    else:
        return stmt.on_conflict_do_update(
            index_elements=conflict_cols,
            set_=update_dict,
        )


def import_table(model, input_path: Path, dry_run: bool) -> int:
    if not input_path.exists():
        logger.warning("File not found, skipping: %s", input_path)
        return 0

    db = SessionLocal()
    total = 0
    try:
        with input_path.open("r", encoding="utf-8") as f:
            batch: list[dict] = []

            for line in f:
                line = line.strip()
                if not line:
                    continue
                batch.append(json.loads(line))

                if len(batch) >= BATCH_SIZE:
                    if not dry_run:
                        db.execute(_build_upsert(model, batch))
                        db.commit()
                    total += len(batch)
                    logger.info("  imported %d rows...", total)
                    batch = []

            if batch:
                if not dry_run:
                    db.execute(_build_upsert(model, batch))
                    db.commit()
                total += len(batch)

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    return total


def main():
    parser = argparse.ArgumentParser(description="Import .jsonl files into DB tables")
    parser.add_argument(
        "--input-dir",
        default="./exports",
        help="Directory containing .jsonl files (default: ./exports)",
    )
    parser.add_argument(
        "--tables",
        nargs="+",
        choices=list(TABLES.keys()),
        default=list(TABLES.keys()),
        help="Tables to import (default: all)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse files and count rows without writing to DB",
    )
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Run CREATE TABLE IF NOT EXISTS before importing (dev/new env)",
    )
    args = parser.parse_args()

    if args.create_tables:
        logger.info("Creating tables...")
        Base.metadata.create_all(bind=engine)

    input_dir = Path(args.input_dir)

    if args.dry_run:
        logger.info("DRY RUN — no data will be written")

    for table_name in args.tables:
        model = TABLES[table_name]
        input_path = input_dir / f"{table_name}.jsonl"
        logger.info("Importing '%s' ← %s", table_name, input_path)
        count = import_table(model, input_path, dry_run=args.dry_run)
        action = "would import" if args.dry_run else "imported"
        logger.info("Done: %s %d rows into '%s'", action, count, table_name)


if __name__ == "__main__":
    main()
