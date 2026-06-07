"""
Export all database tables to JSON Lines files.

Usage:
    uv run python -m scripts.export_db
    uv run python -m scripts.export_db --output-dir ./backup/2026-06-08
    uv run python -m scripts.export_db --tables posts products ideas
"""

import argparse
import json
import sys
from datetime import datetime, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.database import SessionLocal
from src.core.logger import get_logger
from src.models import Post, Product, Idea

logger = get_logger(__name__)

TABLES: dict[str, type] = {
    "posts": Post,
    "products": Product,
    "ideas": Idea,
}

BATCH_SIZE = 500


def _serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _row_to_dict(row) -> dict:
    return {
        col.name: _serialize(getattr(row, col.name))
        for col in row.__table__.columns
    }


def export_table(model, output_path: Path) -> int:
    db = SessionLocal()
    count = 0
    try:
        with output_path.open("w", encoding="utf-8") as f:
            offset = 0
            while True:
                batch = (
                    db.query(model)
                    .order_by(model.id)
                    .offset(offset)
                    .limit(BATCH_SIZE)
                    .all()
                )
                if not batch:
                    break
                for row in batch:
                    f.write(json.dumps(_row_to_dict(row), ensure_ascii=False) + "\n")
                count += len(batch)
                offset += BATCH_SIZE
                logger.info("  exported %d rows...", count)
    finally:
        db.close()
    return count


def main():
    parser = argparse.ArgumentParser(description="Export DB tables to .jsonl files")
    parser.add_argument(
        "--output-dir",
        default="./exports",
        help="Directory to write .jsonl files (default: ./exports)",
    )
    parser.add_argument(
        "--tables",
        nargs="+",
        choices=list(TABLES.keys()),
        default=list(TABLES.keys()),
        help="Tables to export (default: all)",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for table_name in args.tables:
        model = TABLES[table_name]
        output_path = output_dir / f"{table_name}.jsonl"
        logger.info("Exporting table '%s' → %s", table_name, output_path)
        count = export_table(model, output_path)
        logger.info("Done: %d rows written to %s", count, output_path)


if __name__ == "__main__":
    main()
