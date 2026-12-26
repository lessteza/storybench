"""The other two scores on many current models: holds together and originality (plan: research/plan-2026-12-24.md, E37).

Same public stories as validate/current.py. No story text is stored in the repository.
"""

from __future__ import annotations

import asyncio
import itertools
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable

import numpy as np

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci
from storybench.runs import parse_json, read_jsonl, write_jsonl
from storybench.stages.continuity import SERIOUS, check
from storybench.stages.judge import parse_winner
from storybench.validate import arena, closeness, current, meaning

BRIEFS, ORIGINAL_BRIEFS, TRIPLETS = 40, 24, 46
VERDICTS = ("real", "explained", "none")
VERIFY = """A checker claims that this story contradicts itself. Decide whether the claim is right.

=== STORY ===
{story}
=== END ===

First passage: "{first}"
Second passage: "{second}"
Claim: {why}

Choose one:
- "real": both passages cannot be true together, and the story does not explain it
- "explained": they seem to clash, but the story explains it or its world allows it
- "none": they do not clash

Answer as JSON: {{"reason": "one sentence", "verdict": "real" | "explained" | "none"}}"""


def maker(model: str) -> str:
    return "google" if model.startswith("gem") else model.split("-")[0].rstrip("0123456789.")


def pick_briefs(root: Path, models: list[str], n: int = BRIEFS, total: int = 400, start: int = 0) -> list[int]:
    order = random.Random(0).sample(range(total), total)
    return [k for k in order if all((root / "stories_wc" / m / f"story_wc_{k}.txt").exists() for m in models)][start:start + n]


def triplets(models: list[str], brief: int, n: int = TRIPLETS) -> list[tuple[str, str, str]]:
    """(reference, A, B): the reference comes from another maker than both candidates; candidates are used evenly."""
    rng, used, refs, seen, out = random.Random(f"t-{brief}"), Counter(), Counter(), set(), []
    pairs = list(itertools.combinations(sorted(models), 2))
    for _ in range(n):
        a, b = min((p for p in pairs if p not in seen), key=lambda p: (used[p[0]] + used[p[1]], rng.random()))
        seen.add((a, b))
        ref = min((m for m in models if maker(m) not in (maker(a), maker(b))), key=lambda m: (refs[m], rng.random()))
        used.update([a, b])
        refs[ref] += 1
        out.append((ref, a, b) if rng.random() < 0.5 else (ref, b, a))
    return out


async def run_continuity(client: LLMClient, *, root: Path, models: list[str], out_dir: Path, checker: str, verifier: str | None,
                         start: int = 0, name: str = "table_continuity") -> None:
    reg, rows = load_registry(), []

    async def one(m: str, k: int) -> None:
        text = current.story(root, m, k)
        row = {"model": m, "brief": k, "words": arena.words(text)}
        try:
            row |= await check(client, reg[checker], text)
        except Exception as e:
            row |= {"parsed": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
        if verifier and row.get("parsed") and row["severity"] >= SERIOUS:
            worst = max(row["errors"], key=lambda e: e["severity"])
            req = build_request(reg[verifier], [{"role": "user", "content": VERIFY.format(
                story=text, first=worst["first"], second=worst["second"], why=worst.get("why", ""))}], max_tokens=400, temperature=0, seed=0, json_mode=True)
            v = str((parse_json(await meaning._text(client, req)) or {}).get("verdict", "")).lower()
            row["verified"] = v if v in VERDICTS else None
        rows.append(row)
    await asyncio.gather(*(one(m, k) for k in pick_briefs(root, models, start=start) for m in models))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"{name}.jsonl", sorted(rows, key=lambda r: (r["brief"], r["model"])))


async def run_originality(client: LLMClient, *, root: Path, models: list[str], out_dir: Path, judge: str) -> None:
    model, rows = load_registry()[judge], []

    async def one(k: int, ref: str, a: str, b: str) -> None:
        texts = {n: current.story(root, m, k) for n, m in (("ref", ref), ("a", a), ("b", b))}
        t = await meaning._text(client, closeness.request(model, texts))
        near = {n: closeness.overlap(texts["ref"], texts[n]) for n in "ab"}
        rows.append({"brief": k, "ref": ref, "a": a, "b": b, "verdict": None if t.startswith("ERROR ") else parse_winner(t), "text": t,
                     "words_say": "A" if near["a"] > near["b"] else "B", "log_length": math.log(arena.words(texts["a"]) / arena.words(texts["b"]))})
    await asyncio.gather(*(one(k, *t) for k in pick_briefs(root, models)[:ORIGINAL_BRIEFS] for t in triplets(models, k)))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / "table_originality.jsonl", sorted(rows, key=lambda r: (r["brief"], r["ref"], r["a"], r["b"])))


def third(strength: dict[str, float]) -> tuple[set[str], set[str]]:
    order = sorted(strength, key=lambda m: (strength[m], m))
    n = len(order) // 3
    return set(order[-n:]), set(order[:n])


