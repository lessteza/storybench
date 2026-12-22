"""The judge test: can a story judge be trusted? Run it on any judge, get a one-page card.

A judge is anything that is shown a prompt and two stories and names one. It is scored on pairs with a known answer:

  people_human     the story people preferred, both written by people (LitBench)
  people_model     the story people preferred, both written by models, similar length (WritingPreferenceBench)
  broken           a human story against its own shuffled, end-swapped or cut-off copy
  plotholes        two near-identical copies, one of which contradicts itself (FlawedFictions)
  plotholes_told   the same pairs, when the judge is told to look for the contradiction
  wording          plot-hole pairs cut off before the contradiction shows, so only wording is left (a control)

Each pair is asked in both orders. Two ways to use it:
  export -> answer the items with your own judge -> score       (any judge, any language)
  run --judge MODEL --method v2|generic|... or --template FILE  (a model from the registry)

Story texts come from public datasets and are never written into the repository; cards hold only totals.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
from pathlib import Path

from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.runs import read_jsonl
from storybench.validate.baselines import pairwise_request, parse_winner
from storybench.validate.litbench import load_pairs
from storybench.validate.pairsets import DIRECT_TEMPLATE, load_plothole_heads, load_plotholes, load_wpb
from storybench.validate.sabotage import KINDS, pick_stories, sabotage

VERSION = "1"
LITBENCH_RANGE = (250, 350)  # pairs that played no part in writing our own prompts
MIN_ANSWERED = 0.95
NAMES = {"people_human": "Agrees with people on human stories", "people_model": "Agrees with people on model stories",
         "broken": "Prefers intact to broken stories", "plotholes": "Prefers the copy without a plot hole",
         "plotholes_told": "Finds the plot hole when told to look", "wording": "Control: same pairs, hole not visible"}
SUITES = tuple(NAMES)
NO_PROMPT = "(none: judge the stories as they are)"


# --- the pairs ------------------------------------------------------------------------------

def _litbench() -> list[dict]:
    start, stop = LITBENCH_RANGE
    return [{"group": i, "prompt": p["prompt"].replace("[WP]", "").strip(), "right": p["chosen_story"],
             "wrong": p["rejected_story"]} for i, p in enumerate(load_pairs(stop)[start:], start=start)]


def _broken(n: int = 20) -> list[dict]:
    stories, out = pick_stories(n), []
    for i, s in enumerate(stories):
        donor = stories[(i + 1) % len(stories)]["paras"]
        for kind in KINDS:
            broken = sabotage(s["paras"], donor, kind, random.Random(f"{s['pair']}-{kind}"))
            out.append({"group": s["pair"], "prompt": s["prompt"], "right": "\n\n".join(s["paras"]),
                        "wrong": "\n\n".join(broken), "kind": kind})
    return out


LOADERS = {"people_human": _litbench, "people_model": load_wpb, "broken": _broken, "plotholes": load_plotholes,
           "plotholes_told": load_plotholes, "wording": load_plothole_heads}


def build_items(suites: tuple[str, ...] = SUITES) -> list[dict]:
    """Every question, with its answer. `id` says nothing about the answer or the suite."""
    items = []
    for suite in suites:
        for k, p in enumerate(LOADERS[suite]()):
            for right_first in (True, False):
                a, b = (p["right"], p["wrong"]) if right_first else (p["wrong"], p["right"])
                digest = hashlib.sha256("\x1f".join((VERSION, suite, p["prompt"], a, b)).encode()).hexdigest()
                items.append({"id": digest[:16], "suite": suite, "pair": k, "group": p["group"], "kind": p.get("kind"),
                              "right_first": right_first, "answer": "A" if right_first else "B",
                              "words_right": len(p["right"].split()), "words_wrong": len(p["wrong"].split()),
                              "task": "find_contradiction" if suite == "plotholes_told" else "better",
                              "prompt": p["prompt"], "a": a, "b": b})
    return items


def fingerprint(items: list[dict]) -> str:
    """Two cards are comparable only if this is the same."""
    return hashlib.sha256("".join(sorted(i["id"] for i in items)).encode()).hexdigest()[:12]


def export(path: Path, suites: tuple[str, ...] = SUITES) -> int:
    """Write the questions without answers, in random order, for a judge that runs elsewhere."""
    items = build_items(suites)
    random.Random(0).shuffle(items)
    with open(path, "w", encoding="utf-8") as f:
        for i in items:
            row = {k: i[k] for k in ("id", "task", "prompt", "a", "b")}
            if i["task"] == "find_contradiction":
                row["instruction"] = DIRECT_TEMPLATE.format(a=i["a"], b=i["b"])
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(items)


# --- running a judge from the registry -------------------------------------------------------

def fill(template: str, prompt: str, a: str, b: str) -> str:
    """Put the stories into a user's template in one pass, so braces in a story are left alone."""
    missing = [k for k in ("{a}", "{b}") if k not in template]
    if missing:
        raise ValueError(f"the template must contain {' and '.join(missing)}")
    values = {"{prompt}": prompt, "{a}": a, "{b}": b}
    return re.sub(r"\{(?:prompt|a|b)\}", lambda m: values[m[0]], template)


