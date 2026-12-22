"""Does the story hold together? Finds contradictions in one story and keeps only those it can quote from both sides.

The pairwise judge sees plot holes and mostly lets good wording outweigh them (E4 in research/results-2026-12-22b.md),
so continuity is measured on its own.
"""

from __future__ import annotations

from storybench.llm.client import LLMClient, build_request
from storybench.runs import parse_json
from storybench.validate.reinterp_check import find_pos

PROMPT = """You check fiction for continuity errors. Read the story and list places where it contradicts itself: a fact,
event, time, place, object, or a character's knowledge or behaviour that cannot be true together with something stated
elsewhere in the same story, and that the story does not explain.

These are not errors: magic or odd events that the story's world allows, a character lying or being wrong, a change
the story shows happening, open questions, or style. Many stories have no errors; an empty list is a good answer.

=== STORY ===
{story}
=== END ===

Answer as JSON:
{{"errors": [{{"first": "quote, word for word, the first passage",
  "second": "quote, word for word, the passage that contradicts it",
  "why": "one sentence",
  "severity": 1-5 (1 = trivial slip, 3 = a careful reader is bothered, 5 = breaks the plot)}}]}}"""


def score(raw: str, story: str) -> dict:
    """severity: the worst contradiction whose two quotes are both in the text and are different passages."""
    kept = []
    for e in (parse_json(raw) or {}).get("errors") or []:
        if not isinstance(e, dict):
            continue
        a, b = find_pos(str(e.get("first", "")), story), find_pos(str(e.get("second", "")), story)
        try:
            severity = min(5.0, max(1.0, float(e.get("severity"))))
        except (TypeError, ValueError):
            continue
        if a != -1 and b != -1 and a != b:
            kept.append({**e, "severity": severity})
    return {"severity": max((e["severity"] for e in kept), default=0.0), "errors": kept,
            "parsed": parse_json(raw) is not None}


async def check(client: LLMClient, model, story: str) -> dict:
    req = build_request(model, [{"role": "user", "content": PROMPT.format(story=story)}],
                        max_tokens=1200, temperature=0, seed=0, json_mode=True)
    return score((await client.complete(req)).text, story)
