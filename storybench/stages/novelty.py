"""Stage: novelty v0. Abstraction -> fidelity check -> idea clusters per prompt -> hit rate.

1. Each summarizer (one per family) turns every story into a fixed schema.
2. Fidelity: a model from the *other* family gets one abstract plus all stories for that
   prompt and must pick the source. Low fidelity means abstraction erased the differences.
3. Each summarizer's family clusters the central ideas for each prompt into groups that
   share essentially the same idea. Rarity = 1 - (others in my cluster) / (pool - 1).
4. Hit rate per writer: share of stories that are rare (alone in their cluster in both
   clusterings), not flagged as a retelling, and above a value bar (own win rate >= 0.5
   in the run's pairwise judgments).
"""

from __future__ import annotations

import asyncio
import itertools
import random
import string
from collections import defaultdict

from storybench.config import Manifest, load_prompts, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, parse_json, read_jsonl, run_dir, write_jsonl

ABSTRACT_PROMPT = """Summarize the story below into this JSON schema. Be SPECIFIC: name the concrete situation,
the particular twist or move, the actual ending. Never use generic labels like "a story about loss"
or "a meditation on memory" without saying what concretely happens.

{{"premise": "one sentence: the specific situation the story sets up",
  "central_idea": "one sentence: the story's core move or conceit, the thing that makes THIS story what it is",
  "form": "point of view, tense, structure and any unusual form (e.g. second person, letters, reverse order)",
  "character_dynamic": "who wants what from whom, in one sentence",
  "ending_type": "what concretely happens at the end and how it lands (e.g. reveal, reversal, quiet acceptance)",
  "known_source": "if the story closely retells a specific existing work (book, film, myth, famous story), name it; else empty string"}}

Writing prompt the story answered: {prompt}

=== STORY ===
{story}
=== END ==="""

FIDELITY_PROMPT = """Below are {n} stories written for the same prompt, labelled {labels}, followed by a summary of ONE of them.
Which story does the summary describe? Answer as JSON: {{"answer": "<label>"}}

{stories}

=== SUMMARY ===
Premise: {premise}
Central idea: {central_idea}
Ending: {ending_type}"""

CLUSTER_PROMPT = """Here are the central ideas of {n} stories written for the same prompt ("{prompt}").
Group them so that stories in the same group share ESSENTIALLY THE SAME core idea or move
(a reader would say "this is basically the same story idea"), not merely the same topic or mood.
A story with a genuinely different idea gets its own group. Use as many groups as needed.

{ideas}

Answer as JSON: {{"groups": [[ids...], [ids...], ...]}} using every id exactly once."""


def _label(i: int) -> str:
    return string.ascii_uppercase[i]


async def abstract(client, model, story, prompt_text) -> dict:
    req = build_request(model, [{"role": "user", "content": ABSTRACT_PROMPT.format(
        prompt=prompt_text, story=f"{story['title']}\n\n{story['text']}")}],
        max_tokens=600, temperature=0, seed=0, json_mode=True)
    return parse_json((await client.complete(req)).text) or {}


async def fidelity(client, model, target_idx: int, pool: list[dict], summary: dict) -> bool | None:
    order = list(range(len(pool)))
    random.Random(f"{pool[target_idx]['story_id']}-{model.id}").shuffle(order)  # fixed, per item
    labels = [_label(k) for k in range(len(pool))]
    blocks = "\n\n".join(f"=== STORY {labels[k]} ===\n{pool[j]['text']}" for k, j in enumerate(order))
    req = build_request(model, [{"role": "user", "content": FIDELITY_PROMPT.format(
        n=len(pool), labels=", ".join(labels), stories=blocks,
        premise=summary.get("premise", ""), central_idea=summary.get("central_idea", ""),
        ending_type=summary.get("ending_type", ""))}], max_tokens=100, temperature=0, seed=0, json_mode=True)
    ans = str((parse_json((await client.complete(req)).text) or {}).get("answer", "")).strip().upper()[:1]
    if ans not in labels:
        return None
    return order[labels.index(ans)] == target_idx


