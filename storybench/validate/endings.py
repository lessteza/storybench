"""Reader versions against people: do accepted "changed lines" track earned surprise in story endings?

Data: Bissell, Paulin and Piper, "A Theoretical Framework for Evaluating Narrative Surprise" (CC0, WNU 2025):
30 mystery openings, each with four endings rated by four people. The plan (research/plan-2026-12-22b.md, E8) fixes
the targets, the endings used and the adoption rule.
"""

from __future__ import annotations

import asyncio
import csv
import random
from collections import defaultdict
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient
from storybench.runs import paragraphs, write_jsonl
from storybench.stages.read import chunk, read_story
from storybench.validate.convergent import pick
from storybench.validate.hanna import spearman
from storybench.validate.reinterp_check import _verified, verify, verify_many

ROOT = DATA / "external" / "narrative-surprise"
MODELS = {"h": "human", "z": "gpt-4o zero-shot", "f": "gpt-4o few-shot"}  # Phi-3 is left out
SCORES = ("v1_verified", "v2_accepted", "v1_reinterpretation", "v2_reinterpretation", "v1_surprise")


def load_endings(root: Path = ROOT) -> list[dict]:
    ratings = defaultdict(list)
    with open(root / "ratings.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["Model"] in MODELS:
                ratings[int(r["Stem"]), r["Model"]].append(
                    {k: float(r[k]) for k in ("Predictable", "PostDictable", "PerformanceScore")})
    out = []
    for (stem, m), rs in sorted(ratings.items()):
        mean = {k: sum(r[k] for r in rs) / len(rs) for k in rs[0]}
        opening = (root / "Stems" / f"Stem_{stem}.txt").read_text(encoding="utf-8", errors="replace").strip()
        ending = (root / f"Endings_{m.upper()}" / f"Ending_{stem}_{m.upper()}.txt").read_text(
            encoding="utf-8", errors="replace").strip()
        out.append({"story_id": f"{stem}-{m}", "writer": MODELS[m], "prompt_id": stem, "title": None,
                    "text": opening + "\n\n" + ending, "parts": [*chunk(opening, 2), ending],
                    "earned": mean["PostDictable"] + 6 - mean["Predictable"],
                    "predictable": mean["Predictable"], "afterwards": mean["PostDictable"], "vote": mean["PerformanceScore"],
                    "raters": [r["PostDictable"] + 6 - r["Predictable"] for r in rs]})
    return out


def shuffled(n: int = 30, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for s in rng.sample([s for s in pick(20) if len(paragraphs(s["text"])) >= 9], n):
        paras = paragraphs(s["text"])
        rng.shuffle(paras)
        out.append({**s, "story_id": s["story_id"] + "__shuffle", "text": "\n\n".join(paras), "control": "shuffle"})
    return out


def centred(rows: list[dict], key: str) -> dict[str, float]:
    """Each value minus the mean of its opening, so only endings of the same opening are compared."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["prompt_id"]].append(r[key])
    return {r["story_id"]: r[key] - sum(groups[r["prompt_id"]]) / len(groups[r["prompt_id"]]) for r in rows}


def rho(rows: list[dict], a: str, b: str, n: int = 2000) -> tuple[float, float, float, list[float]]:
    x, y = centred(rows, a), centred(rows, b)
    groups = defaultdict(list)
    for r in rows:
        groups[r["prompt_id"]].append(r["story_id"])
    ids, rng = sorted(groups), random.Random(0)

    def f(sel) -> float:
        stories = [s for g in sel for s in groups[g]]
        return spearman([x[s] for s in stories], [y[s] for s in stories]) or 0.0
    boot = [f(rng.choices(ids, k=len(ids))) for _ in range(n)]
    order = sorted(boot)
    return f(ids), order[int(.05 * n)], order[int(.95 * n) - 1], boot


async def run(reader_id: str, verifier_id: str, client: LLMClient, *, out_dir: Path, n: int | None = None,
              progress=print) -> str:
    reg = load_registry()
    reader, checker = reg[reader_id], reg[verifier_id]
    items = load_endings()[:n] + shuffled()[:n]
    progress(f"endings: {len(items)} items, reader {reader_id} (v1 and v2), checker {verifier_id}")
    rows: list[dict] = []

    async def one(s: dict) -> None:
        row = {k: s.get(k) for k in ("story_id", "writer", "prompt_id", "earned", "vote", "raters", "control")}
        try:
            a, b = await read_story(client, reader, s, "v1"), await read_story(client, reader, s, "v2")
            va = await verify(client, checker, s["text"], str(a.get("evidence") or ""))
            vb = await verify_many(client, checker, s["text"], b["changed_lines"])
            row |= {"v1_verified": _verified(a, va), "v2_accepted": float(vb["accepted"]), "v2_claimed": vb["claimed"],
                    "v1_reinterpretation": a["reinterpretation"], "v2_reinterpretation": b["reinterpretation"],
                    "v1_surprise": a["surprise"], "v1": a, "v2": b, "v1_check": va, "v2_check": vb}
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"
        rows.append(row)
        if len(rows) % 20 == 0 or len(rows) == len(items):
            progress(f"  {len(rows)}/{len(items)}")

    await asyncio.gather(*(one(s) for s in items))
    rows.sort(key=lambda r: r["story_id"])
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"endings_{reader_id}_{verifier_id}.jsonl", rows)
    text = build_report(rows)
    (out_dir / f"endings_report_{reader_id}_{verifier_id}.md").write_text(text)
    return text


def build_report(rows: list[dict]) -> str:
    ok = [r for r in rows if "error" not in r and all(r[k] is not None for k in SCORES)]
    real, ctl = [r for r in ok if not r.get("control")], [r for r in ok if r.get("control")]
    if len(ok) < 0.95 * len(rows):
        errors = sorted({r["error"][:160] for r in rows if "error" in r})
        return (f"# UNFINISHED: {len(ok)} of {len(rows)} items done, no scores shown\n\n"
                "Run the same command again; finished calls are cached.\n\n" + "\n".join(f"- {e}" for e in errors))
    out = ["# Reader versions against human ratings of endings", "",
           f"{len(real)} endings of {len({r['prompt_id'] for r in real})} openings, {len(ctl)} shuffled stories, "
           f"{len(rows) - len(ok)} failed.", "",
           "| Score | with human earned surprise | with most/least surprising vote |", "|---|---|---|"]
    boots = {}
    for k in SCORES:
        cells = []
        for target in ("earned", "vote"):
            r, lo, hi, boots[k, target] = rho(real, k, target)
            cells.append(f"{r:+.2f} ({lo:+.2f} to {hi:+.2f})")
        out.append(f"| {k} | {cells[0]} | {cells[1]} |")
    diff = sorted(b - a for a, b in zip(boots["v1_verified", "earned"], boots["v2_accepted", "earned"]))
    out += ["", f"v2_accepted minus v1_verified (earned): 90% interval {diff[int(.05 * len(diff))]:+.2f} to "
                f"{diff[int(.95 * len(diff)) - 1]:+.2f}"]
    one_vs_rest = []
    for i in range(4):
        sub = [{**r, "one": r["raters"][i], "rest": sum(r["raters"][:i] + r["raters"][i + 1:]) / 3} for r in real]
        one_vs_rest.append(rho(sub, "one", "rest", n=20)[0])
    out.append(f"One human rater against the other three: {sum(one_vs_rest) / 4:+.2f} on average")
    out += ["", "| Stories | v1 quote accepted | v2 at least one accepted | v2 mean accepted | v2 mean claimed |",
            "|---|---|---|---|---|"]
    groups = [(w, [r for r in real if r["writer"] == w]) for w in MODELS.values()] + [("shuffled", ctl)]
    for name, g in groups:
        if g:
            out.append(f"| {name} | {sum(r['v1_verified'] > 0 for r in g) / len(g):.2f} | "
                       f"{sum(r['v2_accepted'] > 0 for r in g) / len(g):.2f} | "
                       f"{sum(r['v2_accepted'] for r in g) / len(g):.2f} | {sum(r['v2_claimed'] for r in g) / len(g):.2f} |")
    return "\n".join(out)
