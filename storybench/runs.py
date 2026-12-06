"""Reading and writing per-run tables (JSONL under data/runs/<run_id>/)."""

from __future__ import annotations

import json
from pathlib import Path

from storybench.config import DATA


def run_dir(run_id: str) -> Path:
    d = DATA / "runs" / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    # split on "\n" only: splitlines() also breaks on U+2028 etc. inside story text
    return [json.loads(line) for line in path.read_text().split("\n") if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_stories(run_id: str, *, ok_only: bool = True) -> list[dict]:
    rows = read_jsonl(run_dir(run_id) / "stories.jsonl")
    return [r for r in rows if r["status"] == "ok"] if ok_only else rows


def paragraphs(text: str) -> list[str]:
    paras = [p.strip() for p in text.split("\n") if p.strip() and p.strip() != "***"]
    return paras


def parse_json(text: str) -> dict | None:
    """Lenient JSON extraction for small models: first {...} block that parses."""
    text = text.strip()
    try:
        out = json.loads(text)
        return out if isinstance(out, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        out = json.loads(text[start:i + 1])
                        return out if isinstance(out, dict) else None
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None
