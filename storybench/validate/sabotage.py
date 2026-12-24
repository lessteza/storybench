"""Sabotage test for the pairwise judge: does it notice when a story has been broken?

Human-written LitBench stories are broken without using any model, so the right answer is known:
  shuffle: paragraphs in random order
  swap:    last third replaced by the last third of a story written for another prompt
  cut:     last third removed
The judge compares each story with its own broken copy, in both orders. In shuffled and cut copies
every sentence is the author's own, so only structure can decide it. A judge that rates storytelling must pick the
intact story nearly every time.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci
from storybench.runs import paragraphs, write_jsonl
from storybench.validate.baselines import pairwise_request, parse_winner
from storybench.validate.litbench import load_pairs

KINDS = ("shuffle", "swap", "cut")
FIRST_PAIR = 400  # stories come from pairs no other experiment uses


def sabotage(paras: list[str], donor: list[str], kind: str, rng: random.Random) -> list[str]:
    cut = len(paras) * 2 // 3
    if kind == "shuffle":
        out = paras[:]
        if len(set(paras)) < 2:
            raise ValueError("nothing to shuffle: fewer than two different paragraphs")
        while out == paras:
            rng.shuffle(out)
        return out
    if kind == "swap":
        return paras[:cut] + donor[len(donor) * 2 // 3:]
    if kind == "cut":
        return paras[:cut]
    raise ValueError(kind)


def pick_stories(n: int) -> list[dict]:
    """Human-preferred LitBench stories of 300-1,200 words with at least 9 distinct paragraphs."""
    out, seen = [], set()
    for i, p in enumerate(load_pairs(10**6)[FIRST_PAIR:], start=FIRST_PAIR):
        text, paras = p["chosen_story"], paragraphs(p["chosen_story"])
        if 300 <= len(text.split()) <= 1200 and len(set(paras)) >= 9 and p["prompt"] not in seen:
            seen.add(p["prompt"])
            out.append({"pair": i, "prompt": p["prompt"].replace("[WP]", "").strip(), "paras": paras})
        if len(out) == n:
            break
    return out


async def run(judge_id: str, client: LLMClient, *, n: int, methods: tuple[str, ...], out_dir: Path,
              progress=print) -> str:
    judge = load_registry()[judge_id]
    stories = pick_stories(n)
    rows: list[dict] = []
    total = len(stories) * len(KINDS) * len(methods) * 2
    progress(f"sabotage: {len(stories)} stories x {len(KINDS)} kinds x {len(methods)} prompts x 2 orders with {judge_id}")

    async def one(s: dict, kind: str, broken: str, method: str, intact_first: bool) -> None:
        intact = "\n\n".join(s["paras"])
        a, b = (intact, broken) if intact_first else (broken, intact)
        try:
            text = (await client.complete(pairwise_request(judge, method, s["prompt"], a, b))).text
            v = parse_winner(text)
        except Exception as e:
            text, v = f"ERROR {type(e).__name__}: {e}", None
        rows.append({"story": s["pair"], "kind": kind, "method": method, "intact_first": intact_first, "verdict": v,
                     "intact_won": None if v is None else v == ("A" if intact_first else "B"), "rationale": text})
        if len(rows) % 20 == 0 or len(rows) == total:
            progress(f"  {len(rows)}/{total}")

    tasks = []
    for i, s in enumerate(stories):
        donor = stories[(i + 1) % len(stories)]["paras"]
        for kind in KINDS:
            broken = "\n\n".join(sabotage(s["paras"], donor, kind, random.Random(f"{s['pair']}-{kind}")))
            tasks += [one(s, kind, broken, m, first) for m in methods for first in (True, False)]
    await asyncio.gather(*tasks)
    rows.sort(key=lambda r: (r["method"], r["kind"], r["story"], not r["intact_first"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{judge_id}_{'-'.join(methods)}"
    write_jsonl(out_dir / f"sabotage_{tag}.jsonl", rows)
    text = build_report(rows, judge_id, methods)
    (out_dir / f"sabotage_report_{tag}.md").write_text(text)
    return text


def build_report(rows: list[dict], judge_id: str, methods: tuple[str, ...]) -> str:
    failed = sum(r["verdict"] is None for r in rows)
    out = [f"# Sabotage test: {judge_id}", "",
           "How often the intact story beats its own broken copy (1.00 = always; 0.50 = the judge cannot tell).", "",
           "| Prompt | " + " | ".join(KINDS) + " | all |", "|---|" + "---|" * (len(KINDS) + 1)]
    for m in methods:
        cells = []
        for kind in (*KINDS, None):
            items = [(r["story"], r["intact_won"]) for r in rows
                     if r["method"] == m and r["intact_won"] is not None and kind in (None, r["kind"])]
            if items:
                mean, lo, hi = clustered_ci(items)
                cells.append(f"{mean:.3f} ({lo:.2f}-{hi:.2f})")
            else:
                cells.append("–")
        out.append(f"| {'v1' if m == 'ours' else m} | " + " | ".join(cells) + " |")
    out += ["", f"{len({r['story'] for r in rows})} stories; 90% intervals resample stories. "
                f"{failed} of {len(rows)} judgments failed or had no verdict."]
    return "\n".join(out)