def item_request(judge, item: dict, method: str, template: str | None = None) -> dict:
    a, b = item["a"], item["b"]
    if item["task"] == "find_contradiction":
        text, limit = DIRECT_TEMPLATE.format(a=a, b=b), 700
    elif template is not None:
        text, limit = fill(template, item["prompt"], a, b), 600
    else:
        return pairwise_request(judge, method, item["prompt"], a, b)
    return build_request(judge, [{"role": "user", "content": text}], max_tokens=limit, temperature=0, seed=0)


async def ask(client: LLMClient, judge, items: list[dict], method: str, template: str | None = None,
              *, cached_only: bool = False, progress=print) -> tuple[dict[str, str], list[str]]:
    """Answers by item id, and the distinct errors. With cached_only, nothing is sent to any model."""
    answers: dict[str, str] = {}
    errors: set[str] = set()
    done = 0

    async def one(item: dict) -> None:
        nonlocal done
        req = item_request(judge, item, method, template)
        try:
            if not cached_only or client.is_cached(req):
                verdict = parse_winner((await client.complete(req)).text)
                if verdict:
                    answers[item["id"]] = verdict
                else:
                    errors.add('an answer did not end in "WINNER: A" or "WINNER: B"')
        except Exception as e:
            errors.add(f"{type(e).__name__}: {str(e)[:160]}")
        done += 1
        if done % 50 == 0 or done == len(items):
            progress(f"  {done}/{len(items)}")

    await asyncio.gather(*(one(i) for i in items))
    return answers, sorted(errors)


# --- scoring -----------------------------------------------------------------------------------

def read_answers(path: Path) -> dict[str, str]:
    """One JSON object per line: {"id": ..., "winner": "A" | "B" | "tie"}."""
    out: dict[str, str] = {}
    for n, r in enumerate(read_jsonl(Path(path)), start=1):
        w = str(r.get("winner", "")).strip()
        w = "tie" if w.lower() == "tie" else w.upper()
        if w not in ("A", "B", "tie"):
            continue  # counted as unanswered
        if r["id"] in out:
            raise ValueError(f"line {n}: item {r['id']} is answered twice")
        out[r["id"]] = w
    return out


def _by_pair(rows: list[tuple[dict, float]]) -> list[tuple]:
    """One value per pair (mean of its orders), labelled with the group it is resampled with."""
    group = {i["pair"]: i["group"] for i, _ in rows}
    return [(group[p], v) for p, v in group_means((i["pair"], v) for i, v in rows).items()]


def _longer(i: dict) -> float:
    return 0.5 if i["words_right"] == i["words_wrong"] else float(i["words_right"] > i["words_wrong"])


def _verdict(suite: str, score: tuple, lead: tuple) -> str:
    """Fixed bars. For people's choices the judge must beat both a coin and the rule 'pick the longer story'."""
    _, lo, hi = score
    if suite == "wording":
        return "control"
    if suite.startswith("people"):
        return "yes" if lo > 0.5 and lead[1] > 0 else "no" if hi <= 0.5 or lead[2] < 0 else "not shown"
    bar = 0.9 if suite == "broken" else 0.5
    return "yes" if lo > bar else "no" if hi < bar else "not shown"


def make_card(name: str, items: list[dict], answers: dict[str, str]) -> dict:
    unknown = set(answers) - {i["id"] for i in items}
    if unknown:
        raise ValueError(f"{len(unknown)} answers do not belong to this test (version {VERSION}); export it again")
    credit = {i["id"]: 0.5 if answers[i["id"]] == "tie" else float(answers[i["id"]] == i["answer"])
              for i in items if i["id"] in answers}
    card: dict = {"judge": name, "version": VERSION, "suites": {}}
    pair_means = {}
    for suite in SUITES:
        mine = [i for i in items if i["suite"] == suite]
        got = [(i, credit[i["id"]]) for i in mine if i["id"] in credit]
        if not got:
            continue
        s = {"pairs": len({i["pair"] for i in mine}), "asked": len(mine), "answered": len(got),
             "fingerprint": fingerprint(mine)}
        card["suites"][suite] = s
        if len(got) < MIN_ANSWERED * len(mine):
            s["verdict"] = "unfinished"
            continue
        score = clustered_ci(_by_pair(got))
        mine_by_group, longer_by_group = (group_means(_by_pair(x)) for x in (got, [(i, _longer(i)) for i, _ in got]))
        lead = paired_diff_ci(mine_by_group, longer_by_group)[:3]
        s |= {"score": _r(score), "longer_story_rule": round(clustered_ci(_by_pair([(i, _longer(i)) for i in mine]))[0], 3),
              "lead_over_longer": _r(lead), "verdict": _verdict(suite, score, lead)}
        if suite == "broken":
            s["kinds"] = {k: _r(clustered_ci(_by_pair([(i, v) for i, v in got if i["kind"] == k]))) for k in KINDS}
        pair_means[suite] = group_means((i["group"], v) for i, v in got)
    if "plotholes" in pair_means and "wording" in pair_means:
        d = paired_diff_ci(pair_means["plotholes"], pair_means["wording"])
        card["hole_effect"] = {"change": _r(d[:3]), "pairs": d[3]}
    if "plotholes" in pair_means and "plotholes_told" in pair_means:
        d = paired_diff_ci(pair_means["plotholes_told"], pair_means["plotholes"])
        card["sees_but_ignores"] = {"change": _r(d[:3]), "pairs": d[3]}
    card["habits"] = _habits([i for i in items if i["suite"] != "plotholes_told"], answers, credit)
    return card


