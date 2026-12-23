"""Validate the pairwise judge against LitBench human preferences (Fein et al., EACL 2026).

LitBench-Test-Release: 2,381 length-debiased pairs of human-written r/WritingPrompts
stories with the human-preferred story marked. Each sampled pair is judged in both orders.
Reference: best zero-shot judge in the paper 73%, trained judges 78%.
Internal validation only: the stories are not redistributed.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci
from storybench.runs import write_jsonl
from storybench.stages.judge import judge_request, parse_winner

LITBENCH = DATA / "external" / "litbench" / "test-release.parquet"


def load_pairs(n: int, seed: int = 0) -> list[dict]:
    """A random sample. Beware: a sample of 250 is not the start of a sample of 350, because Python picks differently for
    small and large samples, and the same story or prompt can be in many pairs. For new tests use fresh_pairs()."""
    import pyarrow.parquet as pq
    rows = pq.read_table(LITBENCH).to_pylist()
    return random.Random(seed).sample(rows, min(n, len(rows)))


def fresh_pairs() -> list[dict]:
    """One pair per prompt, in a fixed order, without any prompt that an earlier test touched."""
    everything = load_pairs(10**6)
    used = {p["prompt"] for n in (100, 150, 250, 252, 350) for p in load_pairs(n)}
    used |= {p["prompt"] for a, b in ((400, 550), (1000, 1100)) for p in everything[a:b]}
    out = []
    for p in everything:
        if p["prompt"] not in used:
            used.add(p["prompt"])
            out.append(p)
    return out


async def run(judge_id: str, client: LLMClient, *, n: int, out_dir: Path, start: int = 0,
              judge_prompt: str = "v1", progress=print) -> str:
    """Pairs start..start+n of the fixed sample (see README for which ranges are already used)."""
    judge = load_registry()[judge_id]
    pairs = load_pairs(start + n)[start:]
    progress(f"LitBench: {len(pairs)} pairs x 2 orders with {judge_id}, prompt {judge_prompt}")
    rows, done = [], 0

    async def one(i: int, p: dict, chosen_first: bool) -> None:
        nonlocal done
        a, b = (p["chosen_story"], p["rejected_story"]) if chosen_first else (p["rejected_story"], p["chosen_story"])
        prompt = p["prompt"].replace("[WP]", "").strip()
        req = judge_request(judge, judge_prompt, prompt, a, b)
        try:
            text = (await client.complete(req)).text
            verdict = parse_winner(text)
        except Exception as e:
            text, verdict = f"ERROR {type(e).__name__}: {e}", None
        correct = None if verdict is None else (verdict == ("A" if chosen_first else "B"))
        rows.append({"pair": i, "chosen_id": p["chosen_comment_id"], "chosen_first": chosen_first,
                     "verdict": verdict, "correct": correct,
                     "words_chosen": len(p["chosen_story"].split()),
                     "words_rejected": len(p["rejected_story"].split()), "rationale": text})
        done += 1
        if done % 20 == 0 or done == 2 * len(pairs):
            progress(f"  {done}/{2 * len(pairs)}")

    await asyncio.gather(*(one(i, p, cf) for i, p in enumerate(pairs, start=start) for cf in (True, False)))
    rows.sort(key=lambda r: (r["pair"], not r["chosen_first"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = judge_id + ("" if judge_prompt == "v1" else f"_{judge_prompt}") + (f"_{start}-{start + n}" if start else "")
    write_jsonl(out_dir / f"litbench_{tag}.jsonl", rows)
    report = build_report(rows, f"{judge_id}, prompt {judge_prompt}")
    (out_dir / f"litbench_report_{tag}.md").write_text(report)
    return report


def build_report(rows: list[dict], judge_id: str) -> str:
    valid = [r for r in rows if r["correct"] is not None]
    by_pair: dict[int, list[dict]] = {}
    for r in valid:
        by_pair.setdefault(r["pair"], []).append(r)
    both = [v for v in by_pair.values() if len(v) == 2]
    consistent = [v for v in both if v[0]["correct"] == v[1]["correct"]]
    # pair-level accuracy: count a pair only when both orders agree
    pair_correct = sum(1 for v in consistent if v[0]["correct"])
    a_rate = sum(1 for r in valid if r["verdict"] == "A") / len(valid) if valid else 0
    longer = [r for r in valid if r["words_chosen"] != r["words_rejected"]]
    picked_longer = sum(1 for r in longer
                        if (r["correct"] and r["words_chosen"] > r["words_rejected"])
                        or (not r["correct"] and r["words_rejected"] > r["words_chosen"]))
    acc, lo, hi = clustered_ci((r["pair"], r["correct"]) for r in valid)
    return "\n".join([
        f"# LitBench validation: judge {judge_id}", "",
        f"- Judgments: {len(rows)} ({len(rows) - len(valid)} unparseable or failed).",
        f"- **Accuracy (each order counted): {acc:.3f}** (90% CI {lo:.3f}–{hi:.3f}, resampling pairs); paper reference: 0.73 best zero-shot, 0.78 trained.",
        f"- Order consistency: {len(consistent) / len(both):.3f} of {len(both)} pairs.",
        f"- Accuracy on order-consistent pairs: {pair_correct / len(consistent):.3f} ({len(consistent)} pairs)." if consistent else "",
        f"- Position bias: picked A {a_rate:.3f} of the time.",
        f"- Picked the longer story: {picked_longer / len(longer):.3f}." if longer else "",
        "",
        "Note: our judge prompt asks for interest and originality; LitBench labels are Reddit upvotes",
        "(popularity), so some disagreement is expected by design.",
    ])
