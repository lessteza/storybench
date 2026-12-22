"""Does the single-story continuity check score a flawed story worse than its intact twin? (plan E9)"""

from __future__ import annotations

import asyncio
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import mean_ci
from storybench.runs import write_jsonl
from storybench.stages.continuity import check
from storybench.validate.pairsets import load_plotholes


async def run(model_id: str, client: LLMClient, *, out_dir: Path, n: int | None = None, progress=print) -> str:
    model, pairs, rows = load_registry()[model_id], load_plotholes()[:n], []
    progress(f"continuity: {2 * len(pairs)} single stories with {model_id}")

    async def one(p: dict, side: str) -> None:
        try:
            row = await check(client, model, p[side])
        except Exception as e:
            row = {"error": f"{type(e).__name__}: {e}"}
        rows.append({"pair": p["group"], "flawed": side == "wrong", "planted": p["note"], **row})
        if len(rows) % 20 == 0:
            progress(f"  {len(rows)}/{2 * len(pairs)}")

    await asyncio.gather(*(one(p, side) for p in pairs for side in ("right", "wrong")))
    rows.sort(key=lambda r: (r["pair"], r["flawed"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"continuity_{model_id}.jsonl", rows)
    text = build_report(rows, model_id)
    (out_dir / f"continuity_report_{model_id}.md").write_text(text)
    return text


def build_report(rows: list[dict], model_id: str) -> str:
    good = [r for r in rows if "error" not in r and r["parsed"]]
    pairs: dict[int, dict[bool, float]] = {}
    for r in good:
        pairs.setdefault(r["pair"], {})[r["flawed"]] = r["severity"]
    both = [v for v in pairs.values() if len(v) == 2]
    wins = [(v[True] > v[False]) + 0.5 * (v[True] == v[False]) for v in both]
    out = [f"# Continuity check on single stories: {model_id}", "",
           f"{len(both)} pairs; {len(rows) - len(good)} of {len(rows)} answers failed.", "",
           "Flawed copy scored worse than its intact twin: {:.3f} ({:.3f}-{:.3f}), {:.0%} ties".format(
               *mean_ci(wins), sum(v[True] == v[False] for v in both) / max(1, len(both))), "",
           "| Stories | any contradiction | severity 3 or more | mean severity |", "|---|---|---|---|"]
    for name, flawed in (("flawed", True), ("intact", False)):
        g = [v[flawed] for v in both]
        out.append(f"| {name} | {mean_ci([float(x > 0) for x in g])[0]:.2f} | "
                   "{:.2f} ({:.2f}-{:.2f}) | ".format(*mean_ci([float(x >= 3) for x in g])) + f"{sum(g) / len(g):.2f} |")
    return "\n".join(out)
