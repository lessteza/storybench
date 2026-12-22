"""Do human stories really hold more earned surprise than AI ones, when each writer wrote the whole story?

On mystery endings the reader found about twice as many changed lines in human endings as in AI endings, but the human
author had also written the opening. Two follow-ups, with the plan in research/plan-2026-12-22c.md:

  own:     LitBench human stories against new AI stories for the same prompt and length. Each writer owns the opening.
  retold:  TwiceTold: people retold AI stories from an outline (CC BY-NC-SA). Both versions share the plot.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from storybench.config import DATA, WRITE_TEMPLATE, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import paired_diff_ci
from storybench.runs import write_jsonl
from storybench.stages.generate import split_title
from storybench.stages.read import read_story
from storybench.validate.litbench import load_pairs
from storybench.validate.reinterp_check import verify_many

FIRST_PAIR = 1000  # LitBench pairs no other test uses
TWICETOLD = DATA / "external" / "twicetold"
CALLS_PER_STORY = 4  # three reading steps and one check


def human_stories(n: int) -> list[dict]:
    out, seen = [], set()
    for i, p in enumerate(load_pairs(10**6)[FIRST_PAIR:], start=FIRST_PAIR):
        words = len(p["chosen_story"].split())
        if 500 <= words <= 1000 and p["prompt"] not in seen:
            seen.add(p["prompt"])
            out.append({"id": i, "prompt": p["prompt"].replace("[WP]", "").strip(), "text": p["chosen_story"],
                        "words": words})
        if len(out) == n:
            break
    return out


def write_request(writer, story: dict) -> dict:
    text = WRITE_TEMPLATE.format(words=f"{round(story['words'], -1):,}", prompt=story["prompt"])
    return build_request(writer, [{"role": "user", "content": text}], max_tokens=16000)


async def own_pairs(client: LLMClient, writer, n: int) -> list[tuple]:
    humans = human_stories(n)
    texts = await asyncio.gather(*(client.complete(write_request(writer, h)) for h in humans))
    return [(h["id"], h["text"], split_title(c.text)[1]) for h, c in zip(humans, texts)]


def retold_pairs(n: int, root: Path = TWICETOLD) -> list[tuple]:
    """The pairs closest in length first."""
    import pyarrow.parquet as pq
    human, ai = ({r["story"]: r["text"] for r in pq.read_table(root / f"{k}.parquet").to_pylist()}
                 for k in ("human_rewrite", "ai_original"))
    order = sorted(human, key=lambda k: abs(len(human[k].split()) - len(ai[k].split())))
    return [(k, human[k], ai[k]) for k in order[:n]]


async def run(arm: str, writer_id: str, reader_id: str, checker_id: str, client: LLMClient, *, n: int, out_dir: Path,
              progress=print) -> str:
    reg = load_registry()
    reader, checker = reg[reader_id], reg[checker_id]
    progress(f"{arm}: {n} pairs, up to {2 * n * CALLS_PER_STORY + (n if arm == 'own' else 0)} model calls")
    pairs = await own_pairs(client, reg[writer_id], n) if arm == "own" else retold_pairs(n)
    rows: list[dict] = []

    async def one(pair, who: str, text: str) -> None:
        row = {"pair": pair, "who": who, "words": len(text.split())}
        try:
            r = await read_story(client, reader, {"story_id": f"{pair}-{who}", "writer": who, "prompt_id": pair,
                                                  "text": text}, "v2")
            v = await verify_many(client, checker, text, r["changed_lines"])
            row |= {"accepted": float(v["accepted"]), "claimed": v["claimed"], "read": r, "check": v}
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"
        rows.append(row)
        if len(rows) % 10 == 0 or len(rows) == 2 * len(pairs):
            progress(f"  {len(rows)}/{2 * len(pairs)}")

    await asyncio.gather(*(one(k, who, t) for k, h, a in pairs for who, t in (("human", h), ("ai", a))))
    rows.sort(key=lambda r: (r["pair"], r["who"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"whole_{arm}_{writer_id}_{reader_id}.jsonl", rows)
    text = build_report(rows, arm)
    (out_dir / f"whole_report_{arm}_{writer_id}_{reader_id}.md").write_text(text)
    return text


def build_report(rows: list[dict], arm: str) -> str:
    ok = [r for r in rows if "error" not in r]
    if len(ok) < 0.95 * len(rows):
        errors = sorted({r["error"][:160] for r in rows if "error" in r})
        return f"# UNFINISHED: {len(ok)} of {len(rows)} stories done, no scores shown\n\n" + "\n".join(errors)
    by = {who: {r["pair"]: r for r in ok if r["who"] == who} for who in ("human", "ai")}
    both = sorted(set(by["human"]) & set(by["ai"]))

    def gap(key: str, sel: list) -> str:
        d, lo, hi, k = paired_diff_ci(*({p: by[w][p][key] for p in sel} for w in ("human", "ai")))
        return f"{d:+.2f} ({lo:+.2f} to {hi:+.2f}), {k} pairs"
    near = [p for p in both if max(by[w][p]["words"] for w in by) <= 1.25 * min(by[w][p]["words"] for w in by)]
    out = [f"# Earned surprise in whole stories: {arm}", "",
           "| Writer | Accepted lines | Claimed lines | Mean words |", "|---|---|---|---|"]
    for who in by:
        rs = [by[who][p] for p in both]
        out.append(f"| {who} | " + " | ".join(f"{sum(r[k] for r in rs) / len(rs):.2f}" for k in ("accepted", "claimed"))
                   + f" | {sum(r['words'] for r in rs) / len(rs):.0f} |")
    out += ["", f"- Human minus AI, accepted lines: **{gap('accepted', both)}**."]
    if near:
        out.append(f"- Same, only pairs within 25% in length: {gap('accepted', near)}.")
    return "\n".join(out + [f"- {len(rows) - len(ok)} of {len(rows)} stories failed."])
