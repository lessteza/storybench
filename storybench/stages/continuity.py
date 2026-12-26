"""Does the story hold together? Finds contradictions in one story and keeps only those it can quote from both sides.

The pairwise judge sees plot holes and mostly lets good wording outweigh them (E4 in research/results-2026-12-22b.md),
so continuity is measured on its own.
"""

from __future__ import annotations

import asyncio

from storybench.config import Manifest, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci
from storybench.runs import load_stories, parse_json, read_jsonl, run_dir, write_jsonl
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


SERIOUS = 3  # in tests, 39% of stories with a planted hole reach this and 4% of sound ones


async def run_continuity(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    registry = load_registry()
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    rows: list[dict] = []
    progress(f"continuity: {len(stories)} stories x {len(manifest.continuity_checkers)} checkers")

    async def one(checker: str, s: dict) -> None:
        row = {"checker": checker, "checker_family": registry[checker].family,
               **{k: s[k] for k in ("story_id", "writer", "family", "prompt_id", "words")}}
        try:
            row |= await check(client, registry[checker], s["text"])
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"
        rows.append(row)

    await asyncio.gather(*(one(c, s) for c in manifest.continuity_checkers for s in stories))
    rows.sort(key=lambda r: (r["checker"], r["story_id"]))
    write_jsonl(run_dir(manifest.run_id) / "continuity.jsonl", rows)
    return rows


def report(rows: list[dict]) -> list[str]:
    """Share of each writer's stories with a serious contradiction. Unreadable answers are left out and counted."""
    if not rows:
        return []
    ok = [r for r in rows if r.get("parsed")]
    out = ["## C. Holds together", "", "The score is the mean severity of each story's worst contradiction, quoted from both sides (lower is "
           "better; 90% intervals resample prompts). The check misses many holes, so compare writers, not single stories.", ""]
    for c in sorted({r["checker"] for r in rows}):
        out += [f"### Checker: {c}", "", "| Writer | Mean severity (0-5) | Serious contradiction | Any contradiction | Stories | Mean words |",
                "|---|---|---|---|---|---|"]
        for w in sorted({r["writer"] for r in rows}):
            rs = [r for r in ok if r["checker"] == c and r["writer"] == w]
            if rs:
                m, lo, hi = clustered_ci((r["prompt_id"], r["severity"] >= SERIOUS) for r in rs)
                severity = "{:.2f} ({:.2f}-{:.2f})".format(*clustered_ci((r["prompt_id"], r["severity"]) for r in rs))
                out.append(f"| {w} | {severity} | {m:.2f} ({lo:.2f}-{hi:.2f}) | {sum(r['severity'] > 0 for r in rs) / len(rs):.2f} | "
                           f"{len(rs)} | {sum(r['words'] for r in rs) / len(rs):.0f} |")
        out.append("")
    return out + [f"- {len(rows) - len(ok)} of {len(rows)} checks failed or were unreadable.", ""]
