"""Stage: transform. Build a run whose stories are rewrites of another run's stories.

transform "plain" (the style-swap test): one rewriter retells every story in flat, neutral,
workmanlike prose, keeping every event, reveal, the order, point of view and ending. If the
judges' preferences survive the rewrite, they are about ideas and structure, not style.

A checker from a different family than the rewriter compares each rewrite with its original
and rates how well the content was preserved; rewrites below the bar are reported.
"""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict

from storybench.config import Manifest, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, parse_json, read_jsonl, run_dir, write_jsonl

PLAIN_PROMPT = """Rewrite the story below in plain, neutral, workmanlike prose.

Keep EXACTLY the same content: every event, in the same order; every reveal and twist, at the
same point; the same characters and names; the same point of view and tense; the same ending.
Keep what each line of dialogue says, but you may word it more plainly. Do not add, cut,
explain, hint at or improve anything about the story's content.

Change only the style: short, simple declarative sentences; no figurative language, no
metaphors or similes, no lyrical rhythm, no clever word choices, no stylistic tics, no
unusual formatting. It should read like a competent but unremarkable summary-style retelling,
at roughly the same length (about {words} words).

Output only the rewritten story, with no title and no commentary.

=== STORY ===
{story}
=== END ==="""

CHECK_PROMPT = """Below are an ORIGINAL story and a REWRITE that was meant to change only the prose style
and keep all the content (events, order, reveals, point of view, ending).

=== ORIGINAL ===
{original}
=== REWRITE ===
{rewrite}
=== END ===

Answer as JSON:
{{"preserved": 1-5 (5 = every event, reveal and the ending kept, in the same order; 1 = major content changed),
  "changes": ["each content difference that matters, if any"],
  "plain": 1-5 (5 = the rewrite's prose is plain and unremarkable; 1 = still stylish)}}"""

PRESERVED_BAR = 4


