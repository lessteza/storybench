"""Judge face-off on LitBench: our judge prompt vs a generic "which is better?" prompt vs a
per-story rubric, all with the same model on the same human-labelled pairs (both orders for
the pairwise methods). Accuracy = agreement with the human-preferred story.
"""

from __future__ import annotations

import asyncio
import itertools
from collections import defaultdict
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.runs import write_jsonl
from storybench.validate.baselines import pairwise_request, parse_winner, rubric_overall, rubric_request
from storybench.validate.litbench import _wilson, load_pairs

METHODS = ("ours", "v2", "v3", "generic", "rubric")


async def run(judge_id: str, client: LLMClient, *, n: int, out_dir: Path, start: int = 0,
              methods: tuple[str, ...] = ("ours", "generic", "rubric"), progress=print) -> str:
    """Pairs start..start+n of the fixed LitBench sample. 0-150 = test split
    (also used to diagnose v1), 150-250 = dev split (used to choose v2), 250+ = fresh."""
    judge = load_registry()[judge_id]
    pairs = load_pairs(start + n)[start:]
    rows: list[dict] = []
    scores: dict[tuple[int, str], float | None] = {}
    progress(f"face-off on LitBench: {len(pairs)} pairs, judge {judge_id}")
    pw = [m for m in methods if m != "rubric"]
    done, total = 0, len(pairs) * (2 * len(pw) + (2 if "rubric" in methods else 0))

    def tick():
        nonlocal done
        done += 1
        if done % 25 == 0 or done == total:
            progress(f"  {done}/{total}")

    async def pairwise(i, p, method, chosen_first):
        a, b = (p["chosen_story"], p["rejected_story"]) if chosen_first else (p["rejected_story"], p["chosen_story"])
        prompt = p["prompt"].replace("[WP]", "").strip()
        try:
            v = parse_winner((await client.complete(pairwise_request(judge, method, prompt, a, b))).text)
        except Exception as e:
            v = None
            progress(f"  error {type(e).__name__}: {str(e)[:100]}")
        rows.append({"pair": i, "method": method, "chosen_first": chosen_first, "verdict": v,
                     "correct": None if v is None else v == ("A" if chosen_first else "B")})
        tick()

    async def score(i, p, which):
        prompt = p["prompt"].replace("[WP]", "").strip()
        try:
            scores[(i, which)] = rubric_overall((await client.complete(
                rubric_request(judge, prompt, p[f"{which}_story"]))).text)
        except Exception as e:
            scores[(i, which)] = None
            progress(f"  error {type(e).__name__}: {str(e)[:100]}")
        tick()

    tasks = []
    for i, p in enumerate(pairs):
        for m in pw:
            tasks += [pairwise(i, p, m, True), pairwise(i, p, m, False)]
        if "rubric" in methods:
            tasks += [score(i, p, "chosen"), score(i, p, "rejected")]
    await asyncio.gather(*tasks)

    for i in range(len(pairs) if "rubric" in methods else 0):
        c, r = scores.get((i, "chosen")), scores.get((i, "rejected"))
        rows.append({"pair": i, "method": "rubric", "chosen_score": c, "rejected_score": r,
                     "correct": None if c is None or r is None else (1.0 if c > r else 0.5 if c == r else 0.0)})
    rows.sort(key=lambda r: (r["method"], r["pair"], not r.get("chosen_first", True)))
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{judge_id}" + (f"_{'dev' if start < 250 else 'fresh'}{start}-{start + n}" if start else "") + ("" if methods == ("ours", "generic", "rubric") else "_" + "-".join(methods))
    write_jsonl(out_dir / f"faceoff_{tag}.jsonl", rows)
    text = build_report(rows, judge_id, len(pairs))
    (out_dir / f"faceoff_report_{tag}.md").write_text(text)
    return text


def build_report(rows: list[dict], judge_id: str, n_pairs: int) -> str:
    out = [f"# Judge face-off on LitBench: {judge_id} ({n_pairs} pairs)", "",
           "| Method | accuracy | 90% CI | n | order consistency | ties |", "|---|---|---|---|---|---|"]
    for m in METHODS:
        rs = [r for r in rows if r["method"] == m and r["correct"] is not None]
        if not rs:
            continue
        k = sum(r["correct"] for r in rs)
        lo, hi = _wilson(round(k), len(rs))
        cons, ties = "–", "–"
        if m == "rubric":
            ties = f"{sum(1 for r in rs if r['correct'] == 0.5) / len(rs):.2f}"
        else:
            by = defaultdict(list)
            for r in rs:
                by[r["pair"]].append(r["correct"])
            both = [v for v in by.values() if len(v) == 2]
            cons = f"{sum(1 for v in both if v[0] == v[1]) / len(both):.2f}" if both else "–"
        out.append(f"| {m} | **{k / len(rs):.3f}** | {lo:.3f}–{hi:.3f} | {len(rs)} | {cons} | {ties} |")
    # paired comparison: every two methods on the same pair (pair-level mean accuracy)
    per = defaultdict(dict)
    for m in METHODS:
        acc = defaultdict(list)
        for r in rows:
            if r["method"] == m and r["correct"] is not None:
                acc[r["pair"]].append(float(r["correct"]))
        for p, v in acc.items():
            per[m][p] = sum(v) / len(v)
    out.append("")
    for m1, m2 in itertools.combinations([m for m in METHODS if m in per], 2):
        common = [p for p in per[m1] if p in per[m2]]
        if common:
            diffs = [per[m1][p] - per[m2][p] for p in common]
            mean = sum(diffs) / len(diffs)
            sd = (sum((d - mean) ** 2 for d in diffs) / max(1, len(diffs) - 1)) ** 0.5
            se = sd / len(diffs) ** 0.5
            out.append(f"- {m1} − {m2}: {mean:+.3f} (90% CI {mean - 1.645 * se:+.3f} to {mean + 1.645 * se:+.3f}, "
                       f"{len(common)} pairs)")
    out += ["", "LitBench labels are Reddit upvote preferences between human stories (length-debiased).",
            "Reference from the LitBench paper: best zero-shot judge 0.73, trained judges 0.78."]
    return "\n".join(out)