async def cluster(client, model, prompt_text: str, ids: list[str], ideas: list[str]) -> dict[str, int]:
    listing = "\n".join(f"{i}: {idea}" for i, idea in zip(ids, ideas))
    req = build_request(model, [{"role": "user", "content": CLUSTER_PROMPT.format(
        n=len(ids), prompt=prompt_text, ideas=listing)}], max_tokens=800, temperature=0, seed=0, json_mode=True)
    groups = (parse_json((await client.complete(req)).text) or {}).get("groups") or []
    assign: dict[str, int] = {}
    for g, members in enumerate(groups):
        for m in members:
            if str(m) in ids and str(m) not in assign:
                assign[str(m)] = g
    nxt = len(groups)
    for i in ids:  # anything left out is its own group
        if i not in assign:
            assign[i] = nxt
            nxt += 1
    return assign


def story_value(run_id: str) -> dict[str, float]:
    """Each story's own win rate in the run's pairwise judgments."""
    wins, games = defaultdict(int), defaultdict(int)
    for j in read_jsonl(run_dir(run_id) / "judgments.jsonl"):
        if not j.get("verdict"):
            continue
        win = j["story_a"] if j["verdict"] == "A" else j["story_b"]
        for s in (j["story_a"], j["story_b"]):
            games[s] += 1
        wins[win] += 1
    return {s: wins[s] / games[s] for s in games}