def own_strengths(out_dir: Path, judge_id: str) -> dict[str, float]:
    judged = [r for r in read_jsonl(out_dir / f"current_{judge_id}.jsonl") if r["right"] is not None]
    return arena.strengths([(r["a"], r["b"], r["log_length"], r["right"]) for r in judged])


async def run_placebo(client: LLMClient, *, root: Path, out_dir: Path, judge: str) -> None:
    """The same questions with the reference model's story for another brief: no plot is shared by design."""
    model, rows, w = load_registry()[judge], [], own_strengths(out_dir, judge)
    strong, weak = third(w)
    real = [r for r in read_jsonl(out_dir / "table_originality.jsonl") if r["ref"] in strong | weak]
    briefs = pick_briefs(root, sorted(w))[:ORIGINAL_BRIEFS]
    after = dict(zip(briefs, briefs[1:] + briefs[:1]))

    async def one(r: dict) -> None:
        texts = {"ref": current.story(root, r["ref"], after[r["brief"]]), **{s: current.story(root, r[s], r["brief"]) for s in "ab"}}
        t = await meaning._text(client, closeness.request(model, texts))
        rows.append({**{k: r[k] for k in ("brief", "ref", "a", "b")}, "ref_brief": after[r["brief"]], "real": r["verdict"],
                     "verdict": None if t.startswith("ERROR ") else parse_winner(t), "text": t})
    await asyncio.gather(*(one(r) for r in real))
    write_jsonl(out_dir / "table_placebo.jsonl", sorted(rows, key=lambda r: (r["brief"], r["ref"], r["a"], r["b"])))


def placebo_report(out_dir: Path, judge_id: str) -> str:
    rows = read_jsonl(out_dir / "table_placebo.jsonl")
    ok = [r for r in rows if r["verdict"] and r["real"]]
    if len(ok) < 0.95 * len(rows):
        return f"Placebo not scored: only {len(ok)} of {len(rows)} answered. Run it again."
    w = own_strengths(out_dir, judge_id)
    out = [f"Placebo: {len(ok)} of {len(rows)} answered. How often the stronger candidate is called closer:"]
    for label, group in zip(("strong references", "weak references"), third(w)):
        rs = [r for r in ok if r["ref"] in group]
        hit = lambda r, key: float((r[key] == "A") == (w[r["a"]] > w[r["b"]]))  # noqa: E731
        cells = [clustered_ci((r["brief"], f(r)) for r in rs) for f in (lambda r: hit(r, "real"), lambda r: hit(r, "verdict"), lambda r: hit(r, "real") - hit(r, "verdict"))]
        out.append(f"- {label} ({len(rs)}): " + ", ".join("{} {:.2f} ({:.2f} to {:.2f})".format(n, *v) for n, v in zip(("real", "placebo", "difference"), cells)))
    rates = [means([(r[s], r["brief"], float(r[key] == s.upper())) for r in ok for s in "ab"]) for key in ("real", "verdict")]
    ms = sorted(rates[0])
    out.append(f"- by model, r with strength: real {current.r_of([rates[0][m] for m in ms], [w[m] for m in ms]):.2f}, placebo {current.r_of([rates[1][m] for m in ms], [w[m] for m in ms]):.2f}")
    return "\n".join(out)


def fresh_report(out_dir: Path, judge_id: str) -> str:
    first, rows = read_jsonl(out_dir / "table_continuity.jsonl"), read_jsonl(out_dir / "table_continuity_fresh.jsonl")
    ok = [r for r in rows if r.get("parsed")]
    if len(ok) < 0.95 * len(rows):
        return f"Fresh stories not scored: only {len(ok)} of {len(rows)} answered. Run it again."
    w = own_strengths(out_dir, judge_id)
    names, out = sorted(w), [f"Fresh stories: {len(ok)} of {len(rows)} answered."]
    old = means([(r["model"], r["brief"], r["severity"]) for r in first if r.get("parsed")])
    for label, value in (("mean severity", lambda r: r["severity"]), ("(second) serious share", lambda r: float(r["severity"] >= SERIOUS))):
        items = [(r["model"], r["brief"], value(r)) for r in ok]
        s, rel = means(items), reliability(items)
        r = current.r_of([s[m] for m in names], [w[m] for m in names])
        out.append(f"- {label}: reliability {rel:.2f}, r with judge {r:+.2f}, corrected {r / math.sqrt(max(rel, 0.05)):+.2f}, "
                   f"r with mean severity of the first 40 briefs {current.r_of([s[m] for m in names], [old[m] for m in names]):.2f}")
    return "\n".join(out)


Items = list[tuple[str, int, float]]  # model, brief, value


def means(items: Items) -> dict[str, float]:
    by = defaultdict(list)
    for m, _, v in items:
        by[m].append(v)
    return {m: float(np.mean(v)) for m, v in by.items()}


