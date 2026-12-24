"""The payoff question with every claimed pair of lines checked by another model. (plan: research/plan-2026-12-23e.md, E31)"""

from __future__ import annotations

import asyncio
import random
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.runs import parse_json, read_jsonl, write_jsonl
from storybench.validate import planted, sabotage
from storybench.validate.grid import PEOPLE_PAIRS, _answered, _ask, _f
from storybench.validate.litbench import fresh_pairs
from storybench.validate.reinterp_check import find_pos

CHECK = """Someone who read the story below claims that its LATER line gives its EARLY line a new meaning.

EARLY: "{early}"
LATER: "{later}"

=== STORY ===
{story}
=== END ===

Does the claim hold for someone who reads the story once, from top to bottom? All of this must be true:
- when the early line is read, it makes sense where it stands, and seems to mean something else or less than it turns out to mean;
- the later line changes or explains that meaning; it does not merely add information, repeat it, or supply a context that should have come first;
- the two belong to the same story, and what happens between them can be followed.
Answer as JSON: {{"reason": "one sentence", "holds": true or false}}"""


def halves(answer: str) -> dict:
    """The part of a payoff answer about each story."""
    first: dict = {}
    for m in re.finditer(r"^\W*story ([AB])\b", answer, re.I | re.M):
        first.setdefault(m.group(1).upper(), m.end())
    order = sorted((p, s) for s, p in first.items())
    end = answer.rfind("WINNER")
    return {s: answer[p:(order[i + 1][0] if i + 1 < len(order) else end)] for i, (p, s) in enumerate(order)}


def claimed(answer: str, side: str, text: str) -> tuple[str, str] | None:
    """The early and the later line claimed for one story, if both are in it and in that order."""
    part = halves(answer).get(side, "")
    if re.match(r"\W*NONE\b", part, re.I):
        return None
    found = [q for q in re.findall(r'["“]([^"”]{12,})["”]', part) if find_pos(q, text) != -1][:2]
    return tuple(found) if len(found) == 2 and find_pos(found[0], text) < find_pos(found[1], text) else None


def sides(answer: str, right: float) -> tuple[str, str] | None:
    """(winner, side of the expected story), from the stored answer; None for 'neither'."""
    if right == 0.5:
        return None
    w = re.findall(r"WINNER:\W*([AB])\b", answer, re.I)[-1].upper()
    return w, w if right == 1 else "AB".replace(w, "")


def settle(winner: str, good_side: str, holds: dict) -> float:
    """1 if the expected story wins; a story whose claim is void cannot win."""
    if holds["A"] and holds["B"]:
        return float(winner == good_side)
    return next((float(s == good_side) for s in "AB" if holds[s]), 0.5)


async def check(client: LLMClient, model, story: str, pair: tuple[str, str] | None) -> bool | None:
    if pair is None:
        return False
    try:
        got = parse_json((await client.complete(_ask(model, CHECK.format(early=pair[0], later=pair[1], story=story), 300, True))).text)
    except Exception:
        return None
    return got["holds"] if got and isinstance(got.get("holds"), bool) else None


def load(part: str, folder: Path, judge_id: str) -> list[dict]:
    """Finished payoff answers with the two stories: expected winner first."""
    if part == "people":
        texts = {i: (p["chosen_story"], p["rejected_story"]) for i, p in enumerate(fresh_pairs()) if 300 <= i < 300 + PEOPLE_PAIRS}
        rows = read_jsonl(folder / f"payoff_people300_{judge_id}.jsonl")
        return [{**r, "kind": "people", "stories": texts[r["group"]]} for r in rows]
    rng, picked = random.Random(0), sabotage.pick_stories(20)
    texts = {f"{kind}-{k}": ("\n\n".join(x["paras"]), "\n\n".join(sabotage.sabotage(x["paras"], picked[(k + 1) % 20]["paras"], kind, rng)))
             for kind in ("shuffle", "swap") for k, x in enumerate(picked)}
    out = [{**r, "stories": texts[r["group"]]} for r in read_jsonl(folder / f"payoff_broken_{judge_id}.jsonl")]
    items = {r["id"]: r for r in read_jsonl(folder / "payoff.jsonl")}
    make = lambda i, v: planted.assemble("payoff", i, items[i]["sentences"], items[i]["passages"], v)  # noqa: E731
    return out + [{**r, "kind": "planted", "stories": (make(r["high_id"], r["high"]), make(r["low_id"], r["low"]))}
                  for r in read_jsonl(folder / f"payoff_{judge_id}.jsonl")
                  if (r["q"], r["mode"], r["low"], r["high"]) == ("payoff", "same", "decoy", "both")]


async def run(part: str, client: LLMClient, *, out_dir: Path, judge_id: str, checker_id: str) -> str:
    folder, model = out_dir / "planted", load_registry()[checker_id]
    rows = [r for r in load(part, folder, judge_id) if r["right"] is not None]

    async def one(r: dict) -> dict:
        stories, right = r.pop("stories"), 0.5
        got = sides(r["text"], r["right"])
        if got:
            w, good_side = got
            mine = {s: stories[0] if s == good_side else stories[1] for s in "AB"}
            h = await asyncio.gather(*(check(client, model, mine[s], claimed(r["text"], s, mine[s])) for s in "AB"))
            r["holds_good"], r["holds_bad"] = (h if good_side == "A" else h[::-1])
            right = None if None in h else settle(w, good_side, dict(zip("AB", h)))
        return {**r, "before": r["right"], "right": right}
    done = await asyncio.gather(*(one(r) for r in rows))
    write_jsonl(folder / f"payoff_checked_{part}_{judge_id}.jsonl", done)
    ok, problem = _answered(done)
    if problem:
        return problem
    out = []
    for kind in dict.fromkeys(r["kind"] for r in ok):
        rs = [r for r in ok if r["kind"] == kind]
        said = [r for r in rs if r["right"] != 0.5]
        ci = lambda xs, k: _f(clustered_ci((r["group"], r[k]) for r in xs))  # noqa: E731
        out.append(f"{kind}: before {ci(rs, 'before')}; checked {ci(rs, 'right')}; answered {len(said) / len(rs):.2f}"
                   + (f", right among those {ci(said, 'right')}" if said else ""))
    if part == "people":
        ours, longer = (group_means((r["group"], r[k]) for r in ok) for k in ("right", "longer"))
        out.append("The longer story {}; difference {:+.2f} ({:+.2f} to {:+.2f}).".format(_f(mean_ci(list(longer.values()))), *paired_diff_ci(ours, longer)[:3]))
    return "\n".join([*out, f"Answered {len(ok)} of {len(done)}."])
