from pathlib import Path

_PROMPTS_DIR = Path(__file__).parent


def load_prompt(module: str, prompt_name: str) -> str:
    path = _PROMPTS_DIR / module / f"{prompt_name}.md"
    return path.read_text(encoding="utf-8")
