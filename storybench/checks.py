"""Machine-checkable constraints. Each prompt lists its own under `checks` in prompts.yaml.

A diagnostic: it shows whether a model kept to the form it was given, not whether the story is good.
"""

from __future__ import annotations

import re
import unicodedata

from storybench.config import Prompt

_ABBREV = re.compile(r"\b(mr|mrs|ms|dr|st|jr|sr|vs|etc|a\.m|p\.m)\.", re.IGNORECASE)


def _plain(text: str) -> str:
    """Accents removed, so that "é" counts as "e"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def count_sentences(text: str) -> int:
    text = _ABBREV.sub(lambda m: m.group(1), text)
    text = re.sub(r"\.{2,}|…", ",", text)  # an ellipsis is a pause, not an ending
    ends = len(re.findall(r"[.!?]+[\"'”’)\]*_]*(?=\s+[\"'“‘(\[*_]*[A-Z0-9]|\s*$)", text))
    return ends or (1 if text.strip() else 0)


def no_letter(title: str, text: str, *, letter: str) -> tuple[bool, str]:
    words = [w for w in re.findall(r"[^\W\d_]+", f"{title} {text}") if letter.lower() in _plain(w).lower()]
    return not words, f"{len(words)} words with '{letter}'" + (f", e.g. {', '.join(words[:3])}" if words else "")


def max_sentences(title: str, text: str, *, n: int) -> tuple[bool, str]:
    k = count_sentences(text)
    return k <= n, f"{k} sentences (limit {n})"


CHECKS = {"no_letter": no_letter, "max_sentences": max_sentences}


def run_checks(prompt: Prompt, title: str, text: str) -> list[dict]:
    out = []
    for spec in prompt.checks:
        kind = spec["type"]
        if kind not in CHECKS:
            raise ValueError(f"unknown check {kind!r} in prompt {prompt.id}")
        ok, detail = CHECKS[kind](title, text, **{k: v for k, v in spec.items() if k != "type"})
        out.append({"check": kind, "ok": ok, "detail": detail})
    return out