def _r(v) -> list[float]:
    return [round(x, 3) for x in v]


def _habits(items: list[dict], answers: dict[str, str], credit: dict[str, float]) -> dict:
    """How it answers, whatever is right: same story in both orders, first story, longer story."""
    done = [i for i in items if i["id"] in answers and answers[i["id"]] != "tie"]
    orders: dict[tuple, list[float]] = {}
    for i in done:
        orders.setdefault((i["suite"], i["pair"]), []).append(credit[i["id"]])
    both = [v for v in orders.values() if len(v) == 2]
    uneven = [i for i in done if i["suite"].startswith("people") and i["words_right"] != i["words_wrong"]]
    picks_longer = [float((answers[i["id"]] == i["answer"]) == (i["words_right"] > i["words_wrong"])) for i in uneven]
    return {"same_answer_in_both_orders": _mean([float(v[0] == v[1]) for v in both]),
            "picks_story_a": _mean([float(answers[i["id"]] == "A") for i in done]),
            "picks_longer_on_people_pairs": _mean(picks_longer),
            "ties": _mean([float(answers[i["id"]] == "tie") for i in items if i["id"] in answers])}


def _mean(xs: list[float]) -> float | None:
    return round(mean_ci(xs, n=1)[0], 3) if xs else None


def _ci(v: list[float], sign: bool = False) -> str:
    f = "{:+.2f}" if sign else "{:.2f}"
    return f"{f.format(v[0])} ({f.format(v[1])} to {f.format(v[2])})"


def card_markdown(card: dict) -> str:
    out = [f"# Judge card: {card['judge']}", "", f"Judge test version {card['version']}. Scores are shares of answers "
           "that are right, with 90% intervals; 0.50 is guessing.", "",
           "| Test | Score | Passes | Always picking the longer story | Pairs |", "|---|---|---|---|---|"]
    for suite, name in NAMES.items():
        s = card["suites"].get(suite)
        if s is None:
            out.append(f"| {name} | not run | | | |")
        elif "score" not in s:
            out.append(f"| {name} | unfinished: {s['answered']} of {s['asked']} answered | | | {s['pairs']} |")
        else:
            out.append(f"| {name} | {_ci(s['score'])} | {s['verdict']} | {s['longer_story_rule']:.2f} | {s['pairs']} |")
    out.append("")
    if kinds := card["suites"].get("broken", {}).get("kinds"):
        out.append("- Broken stories by kind: " + ", ".join(
            f"{n} {_ci(kinds[k])}" for k, n in (("shuffle", "shuffled"), ("swap", "another story's ending"), ("cut", "no ending"))) + ".")
    if d := card.get("sees_but_ignores"):
        out.append(f"- Telling it to look for the plot hole changes its score by {_ci(d['change'], True)}.")
    if d := card.get("hole_effect"):
        out.append(f"- Letting it read on to the plot hole changes its choice by {_ci(d['change'], True)} toward the "
                   f"sound copy ({d['pairs']} pairs). The rest of its choice is about wording.")
    h = card["habits"]
    for key, text in (("same_answer_in_both_orders", "Picks the same story when the order is swapped"),
                      ("picks_story_a", "Picks the story shown first"),
                      ("picks_longer_on_people_pairs", "Picks the longer story where people's choice is known")):
        if h[key] is not None:
            out.append(f"- {text}: {h[key]:.2f}.")
    out += ["", "Passes means: beats both guessing and the longer-story rule (people's choices), above 0.90 (broken "
            "stories), or above 0.50 (plot holes), with the whole interval. Test sets: " +
            ", ".join(f"{k} {s['fingerprint']}" for k, s in card["suites"].items()) + "."]
    return "\n".join(out) + "\n"


def compare(cards: list[dict]) -> str:
    """One row per judge. Only cards made from identical test sets can be compared."""
    prints: dict[str, set[str]] = {}
    for c in cards:
        for k, s in c["suites"].items():
            prints.setdefault(k, set()).add(s["fingerprint"])
    mixed = [k for k, v in prints.items() if len(v) > 1]
    if mixed:
        raise ValueError(f"these cards were made from different test sets: {', '.join(mixed)}")
    shown = [s for s in SUITES if s != "wording"]
    out = ["| Judge | " + " | ".join(NAMES[s] for s in shown) + " |", "|---|" + "---|" * len(shown)]
    for c in cards:
        cells = []
        for k in shown:
            s = c["suites"].get(k)
            cells.append("not run" if s is None else "unfinished" if "score" not in s else _ci(s["score"]))
        out.append(f"| {c['judge']} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"
