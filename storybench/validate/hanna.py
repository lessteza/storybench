"""Validate reader-process metrics against HANNA human ratings (Chhun et al., COLING 2022).

HANNA: 1,056 stories (96 WritingPrompts prompts x 10 systems + human), 3 raters each, 1-5
ratings of Relevance, Coherence, Empathy, Surprise, Engagement, Complexity. MIT licensed.

Reports Spearman correlations (overall, within human-written stories, and between
systems) next to the human ceiling: how well one rater predicts the mean of the other two.
"""

from __future__ import annotations

import asyncio
import csv
import random
from collections import defaultdict
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient
from storybench.runs import write_jsonl
from storybench.stages.read import read_story

HANNA_CSV = DATA / "external" / "hanna" / "hanna_stories_annotations.csv"
CRITERIA = ["Relevance", "Coherence", "Empathy", "Surprise", "Engagement", "Complexity"]
READER_METRICS = ["surprise", "reinterpretation", "earned_surprise", "coherence", "engagement",
                  "mean_stakes", "questions_answered"]


def load_hanna(path: Path = HANNA_CSV) -> list[dict]:
    by_story: dict[str, dict] = {}
    for r in csv.DictReader(open(path, newline="")):
        s = by_story.setdefault(r["Story ID"], {
            "story_id": f"hanna-{r['Story ID']}", "system": r["Model"],
            "prompt": r["Prompt"], "text": r["Story"], "ratings": defaultdict(list)})
        for c in CRITERIA:
            s["ratings"][c].append(float(r[c]))
    out = []
    for s in by_story.values():
        s["human"] = {c: sum(v) / len(v) for c, v in s["ratings"].items()}
        out.append(s)
    return out


def sample(stories: list[dict], per_system: int, human: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    by_sys = defaultdict(list)
    for s in sorted(stories, key=lambda s: s["story_id"]):
        by_sys[s["system"]].append(s)
    picked = []
    for system, pool in sorted(by_sys.items()):
        picked += rng.sample(pool, min(human if system == "Human" else per_system, len(pool)))
    return picked


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x: list[float], y: list[float]) -> float | None:
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if len(pairs) < 5:
        return None
    rx, ry = _ranks([p[0] for p in pairs]), _ranks([p[1] for p in pairs])
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx) ** 0.5
    vy = sum((b - my) ** 2 for b in ry) ** 0.5
    return cov / (vx * vy) if vx and vy else None


def human_ceiling(stories: list[dict], criterion: str) -> float | None:
    """Mean over raters of Spearman(one rater, mean of the other two)."""
    vals = []
    for k in range(3):
        one = [s["ratings"][criterion][k] for s in stories if len(s["ratings"][criterion]) == 3]
        rest = [(sum(s["ratings"][criterion]) - s["ratings"][criterion][k]) / 2
                for s in stories if len(s["ratings"][criterion]) == 3]
        if (r := spearman(one, rest)) is not None:
            vals.append(r)
    return sum(vals) / len(vals) if vals else None


async def run(reader_id: str, client: LLMClient, *, per_system: int, human: int,
              out_dir: Path, tag: str = "", progress=print) -> str:
    reader = load_registry()[reader_id]
    stories = sample(load_hanna(), per_system, human)
    progress(f"HANNA: reading {len(stories)} stories with {reader_id}")
    rows, done = [], 0

    async def one(s: dict) -> None:
        nonlocal done
        story = {"story_id": s["story_id"], "writer": s["system"], "prompt_id": s["prompt"][:40],
                 "title": "", "text": s["text"]}
        try:
            r = await read_story(client, reader, story)
        except Exception as e:
            r = {"error": f"{type(e).__name__}: {e}"}
        rows.append({**r, "story_id": s["story_id"], "system": s["system"], "human": s["human"]})
        done += 1
        if done % 20 == 0 or done == len(stories):
            progress(f"  {done}/{len(stories)}")

    await asyncio.gather(*(one(s) for s in stories))
    rows.sort(key=lambda r: r["story_id"])
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"hanna_reads_{reader_id}{tag}.jsonl", rows)
    report = build_report(rows, stories, reader_id)
    (out_dir / f"hanna_report_{reader_id}{tag}.md").write_text(report)
    return report


def _table(rows: list[dict], title: str) -> list[str]:
    out = [f"### {title} (n={len(rows)})", "",
           "| Reader metric | " + " | ".join(CRITERIA) + " |", "|---|" + "---|" * len(CRITERIA)]
    for m in READER_METRICS:
        xs = [float(r[m]) if r.get(m) is not None else None for r in rows]
        cells = []
        for c in CRITERIA:
            rho = spearman(xs, [r["human"][c] for r in rows])
            cells.append("–" if rho is None else f"{rho:+.2f}")
        out.append(f"| {m} | " + " | ".join(cells) + " |")
    return out + [""]


def build_report(rows: list[dict], stories: list[dict], reader_id: str) -> str:
    ok = [r for r in rows if "error" not in r]
    human_rows = [r for r in ok if r["system"] == "Human"]
    out = [f"# HANNA validation: reader {reader_id}", "",
           f"{len(ok)} of {len(rows)} stories read ({len(rows) - len(ok)} errors). Spearman correlations.", ""]
    ceil = {c: human_ceiling(stories, c) for c in CRITERIA}
    # Spearman-Brown: reliability of the 3-rater mean; sqrt = highest correlation a perfect
    # metric could reach with that noisy mean.
    rel = {c: (3 * max(v, 0) / (1 + 2 * max(v, 0))) if v is not None else None for c, v in ceil.items()}
    out += ["### Human ceiling (same sample)", "",
            "| | " + " | ".join(CRITERIA) + " |", "|---|" + "---|" * len(CRITERIA),
            "| one rater vs other two | " + " | ".join(f"{ceil[c]:+.2f}" for c in CRITERIA) + " |",
            "| max reachable vs 3-rater mean | " + " | ".join(f"{rel[c] ** 0.5:.2f}" for c in CRITERIA) + " |",
            "", "Story-level labels are noisy (crowd raters); system-level means are far more reliable.", ""]
    out += _table(ok, "All sampled stories")
    out += _table(human_rows, "Human-written stories only (variation is craft, not broken text)")
    # system level: mean per system
    by_sys = defaultdict(list)
    for r in ok:
        by_sys[r["system"]].append(r)
    sys_rows = []
    for system, rs in by_sys.items():
        agg = {"system": system, "human": {c: sum(r["human"][c] for r in rs) / len(rs) for c in CRITERIA}}
        for m in READER_METRICS:
            vals = [float(r[m]) for r in rs if r.get(m) is not None]
            agg[m] = sum(vals) / len(vals) if vals else None
        sys_rows.append(agg)
    out += _table(sys_rows, "System level (mean per system)")
    return "\n".join(out)
