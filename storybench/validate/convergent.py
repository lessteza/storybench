"""Does our reinterpretation score agree with StoryScope's independent label for the same story?

StoryScope (MIT) released model-written stories with 304 labelled features. One of them, "depth of
recontextualization after surprise" (1-5, labelled by Gemini 3 Flash), describes what our reader stage measures.
"""

from __future__ import annotations

import asyncio
import random
from collections import defaultdict
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient
from storybench.runs import write_jsonl
from storybench.stages.read import read_story
from storybench.validate.hanna import spearman
from storybench.validate.reinterp_check import _verified, verify

ROOT = DATA / "external" / "storyscope"
WRITERS = ("gpt", "deepseek", "kimi", "gemini", "claude")
STRATA = {"1-2": "12", "3": "3", "4-5": "45"}


def pick(per_stratum: int, seed: int = 0) -> list[dict]:
    import pyarrow.parquet as pq
    labels = {(int(r["prompt_id"]), r["source"]): r["REV_SUR_003"] for r in pq.read_table(
        ROOT / "features.parquet", columns=["prompt_id", "source", "REV_SUR_003"]).to_pylist()}
    pool: dict[str, list[dict]] = defaultdict(list)
    for r in pq.read_table(ROOT / "stories_dev.parquet").to_pylist():
        for w in WRITERS:
            text, label = r[f"story_{w}"] or "", labels.get((int(r["prompt_id"]), w))
            if label and 800 <= len(text.split()) <= 4000:
                name = next(k for k, v in STRATA.items() if label[0] in v)
                pool[name].append({"story_id": f"{r['prompt_id']}-{w}", "writer": w, "prompt_id": r["prompt_id"],
                                   "title": None, "text": text, "label": int(label[0])})
    rng = random.Random(seed)
    return [s for k in STRATA for s in rng.sample(pool[k], min(per_stratum, len(pool[k])))]


def rho_ci(rows: list[dict], key: str, n: int = 2000) -> tuple[float, float, float]:
    """Spearman with their label; 90% interval resamples prompts."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["prompt_id"]].append((r[key], r["label"]))
    ids, rng = list(groups), random.Random(0)

    def rho(sel) -> float | None:
        xy = [p for g in sel for p in groups[g]]
        return spearman([x for x, _ in xy], [y for _, y in xy])
    boot = sorted(b for b in (rho(rng.choices(ids, k=len(ids))) for _ in range(n)) if b is not None)
    if not boot:  # one side never varies
        return (float("nan"),) * 3
    return rho(ids), boot[int(.05 * len(boot))], boot[int(.95 * len(boot)) - 1]


async def run(reader_id: str, verifier_id: str, client: LLMClient, *, per_stratum: int, out_dir: Path,
              progress=print) -> str:
    reg, stories, rows = load_registry(), pick(per_stratum), []
    progress(f"convergent: {len(stories)} StoryScope stories, reader {reader_id}, verifier {verifier_id}")

    async def one(s: dict) -> None:
        try:
            read = await read_story(client, reg[reader_id], s)
            v = await verify(client, reg[verifier_id], s["text"], str(read.get("evidence") or ""))
            row = {**read, "verify": v, "verified": _verified(read, v)}
        except Exception as e:
            row = {"story_id": s["story_id"], "error": f"{type(e).__name__}: {e}"}
        rows.append({**row, "prompt_id": s["prompt_id"], "label": s["label"], "words": len(s["text"].split())})
        if len(rows) % 10 == 0 or len(rows) == len(stories):
            progress(f"  {len(rows)}/{len(stories)}")

    await asyncio.gather(*(one(s) for s in stories))
    rows.sort(key=lambda r: r["story_id"])
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"convergent_{reader_id}_{verifier_id}.jsonl", rows)
    text = build_report(rows)
    (out_dir / f"convergent_report_{reader_id}_{verifier_id}.md").write_text(text)
    return text


def build_report(rows: list[dict]) -> str:
    ok = [r for r in rows if r.get("reinterpretation") is not None]
    out = ["# Our reinterpretation score against StoryScope's label", "",
           f"{len(ok)} of {len(rows)} stories read.", "", "| Ours | Spearman (90% interval) |", "|---|---|"]
    for key in ("verified", "reinterpretation", "surprise", "engagement", "coherence", "words"):
        have = [r for r in ok if r.get(key) is not None]
        r, lo, hi = rho_ci(have, key)
        out.append(f"| {key} | {r:+.2f} ({lo:+.2f} to {hi:+.2f}) |")
    out += ["", "| Their label | stories | our raw | our verified | quote accepted |", "|---|---|---|---|---|"]
    for k, v in STRATA.items():
        g = [r for r in ok if str(r["label"]) in v]
        if g:
            out.append(f"| {k} | {len(g)} | {sum(r['reinterpretation'] for r in g) / len(g):.2f} | "
                       f"{sum(r['verified'] for r in g) / len(g):.2f} | {sum(r['verified'] > 0 for r in g) / len(g):.2f} |")
    return "\n".join(out)
