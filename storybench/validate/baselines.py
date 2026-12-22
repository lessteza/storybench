"""Baseline judging methods, for comparing our judge against common practice with the same model.

- generic pairwise: "which story is better?" with no guidance (LMArena-style preference).
- rubric: score one story at a time on a fixed list of criteria and average them. This is
  written in the style of rubric benchmarks such as EQ-Bench Creative Writing and WritingBench
  (positive criteria plus a few penalties); it is our own rubric, not a copy of theirs.
A rubric "picks" the higher-scoring story in a pair; equal scores are a tie.
"""

from __future__ import annotations

from storybench.llm.client import build_request
from storybench.runs import parse_json
from storybench.stages.judge import JUDGE_PROMPTS, judge_request, parse_winner

GENERIC_TEMPLATE = """Here are two short stories written for the same prompt.

Prompt: {prompt}

=== STORY A ===
{a}

=== STORY B ===
{b}

Which story is better? Briefly explain, then on the final line write exactly "WINNER: A" or "WINNER: B"."""

RUBRIC_POSITIVE = [
    "Adherence to the prompt", "Imagery and descriptive quality", "Elegant, well-crafted prose",
    "Emotional depth and complexity", "Believable, well-developed characters", "Coherence",
    "Originality and creativity", "Engaging plot and pacing", "Consistent voice and tone",
    "Satisfying, well-earned ending",
]
RUBRIC_NEGATIVE = ["Clichéd or predictable", "Purple or overwrought prose", "Unearned emotional beats"]

RUBRIC_PROMPT = """You are an expert judge of creative writing. Score the story below on each criterion
from 0 to 10.{neg_note}

Prompt the story was written for: {prompt}

=== STORY ===
{story}
=== END ===

Answer only as JSON mapping each criterion to its score:
{schema}"""


def _schema() -> str:
    keys = RUBRIC_POSITIVE + RUBRIC_NEGATIVE
    return "{" + ", ".join(f'"{k}": 0-10' for k in keys) + "}"


def rubric_request(model, prompt: str, story: str) -> dict:
    note = (" For the last " + str(len(RUBRIC_NEGATIVE)) +
            " criteria (penalties), 10 means the problem is severe and 0 means absent.")
    text = RUBRIC_PROMPT.format(neg_note=note, prompt=prompt, story=story, schema=_schema())
    return build_request(model, [{"role": "user", "content": text}], max_tokens=600,
                         temperature=0, seed=0, json_mode=True)


def rubric_overall(raw: str) -> float | None:
    """Mean of positives and inverted penalties, 0-10. None if unusable."""
    d = parse_json(raw) or {}
    vals = []
    for k in RUBRIC_POSITIVE:
        v = _num(d.get(k))
        if v is not None:
            vals.append(v)
    for k in RUBRIC_NEGATIVE:
        v = _num(d.get(k))
        if v is not None:
            vals.append(10 - v)
    return sum(vals) / len(vals) if len(vals) >= len(RUBRIC_POSITIVE) else None


def pairwise_request(model, method: str, prompt: str, a: str, b: str) -> dict:
    version = "v1" if method == "ours" else method
    if version in JUDGE_PROMPTS:
        return judge_request(model, version, prompt, a, b)
    if method != "generic":
        raise ValueError(f"unknown pairwise method {method!r}")
    text = GENERIC_TEMPLATE.format(prompt=prompt, a=a, b=b)
    return build_request(model, [{"role": "user", "content": text}], max_tokens=400, temperature=0, seed=0)


__all__ = ["pairwise_request", "rubric_request", "rubric_overall", "parse_winner"]


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None
