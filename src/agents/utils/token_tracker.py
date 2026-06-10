import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage

from src.core.logger import get_logger

logger = get_logger(__name__)

LOGS_DIR = Path("logs/token_usage")


def extract_usage(response: AIMessage, node_name: str) -> dict:
    meta = getattr(response, "usage_metadata", None) or {}
    usage = {
        "node": node_name,
        "input_tokens": meta.get("input_tokens", 0),
        "output_tokens": meta.get("output_tokens", 0),
        "total_tokens": meta.get("total_tokens", 0),
    }
    logger.info(
        "[token_usage] node=%s input=%d output=%d total=%d",
        node_name,
        usage["input_tokens"],
        usage["output_tokens"],
        usage["total_tokens"],
    )
    return usage


def write_token_log(profile_id: str, token_usage: list[dict]) -> Path:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    nodes: dict[str, Any] = {}
    total = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    for entry in token_usage:
        node = entry.get("node", "unknown")
        nodes[node] = {
            "input_tokens": entry.get("input_tokens", 0),
            "output_tokens": entry.get("output_tokens", 0),
            "total_tokens": entry.get("total_tokens", 0),
        }
        total["input_tokens"] += entry.get("input_tokens", 0)
        total["output_tokens"] += entry.get("output_tokens", 0)
        total["total_tokens"] += entry.get("total_tokens", 0)

    log = {
        "run_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "profile_id": profile_id,
        "nodes": nodes,
        "total": total,
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = LOGS_DIR / f"{profile_id}_{ts}.json"
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2))
    logger.info("[token_usage] log written to %s", log_path)
    return log_path


def summarize_token_usage(token_usage: list[dict]) -> str:
    if not token_usage:
        return "No token usage recorded."

    lines = ["| Node | Input | Output | Total |", "|------|-------|--------|-------|"]
    total_in = total_out = total_all = 0

    for entry in token_usage:
        i = entry.get("input_tokens", 0)
        o = entry.get("output_tokens", 0)
        t = entry.get("total_tokens", 0)
        total_in += i
        total_out += o
        total_all += t
        lines.append(f"| {entry.get('node', '?')} | {i:,} | {o:,} | {t:,} |")

    lines.append(f"| **TOTAL** | **{total_in:,}** | **{total_out:,}** | **{total_all:,}** |")
    return "\n".join(lines)