def reliability(items: Items, score: Callable[[Items], dict[str, float]] = means, draws: int = 400) -> float:
    """Average correlation between two random halves of the briefs, stepped up to the full number (Spearman-Brown)."""
    rng, briefs, rs = random.Random(0), sorted({k for _, k, _ in items}), []
    for _ in range(draws):
        half = set(rng.sample(briefs, len(briefs) // 2))
        x, y = score([i for i in items if i[1] in half]), score([i for i in items if i[1] not in half])
        ms = sorted(set(x) & set(y))
        a, b = [x[m] for m in ms], [y[m] for m in ms]
        rs.append(current.r_of(a, b) if np.std(a) > 0 and np.std(b) > 0 else 0.0)
    r = float(np.mean(rs))
    return 2 * r / (1 + r) if r > -1 else -1.0


def partial(x: list[float], y: list[float], z: list[float]) -> float:
    """Correlation of x and y with z held equal."""
    xy, xz, yz = current.r_of(x, y), current.r_of(x, z), current.r_of(y, z)
    return (xy - xz * yz) / math.sqrt((1 - xz**2) * (1 - yz**2))


def report(root: Path, board_root: Path, out_dir: Path, judge_id: str) -> str:
    cont, orig = read_jsonl(out_dir / "table_continuity.jsonl"), read_jsonl(out_dir / "table_originality.jsonl")
    ok, done = [r for r in cont if r.get("parsed")], [r for r in orig if r["verdict"]]
    out = [f"Holds together: {len(ok)} of {len(cont)} answered. Originality: {len(done)} of {len(orig)} answered."]
    if len(ok) < 0.95 * len(cont) or len(done) < 0.95 * len(orig):
        return out[0] + " Not scored: run it again."
    judged = [r for r in read_jsonl(out_dir / f"current_{judge_id}.jsonl") if r["right"] is not None]
    strength = arena.strengths([(r["a"], r["b"], r["log_length"], r["right"]) for r in judged])
    board = arena.board(board_root, current.DATE)
    names = sorted(strength)
    people = {m: board[current.STORIES[m][1]] for m in names}
    words = means([(r["model"], r["brief"], r["words"]) for r in ok])
    flagged = {(r["model"], r["brief"]) for r in ok if r["severity"] >= SERIOUS}
    sides = [(r[s], r["brief"], float(r["verdict"] == s.upper())) for r in done for s in "ab"]
    sets: dict[str, Items] = {
        "serious contradiction": [(r["model"], r["brief"], float(r["severity"] >= SERIOUS)) for r in ok],
        "closer to others": sides,
        "(second) confirmed contradiction": [(r["model"], r["brief"], float(r.get("verified") == "real")) for r in ok],
        "(second) mean severity": [(r["model"], r["brief"], r["severity"]) for r in ok],
        "(second) closer, unflagged stories": [i for i in sides if i[:2] not in flagged],
    }
    vec = lambda d: [d[m] for m in names]  # noqa: E731
    out += ["", "| Score (lower is better) | reliability | r with judge | corrected | r with people | with judge held equal | r with length |", "|---|---|---|---|---|---|---|"]
    for label, items in sets.items():
        s, rel = means(items), reliability(items)
        r = current.r_of(vec(s), vec(strength))
        fixed = f"{r / math.sqrt(rel):+.2f}" if rel > 0.05 else "-"
        out.append(f"| {label} | {rel:.2f} | {r:+.2f} | {fixed} | {current.r_of(vec(s), vec(people)):+.2f} | {partial(vec(s), vec(people), vec(strength)):+.2f} | "
                   f"{current.r_of(vec(s), vec(words)):+.2f} |")
    even = arena.strengths([(r["a"], r["b"], r["log_length"], float(r["verdict"] == "A")) for r in done])
    out += ["", f"Closeness with length held equal against the plain score: r {current.r_of(vec(even), vec(means(sides))):.2f}. "
            f"Judge agrees with counting shared words {np.mean([r['verdict'] == r['words_say'] for r in done]):.2f}; picks A {np.mean([r['verdict'] == 'A' for r in done]):.2f}.",
            f"Second checker on {len(flagged)} serious flags: {dict(Counter(str(r.get('verified')) for r in ok if (r['model'], r['brief']) in flagged))}", "",
            "| Model | people | judge | serious contradiction | confirmed | closer to others | unflagged only | words |", "|---|---|---|---|---|---|---|---|"]
    rank = lambda v: {m: 1 + sum(v[n] > v[m] for n in names) for m in names}  # noqa: E731
    rp, rj = rank(people), rank(strength)
    conf, un = means(sets["(second) confirmed contradiction"]), means(sets["(second) closer, unflagged stories"])
    cell = lambda key, m: "{:.2f} ({:.2f}-{:.2f})".format(*clustered_ci((k, v) for n, k, v in sets[key] if n == m))  # noqa: E731
    for m in sorted(names, key=rj.get):
        out.append(f"| {current.STORIES[m][0]} | {rp[m]} | {rj[m]} | {cell('serious contradiction', m)} | {conf[m]:.2f} | {cell('closer to others', m)} | {un[m]:.2f} | {words[m]:.0f} |")
    return "\n".join(out)
