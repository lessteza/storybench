"""Would another writer have told it anyway? How often a writer's story is the one closer to a third writer's.

For one prompt, take a story by one writer as reference and ask which of two other writers' stories is closer to it (the
question tested in validate/closeness.py). A writer that is rarely the closer one is telling something the others do not.
Shuffled stories also look unlike everything else, so the report repeats the number for sound stories only.
"""

from __future__ import annotations

import asyncio
import itertools
import random
from collections import defaultdict

from storybench.config import Manifest, load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci
from storybench.runs import load_stories, read_jsonl, run_dir, write_jsonl
from storybench.stages.continuity import SERIOUS
from storybench.stages.judge import parse_winner
from storybench.validate.closeness import request


def plan_triplets(stories: list[dict], per_prompt: int, seed: int = 0) -> list[tuple[dict, dict, dict]]:
    """(reference, A, B) by three writers on one prompt. Every story is a candidate about equally often."""
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    for s in sorted(stories, key=lambda s: s["story_id"]):
        by_prompt[s["prompt_id"]].append(s)
    out = []
    for p in sorted(by_prompt):
        rng = random.Random(f"{seed}-{p}")
        pool = [(r, a, b) for a, b in itertools.combinations(by_prompt[p], 2) for r in by_prompt[p]
                if len({r["writer"], a["writer"], b["writer"]}) == 3]
        rng.shuffle(pool)
        used: dict[str, int] = defaultdict(int)
        for _ in range(min(per_prompt, len(pool))):
            k = min(range(len(pool)), key=lambda i: (used[pool[i][1]["story_id"]] + used[pool[i][2]["story_id"]], i))
            r, a, b = pool.pop(k)
            used[a["story_id"]] += 1
            used[b["story_id"]] += 1
            out.append((r, a, b) if rng.random() < 0.5 else (r, b, a))
    return out


async def run_originality(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    registry = load_registry()
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    triplets = plan_triplets(stories, manifest.originality_triplets)
    rows: list[dict] = []
    progress(f"originality: {len(triplets)} triplets x {len(manifest.originality_judges)} judges")

    async def one(judge: str, r: dict, a: dict, b: dict) -> None:
        row = {"judge": judge, "prompt_id": r["prompt_id"], **{f"{n}_{k}": s[k] for n, s in (("ref", r), ("a", a), ("b", b))
                                                              for k in ("story_id", "writer")}}
        try:
            text = (await client.complete(request(registry[judge], {"ref": r["text"], "a": a["text"], "b": b["text"]}))).text
            row |= {"verdict": parse_winner(text), "rationale": text}
        except Exception as e:
            row |= {"verdict": None, "error": f"{type(e).__name__}: {e}"}
        rows.append(row)

    await asyncio.gather(*(one(j, *t) for j in manifest.originality_judges for t in triplets))
    rows.sort(key=lambda r: (r["judge"], r["ref_story_id"], r["a_story_id"], r["b_story_id"]))
    write_jsonl(run_dir(manifest.run_id) / "originality.jsonl", rows)
    return rows


def sound_stories(run_id: str) -> set[str] | None:
    """Stories with no serious contradiction that win at least half their comparisons. None if either check has not run."""
    from storybench.stages.novelty import story_value
    checks = [r for r in read_jsonl(run_dir(run_id) / "continuity.jsonl") if r.get("parsed")]
    value = story_value(run_id)
    if not checks or not value:
        return None
    flagged = {r["story_id"] for r in checks if r["severity"] >= SERIOUS}
    return {r["story_id"] for r in checks if r["story_id"] not in flagged and value.get(r["story_id"], 0) >= 0.5}


def report(rows: list[dict], sound: set[str] | None = None) -> list[str]:
    if not rows:
        return []
    done = [r for r in rows if r["verdict"]]
    out = ["## E. Originality", "", "How often a writer's story is the one closer to a third writer's story for the same prompt "
           "(lower is more original; 0.50 is average for this pool; 90% intervals resample prompts). Broken stories also look "
           "unlike others, so read the last column: only stories with no serious contradiction that win at least half their "
           "comparisons. The number depends on who else is in the pool.", "",
           "**Do not rank writers by this.** It failed a placebo: the stronger writer is called closer even when the reference "
           "answers another prompt (E38, research/results-2026-12-26.md).", ""]
    for judge in sorted({r["judge"] for r in rows}):
        out += [f"### Judge: {judge}", "", "| Writer | Closer to others, all stories | Closer to others, sound stories |", "|---|---|---|"]
        picks: dict[str, list[tuple[str, str, bool]]] = defaultdict(list)
        for r in (r for r in done if r["judge"] == judge):
            for side in ("a", "b"):
                picks[r[f"{side}_writer"]].append((r["prompt_id"], r[f"{side}_story_id"], r["verdict"] == side.upper()))

        def cell(items: list) -> str:
            if not items:
                return "–"
            m, lo, hi = clustered_ci((p, won) for p, _, won in items)
            return f"{m:.2f} ({lo:.2f}-{hi:.2f}), {len({s for _, s, _ in items})} stories"
        for w in sorted(picks, key=lambda w: sum(x[2] for x in picks[w]) / len(picks[w])):
            kept = "checks not run" if sound is None else cell([x for x in picks[w] if x[1] in sound])
            out.append(f"| {w} | {cell(picks[w])} | {kept} |")
        out.append("")
    return out + [f"- {len(rows) - len(done)} of {len(rows)} questions failed or had no verdict.", ""]