async def run_transform(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    if manifest.transform != "plain" or not manifest.source_run or not manifest.rewriter:
        raise ValueError("transform needs transform: plain, source_run and rewriter")
    registry = load_registry()
    rewriter = registry[manifest.rewriter]
    checker = registry[manifest.checker] if manifest.checker else None
    source = [s for s in load_stories(manifest.source_run) if s["track"] != "long"]
    if manifest.writers:
        source = [s for s in source if s["writer"] in manifest.writers]
    progress(f"transform plain: {len(source)} stories from {manifest.source_run}, rewriter {rewriter.id}")
    out, checks, done = [], [], 0

    async def one(s: dict) -> None:
        nonlocal done
        req = build_request(rewriter, [{"role": "user", "content": PLAIN_PROMPT.format(
            words=s["words"], story=s["text"])}], max_tokens=8000, temperature=0, seed=0)
        try:
            text = (await client.complete(req)).text.strip()
        except Exception as e:
            checks.append({"story_id": s["story_id"], "error": f"{type(e).__name__}: {e}"})
            return
        rec = {**s, "title": "", "text": text, "words": len(text.split()), "status": "ok" if text else "empty",
               "source_story": s["story_id"], "transform": "plain", "rewriter": rewriter.id}
        out.append(rec)
        row = {"story_id": s["story_id"], "writer": s["writer"], "words_original": s["words"],
               "words_rewrite": rec["words"]}
        if checker is not None and text:
            creq = build_request(checker, [{"role": "user", "content": CHECK_PROMPT.format(
                original=s["text"], rewrite=text)}], max_tokens=600, temperature=0, seed=0, json_mode=True)
            try:
                v = parse_json((await client.complete(creq)).text) or {}
                row.update(preserved=_num(v.get("preserved")), plain=_num(v.get("plain")),
                           changes=v.get("changes") or [])
            except Exception as e:
                row["check_error"] = f"{type(e).__name__}: {e}"
        checks.append(row)
        done += 1
        if done % 10 == 0 or done == len(source):
            progress(f"  {done}/{len(source)}")

    await asyncio.gather(*(one(s) for s in source))
    out.sort(key=lambda r: r["story_id"])
    checks.sort(key=lambda r: r["story_id"])
    d = run_dir(manifest.run_id)
    write_jsonl(d / "stories.jsonl", out)
    write_jsonl(d / "rewrite_checks.jsonl", checks)
    (d / "transform.json").write_text(json.dumps(
        {"source_run": manifest.source_run, "transform": "plain", "rewriter": rewriter.id,
         "checker": checker.id if checker else None}, indent=2))
    return out


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _wins_by_story(judgments: list[dict], judges: set[str] | None = None) -> dict[tuple, str]:
    """(judge, frozenset of the two source stories, order) -> winning source story."""
    out = {}
    for j in judgments:
        if not j.get("verdict") or (judges and j["judge"] not in judges):
            continue
        a, b = j["story_a"], j["story_b"]
        out[(j["judge"], a, b)] = a if j["verdict"] == "A" else b
    return out


def compare_report(run_id: str) -> list[str]:
    """Style-swap section: do the same stories win after the rewrite?"""
    meta_path = run_dir(run_id) / "transform.json"
    if not meta_path.exists():
        return []
    meta = json.loads(meta_path.read_text())
    src = meta["source_run"]
    new_j = read_jsonl(run_dir(run_id) / "judgments.jsonl")
    old_j = read_jsonl(run_dir(src) / "judgments.jsonl")
    checks = read_jsonl(run_dir(run_id) / "rewrite_checks.jsonl")
    out = [f"## Style swap: plain rewrites vs originals ({src})", "",
           f"Rewriter: {meta['rewriter']}. Checker: {meta['checker']}.", ""]
    ok = [c for c in checks if c.get("preserved") is not None]
    if ok:
        bad = {c["story_id"] for c in ok if c["preserved"] < PRESERVED_BAR}
        out += [f"- Content preserved (checker, 1-5): mean {sum(c['preserved'] for c in ok) / len(ok):.2f}; "
                f"{len(bad)} of {len(ok)} below {PRESERVED_BAR}.",
                f"- Plainness of rewrites (1-5): mean {sum((c.get('plain') or 0) for c in ok) / len(ok):.2f}.",
                f"- Length ratio rewrite/original: "
                f"{sum(c['words_rewrite'] for c in ok) / max(1, sum(c['words_original'] for c in ok)):.2f}.", ""]
    else:
        bad = set()
    old, new = _wins_by_story(old_j), _wins_by_story(new_j)
    shared = [k for k in new if k in old]
    same = sum(1 for k in shared if old[k] == new[k])
    shared_ok = [k for k in shared if k[1] not in bad and k[2] not in bad]
    same_ok = sum(1 for k in shared_ok if old[k] == new[k])
    if shared:
        out += [f"- Same winner after rewrite (same judge, same ordered pair): **{same / len(shared):.2f}** "
                f"over {len(shared)} judgments; {same_ok / max(1, len(shared_ok)):.2f} over {len(shared_ok)} "
                "where both rewrites kept the content.", ""]
    # writer win rates before and after
    out += ["| Writer | win rate original | win rate plain | change |", "|---|---|---|---|"]
    def rates(js, keys):
        w, g = defaultdict(int), defaultdict(int)
        for k in keys:
            j = js[k]
            for s in (k[1], k[2]):
                g[s.split("__")[0]] += 1
            w[j.split("__")[0]] += 1
        return {x: w[x] / g[x] for x in g}
    r_old, r_new = rates(old, shared), rates(new, shared)
    for wtr in sorted(r_new, key=lambda x: -r_new[x]):
        out.append(f"| {wtr} | {r_old.get(wtr, 0):.2f} | {r_new[wtr]:.2f} | {r_new[wtr] - r_old.get(wtr, 0):+.2f} |")
    # family share on cross-family pairs, per judge
    out += ["", "Cross-family pairs, share won by openai writers:", ""]
    for judge in sorted({k[0] for k in shared}):
        ks = [k for k in shared if k[0] == judge and _fam(k[1]) != _fam(k[2])]
        if ks:
            o = sum(1 for k in ks if _fam(old[k]) == "openai") / len(ks)
            n = sum(1 for k in ks if _fam(new[k]) == "openai") / len(ks)
            out.append(f"- judge {judge}: original {o:.2f} → plain {n:.2f} (n={len(ks)})")
    return out + [""]


def _fam(story_id: str) -> str:
    return "openai" if story_id.startswith("gpt") else "anthropic" if story_id.startswith("claude") else "other"