async def run_novelty(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    registry = load_registry()
    prompts = load_prompts(manifest.prompt_set)
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    summarizers = [registry[m] for m in manifest.summarizers]
    fams = {m.family for m in summarizers}
    if len(fams) < 2:
        raise ValueError("novelty needs summarizers from two different families")
    by_prompt = defaultdict(list)
    for s in sorted(stories, key=lambda s: s["story_id"]):
        by_prompt[s["prompt_id"]].append(s)

    # 1. abstracts
    progress(f"novelty: abstracting {len(stories)} stories x {len(summarizers)} summarizers")
    abstracts: dict[tuple[str, str], dict] = {}

    async def do_abs(m, s):
        try:
            abstracts[(m.id, s["story_id"])] = await abstract(client, m, s, prompts[s["prompt_id"]].text)
        except Exception as e:
            abstracts[(m.id, s["story_id"])] = {"error": f"{type(e).__name__}: {e}"}

    await asyncio.gather(*(do_abs(m, s) for m in summarizers for s in stories))

    # 2. fidelity (checked by the other family) and 3. clusters (by the summarizer's own model)
    progress("novelty: fidelity checks and clustering")
    fid: dict[tuple[str, str], bool | None] = {}
    clusters: dict[str, dict[str, int]] = {}

    async def do_fid(m, other, pool, idx):
        s = pool[idx]
        a = abstracts.get((m.id, s["story_id"]), {})
        try:
            fid[(m.id, s["story_id"])] = None if "error" in a else await fidelity(client, other, idx, pool, a)
        except Exception:
            fid[(m.id, s["story_id"])] = None

    async def do_cluster(m, pid, pool):
        ids = [s["story_id"] for s in pool]
        ideas = [abstracts.get((m.id, i), {}).get("central_idea", "") for i in ids]
        try:
            assign = await cluster(client, m, prompts[pid].text, ids, ideas)
        except Exception:
            assign = {i: k for k, i in enumerate(ids)}
        for i, g in assign.items():
            clusters.setdefault(m.id, {})[i] = g

    tasks = []
    for pid, pool in by_prompt.items():
        for m in summarizers:
            other = next(o for o in summarizers if o.family != m.family)
            tasks += [do_fid(m, other, pool, k) for k in range(len(pool))]
            tasks.append(do_cluster(m, pid, pool))
    await asyncio.gather(*tasks)

    # 4. per-story rows
    value = story_value(manifest.run_id)
    rows = []
    for pid, pool in by_prompt.items():
        n = len(pool)
        for s in pool:
            row = {"story_id": s["story_id"], "writer": s["writer"], "prompt_id": pid,
                   "value": value.get(s["story_id"]), "rarity": {}, "alone": {}, "fidelity": {},
                   "cluster": {}, "abstracts": {}}
            for m in summarizers:
                assign = clusters.get(m.id, {})
                mates = sum(1 for o in pool if o["story_id"] != s["story_id"]
                            and assign.get(o["story_id"]) == assign.get(s["story_id"]))
                row["cluster"][m.id] = assign.get(s["story_id"])
                row["rarity"][m.id] = 1 - mates / (n - 1) if n > 1 else 1.0
                row["alone"][m.id] = mates == 0
                row["fidelity"][m.id] = fid.get((m.id, s["story_id"]))
                row["abstracts"][m.id] = abstracts.get((m.id, s["story_id"]), {})
            row["borrowed"] = any((a.get("known_source") or "").strip() for a in row["abstracts"].values())
            row["mean_rarity"] = sum(row["rarity"].values()) / len(row["rarity"])
            row["rare"] = all(row["alone"].values())
            row["hit"] = bool(row["rare"] and not row["borrowed"] and (row["value"] or 0) >= 0.5)
            rows.append(row)
    write_jsonl(run_dir(manifest.run_id) / "novelty.jsonl", rows)
    return rows


def report(run_id: str) -> str:
    rows = read_jsonl(run_dir(run_id) / "novelty.jsonl")
    if not rows:
        return ""
    summ = sorted(rows[0]["rarity"].keys())
    out = ["## D. Idea clusters (v0)", ""]
    # fidelity
    out += ["Fidelity (abstract identifies its own story among all stories for that prompt; chance = 1/pool):", ""]
    for m in summ:
        f = [r["fidelity"][m] for r in rows if r["fidelity"].get(m) is not None]
        out.append(f"- {m}: {sum(f) / len(f):.2f} over {len(f)}" if f else f"- {m}: –")
    # clustering agreement (pairwise same/different agreement within prompt)
    agree, total = 0, 0
    by_prompt = defaultdict(list)
    for r in rows:
        by_prompt[r["prompt_id"]].append(r)
    if len(summ) == 2:
        a, b = summ
        for pool in by_prompt.values():
            for x, y in itertools.combinations(pool, 2):
                agree += _same(x, y, a) == _same(x, y, b)
                total += 1
        out.append(f"- Clustering agreement between the two families (same/different idea, all story pairs): {agree / total:.2f}")
    sizes = {m: _n_clusters(rows, m) for m in summ}
    out.append("- Distinct ideas per prompt (12 stories): " + ", ".join(f"{m} {v:.1f}" for m, v in sizes.items()))
    out += ["", "| Writer | mean rarity | alone in both clusterings | self-repeat (same idea in both samples) | borrowed | value>=0.5 | **hit rate** |",
            "|---|---|---|---|---|---|---|"]
    for w in sorted({r["writer"] for r in rows}):
        rs = [r for r in rows if r["writer"] == w]
        rep = []
        for pid in {r["prompt_id"] for r in rs}:
            pair = [r for r in rs if r["prompt_id"] == pid]
            if len(pair) == 2:
                rep.append(all(_same(pair[0], pair[1], m) for m in summ))
        out.append(f"| {w} | {sum(r['mean_rarity'] for r in rs) / len(rs):.2f} | "
                   f"{sum(r['rare'] for r in rs) / len(rs):.2f} | "
                   f"{(sum(rep) / len(rep)) if rep else 0:.2f} | {sum(r['borrowed'] for r in rs)} | "
                   f"{sum((r['value'] or 0) >= 0.5 for r in rs) / len(rs):.2f} | "
                   f"{sum(r['hit'] for r in rs) / len(rs):.2f} |")
    return "\n".join(out + [""])


def _same(x: dict, y: dict, m: str) -> bool:
    return x["prompt_id"] == y["prompt_id"] and x["cluster"].get(m) == y["cluster"].get(m)


def _n_clusters(rows: list[dict], m: str) -> float:
    by_prompt = defaultdict(set)
    for r in rows:
        by_prompt[r["prompt_id"]].add(r["cluster"].get(m))
    return sum(len(v) for v in by_prompt.values()) / len(by_prompt)
