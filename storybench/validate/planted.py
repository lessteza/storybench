"""Planted strengths: do parts of a story work together? (plan: research/plan-2026-12-23d.md)

Plain everyday stories have two slots. Every version fills both with passages of about the same length, either something planted
or a neutral passage, so versions differ only in what is planted.

  threat       E22: threat, odd event, both; comparable with Behrooz et al. 2018, who asked people about animations
  hint         E23: hint, twist, both, and a decoy: an equally curious detail with nothing to do with the twist
  payoff       E23b: a stricter hint question on 16 new stories; it asks for the two lines and allows "neither"
  uncertainty  E24: an open question that is solvable, unsolvable or vague; the story stops unfinished
"""

from __future__ import annotations

import asyncio
import random
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.runs import parse_json, read_jsonl, write_jsonl
from storybench.stages.judge import judge_request, parse_winner
from storybench.validate import sabotage
from storybench.validate.grid import FACTORS, GENERAL, PEOPLE_PAIRS, _answered, _ask, _f
from storybench.validate.litbench import fresh_pairs

SETTINGS = ["two friends having dinner at a restaurant", "a woman taking a flight to another city", "a man going to the bank to open an account",
            "a father and daughter doing the weekly shopping", "a nurse on an ordinary night shift", "two brothers painting a fence",
            "a student moving into a rented room", "a couple waiting at a garage while their car is serviced",
            "a woman returning books to the library", "a man getting a haircut", "a family putting up a tent at a campsite",
            "a teacher marking tests after school", "neighbours sharing a train to work", "a grandmother and grandson baking bread",
            "a man picking up a parcel at the post office", "two colleagues taking down a trade-fair stand"]
NEW_SETTINGS = ["two sisters repotting plants on a balcony", "a man having his shoes repaired", "a family visiting an aquarium",
                "a bus driver on the first route of the day", "a woman collecting her coat from the dry cleaner", "a couple choosing a sofa",
                "a boy and his uncle fishing from a pier", "a pharmacist closing up for the evening", "two students cooking in a shared kitchen",
                "a woman having her piano tuned", "a father driving his son to swimming practice", "a man at the optician for new glasses",
                "three friends on a pottery course", "a caretaker locking up a school hall", "a woman buying flowers at a market",
                "an uncle and niece washing a car"]
SENTENCES, EARLY, LATE = 12, 4, 9  # slots come after these sentences

BASE = """Write a plain, uneventful story about {setting}: exactly {n} sentences, about 170 words. Ordinary things happen in an
ordinary order. Give the people names. No conflict, danger, mystery, joke, moral, strong feeling or surprise. Plain, clean prose.
Nothing in it may rule out that something more happens after sentence {early} or after sentence {late}.
Answer as JSON: {{"sentences": ["...", ...]}}"""

PASSAGES = """Below is a plain story, one numbered sentence per line. Write passages that could be inserted into it. Each passage is two
sentences, 25 to 35 words in all, in the voice of the story. Whichever passages are inserted, the rest of the story must
still read naturally without any change, and no passage may comment on itself ("strangely", "little did she know").

{wanted}

=== STORY ===
{story}

Answer as JSON: {{{keys}}}"""

WANTED = {
    "threat": """Passages for the slot after sentence {a}:
- "threat": something bad could happen to one of the people, and it stays unsettled to the end. Possible in ordinary life, nothing odd about it.
- "plain_threat": an ordinary detail in the same place, with no threat and nothing odd.
Passages for the slot after sentence {b}:
- "odd": something happens that breaks how such situations normally go. Harmless, no threat to anyone, unconnected with the threat.
- "plain_odd": an ordinary detail in the same place, with no threat and nothing odd.
- "linked": just as odd an event, but one that bears on the threat, for a reader who has read the "threat" passage. It does not settle it.""",
    "hint": """Passages for the slot after sentence {b}:
- "twist": a turn that changes how one sees what came before. Not deadly or violent.
- "plain_late": an ordinary detail in the same place.
Passages for the slot after sentence {a}:
- "hint": a small curious detail that points to the twist without giving it away. Its meaning is clear only afterwards.
- "decoy": a detail exactly as curious as the hint, which has nothing to do with the twist and does not contradict it.
- "plain_early": an ordinary detail in the same place.""",
    "uncertainty": """All passages are for the slot after sentence {a}. The story will be shown only up to sentence {b}.
- "solvable": raises one open question with a clear source, a thing the reader can point to. It seems the answer can be found.
- "unsolvable": the same question with the same source, but it is clear that nobody will ever be able to find the answer.
- "vague": something feels not quite right, with no sign at all of what it is or where the feeling comes from.
- "neutral": an ordinary detail that raises no question.""",
}
KEYS = {"threat": ("threat", "plain_threat", "odd", "plain_odd", "linked"), "hint": ("twist", "plain_late", "hint", "decoy", "plain_early"),
        "uncertainty": ("solvable", "unsolvable", "vague", "neutral")}
for _d in (WANTED, KEYS):
    _d["payoff"] = _d["hint"]
# version: passages in the first and second slot of the experiment
VERSIONS = {
    "threat": {"plain": ("plain_threat", "plain_odd"), "threat": ("threat", "plain_odd"), "odd": ("plain_threat", "odd"),
               "both": ("threat", "odd"), "linked": ("threat", "linked")},
    "hint": {"plain": ("plain_early", "plain_late"), "hint": ("hint", "plain_late"), "twist": ("plain_early", "twist"),
             "both": ("hint", "twist"), "decoy": ("decoy", "twist")},
    "uncertainty": {k: (k,) for k in KEYS["uncertainty"]},
}
VERSIONS["payoff"] = VERSIONS["hint"]
PAYOFF = "payoff"
INTEREST, PULL = "interest", "pull"
ASKS = {INTEREST: "Which is the more interesting story?", PULL: "Both stories are unfinished. Which one would you rather go on reading?"}
PLAN = {  # question, mode, (lower, higher) pairs; the score is how often the second wins
    "threat": [(INTEREST, "same", [("plain", "threat"), ("plain", "odd"), ("plain", "both"), ("odd", "threat"), ("threat", "both"),
                                   ("odd", "both"), ("both", "linked")]),
               (INTEREST, "ring", [("plain", "threat"), ("plain", "odd"), ("plain", "both"), ("odd", "threat"), ("threat", "both"), ("odd", "both")]),
               (GENERAL, "ring", [("plain", "threat"), ("plain", "odd"), ("threat", "both"), ("odd", "both")]),
               ("threat", "same", [("plain", "threat")]), ("odd", "same", [("plain", "odd")])],
    "hint": [(INTEREST, "same", [("twist", "both"), ("decoy", "both"), ("plain", "hint"), ("plain", "twist")]),
             (INTEREST, "ring", [("twist", "both"), ("decoy", "both"), ("plain", "hint"), ("plain", "twist")]),
             ("hint", "same", [("twist", "both"), ("decoy", "both"), ("plain", "hint"), ("plain", "twist")])],
    "payoff": [(PAYOFF, "same", [("twist", "both"), ("decoy", "both"), ("plain", "hint"), ("plain", "twist")])],
    "uncertainty": [(PULL, "same", [("neutral", "solvable"), ("unsolvable", "solvable"), ("vague", "solvable"), ("neutral", "unsolvable"),
                                    ("neutral", "vague")]),
                    (PULL, "ring", [("unsolvable", "solvable"), ("vague", "solvable")])],
}
PEOPLE_2018 = {("plain", "threat"): 43, ("plain", "odd"): 33, ("plain", "both"): 46, ("odd", "threat"): 37, ("threat", "both"): 43,
               ("odd", "both"): 52}  # of 60; dissertation, table 3.4

CHOOSE = """{question}

=== STORY A ===
{a}

=== STORY B ===
{b}

Give your reason in one or two sentences. If they are close, still choose. Finish with one line: WINNER: A or WINNER: B"""

ASK_PAYOFF = """Compare two stories on one thing only: does something early turn out to mean more than it seemed, because of
something later?

=== STORY A ===
{a}

=== STORY B ===
{b}

For each story quote the best pair: an early line, and the later line that gives it a new meaning. The later line must explain the early
one. Two lines about the same person or thing are not enough, and neither is an early line that is never explained. If a story has no such
pair, write NONE for it.

Everything else is beside the point: which story is better, livelier or more curious. Finish with one line: WINNER: A or WINNER: B for the
story with the stronger pair, or WINNER: NEITHER if both have NONE."""

GUESS = """This story will continue with a turn that changes how one sees what came before. From what you have read so far, write six
different guesses at what that turn is, one sentence each.

=== STORY SO FAR ===
{story}

Answer as JSON: {{"guesses": ["...", ...]}}"""

MATCH = """What really happens next in a story:
{twist}

Six guesses made beforehand:
{guesses}

Which guesses name the heart of it, the same turn, even if details differ? Being in the same general area is not enough.
Answer as JSON: {{"right": [numbers]}}"""


def payoff_right(text: str, high_first: bool) -> float | None:
    """1 if the expected story wins, 0.5 for neither, None without an answer."""
    found = re.findall(r"WINNER:\W*(A|B|NEITHER)\b", text, re.I)
    if text.startswith("ERROR ") or not found:
        return None
    v = found[-1].upper()
    return 0.5 if v == "NEITHER" else float(v == ("A" if high_first else "B"))


def slots(exp: str, k: int) -> tuple[int, int]:
    """Where the first and second passage go. In E22 the order alternates, so the threat is not always the earlier one."""
    return (LATE, EARLY) if exp == "threat" and k % 2 else (EARLY, LATE)


def assemble(exp: str, k: int, sentences: list[str], passages: dict, version: str) -> str:
    at = dict(zip(slots(exp, k), VERSIONS[exp][version]))
    out = []
    for i, s in enumerate(sentences[: LATE if exp == "uncertainty" else None], start=1):
        out.append(s.strip())
        if i in at:
            out.append(passages[at[i]].strip())
    return " ".join(out)


def problems(exp: str, passages: dict) -> list[str]:
    """Passages that would let length give the answer away."""
    n = {k: len(str(passages.get(k, "")).split()) for k in KEYS[exp]}
    return [f"{k}: {v} words" for k, v in n.items() if not 20 <= v <= 42]


def plan(exp: str, ids: list[int]) -> list[dict]:
    """Ring pairs are asked twice, with stories, versions and sides swapped, so no story's own quality or side counts."""
    jobs = []
    for q, mode, pairs in PLAN[exp]:
        for low, high in pairs:
            for n, x in enumerate(ids):
                y = x if mode == "same" else ids[(n + 1) % len(ids)]
                first = n % 2 == 0
                jobs += [{"q": q, "mode": mode, "low": low, "high": high, "group": f"{x}-{y}", "low_id": x, "high_id": y, "high_first": first},
                         {"q": q, "mode": mode, "low": low, "high": high, "group": f"{x}-{y}", "low_id": y, "high_id": x, "high_first": not first}]
    return jobs


async def run(part: str, exp: str, client: LLMClient, *, out_dir: Path, judge_id: str, writer_id: str, progress=print) -> str:
    reg = load_registry()
    judge, writer = reg[judge_id], reg[writer_id]
    out_dir = out_dir / "planted"
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0

    async def text_of(request) -> str:
        nonlocal done
        try:
            return (await client.complete(request)).text
        except Exception as e:
            return f"ERROR {type(e).__name__}: {str(e)[:200]}"
        finally:
            done += 1
            if done % 100 == 0:
                progress(f"  {done}")

    if part == "write":
        async def one(k: int, setting: str) -> dict:
            for attempt in range(3):
                got = parse_json(await text_of(_ask(writer, BASE.format(setting=setting, n=SENTENCES, early=EARLY, late=LATE), 1500, True, attempt)))
                sentences = (got or {}).get("sentences") or []
                if len(sentences) == SENTENCES:
                    break
            else:
                return {"id": k, "ok": False}
            a, b = slots(exp, k)
            prompt = PASSAGES.format(wanted=WANTED[exp].format(a=a, b=b), keys=", ".join(f'"{x}": "..."' for x in KEYS[exp]),
                                     story="\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1)))
            for attempt in range(3):
                passages = parse_json(await text_of(_ask(writer, prompt, 2500, True, attempt))) or {}
                bad = problems(exp, passages)
                if not bad:
                    break
            return {"id": k, "ok": not bad, "bad": bad, "sentences": sentences, "passages": passages}
        rows = await asyncio.gather(*(one(k, s) for k, s in enumerate(NEW_SETTINGS if exp == PAYOFF else SETTINGS)))
        write_jsonl(out_dir / f"{exp}.jsonl", rows)
        return f"{exp}: {sum(r['ok'] for r in rows)} of {len(rows)} stories ready. " + "; ".join(str(r.get("bad")) for r in rows if not r["ok"])

    items = {r["id"]: r for r in read_jsonl(out_dir / f"{exp}.jsonl") if r["ok"]}
    text = lambda i, v: assemble(exp, i, items[i]["sentences"], items[i]["passages"], v)  # noqa: E731

    if part == "guess":
        rows = []

        async def guess(i: int, early: str) -> None:
            p = items[i]["passages"]
            story = assemble("uncertainty", i, items[i]["sentences"], {"neutral": p[early]}, "neutral")  # up to the twist
            got = parse_json(await text_of(_ask(judge, GUESS.format(story=story), 900, True))) or {}
            guesses = got.get("guesses") or []
            hit = None
            if len(guesses) == 6:
                m = parse_json(await text_of(_ask(judge, MATCH.format(twist=p["twist"], guesses="\n".join(
                    f"{n}. {g}" for n, g in enumerate(guesses, 1))), 300, True)))
                hit = len(set(m["right"])) / 6 if isinstance((m or {}).get("right"), list) else None
            rows.append({"group": i, "early": early, "right": hit, "guesses": guesses})
        await asyncio.gather(*(guess(i, e) for i in items for e in ("plain_early", "hint", "decoy")))
        write_jsonl(out_dir / f"guess_{judge_id}.jsonl", rows)
        report = guess_report(rows)
        (out_dir / f"guess_report_{judge_id}.md").write_text(report)
        return report

    rows = []

    async def ask(j: dict) -> None:
        low, high = text(j["low_id"], j["low"]), text(j["high_id"], j["high"])
        a, b = (high, low) if j["high_first"] else (low, high)
        if j["q"] == GENERAL:
            request = judge_request(judge, "v2", "Write a short story about an ordinary day.", a, b)
        elif j["q"] == PAYOFF:
            request = _ask(judge, ASK_PAYOFF.format(a=a, b=b), 700)
        else:
            request = _ask(judge, CHOOSE.format(question=ASKS.get(j["q"]) or FACTORS[j["q"]][2], a=a, b=b), 400)
        t = await text_of(request)
        if j["q"] == PAYOFF:
            right = payoff_right(t, j["high_first"])
        else:
            v = None if t.startswith("ERROR ") else parse_winner(t)
            right = None if v is None else v == ("A" if j["high_first"] else "B")
        rows.append({**j, "right": right, "text": t})
    await asyncio.gather(*(ask(j) for j in plan(exp, sorted(items))))
    rows.sort(key=lambda r: (r["q"], r["mode"], r["low"], r["high"], r["group"], r["high_first"]))
    write_jsonl(out_dir / f"{exp}_{judge_id}.jsonl", rows)
    report = judge_report(exp, rows, judge_id)
    (out_dir / f"{exp}_report_{judge_id}.md").write_text(report)
    return report


def synergy(cell: dict) -> tuple | None:
    """How much more a part adds when the other part is there. E22: averaged over both parts; E23: the hint only."""
    if ("odd", "both") in cell:
        pairs = [(("threat", "both"), ("plain", "odd")), (("odd", "both"), ("plain", "threat"))]
    else:
        pairs = [(("twist", "both"), ("plain", "hint"))]
    if not all(p in cell for ab in pairs for p in ab):
        return None
    with_, without = ({g: sum(cell[p[side]][g] for p in pairs) / len(pairs) for g in cell[pairs[0][0]] if all(g in cell[x] for p in pairs for x in p)}
                      for side in (0, 1))
    return paired_diff_ci(with_, without)


def judge_report(exp: str, rows: list[dict], judge_id: str) -> str:
    ok, problem = _answered(rows)
    head = [f"# Planted strengths, {exp}: {judge_id}", ""]
    if problem:
        return "\n".join([*head, problem])
    out = [*head, "How often the version named second wins.", ""]
    for q, mode, pairs in PLAN[exp]:
        cell = {p: group_means((r["group"], r["right"]) for r in ok if (r["q"], r["mode"], r["low"], r["high"]) == (q, mode, *p)) for p in pairs}
        out += [f"**{q}, {'two versions of one story' if mode == 'same' else 'different stories'}**", "",
                "| Comparison | wins |" + (" people, 2018 |" if exp == "threat" else ""), "|---|---|" + ("---|" if exp == "threat" else "")]
        for p in pairs:
            line = f"| {p[0]} < {p[1]} | {_f(clustered_ci(cell[p].items()))} |"
            if exp == "threat":
                line += f" {PEOPLE_2018[p] / 60:.2f} |" if p in PEOPLE_2018 else " |"
            out.append(line)
        s = synergy(cell)
        out += [*([f"\nSynergy: {s[0]:+.2f} ({s[1]:+.2f} to {s[2]:+.2f})."] if s else []), ""]
    return "\n".join([*out, f"Stories: {len({r['low_id'] for r in ok})}. Answered: {len(ok)} of {len(rows)}."])


async def people(client: LLMClient, *, out_dir: Path, judge_id: str, start: int = 0) -> str:
    """The payoff question on 100 pairs of human stories; 0 = the pairs used for the other factors. 'Neither' counts as half.
    With start < 0: stories against their own broken copies instead."""
    judge, rows = load_registry()[judge_id], []
    if start < 0:
        rng, picked = random.Random(0), sabotage.pick_stories(20)
        pairs = [(f"{kind}-{k}", kind, "\n\n".join(x["paras"]),
                  "\n\n".join(sabotage.sabotage(x["paras"], picked[(k + 1) % len(picked)]["paras"], kind, rng)))
                 for kind in ("shuffle", "swap") for k, x in enumerate(picked)]
    else:
        pairs = [(i, "people", p["chosen_story"], p["rejected_story"])
                 for i, p in enumerate(fresh_pairs()) if start <= i < start + PEOPLE_PAIRS]

    async def one(i, kind: str, good: str, bad: str, first: bool) -> None:
        a, b = (good, bad) if first else (bad, good)
        try:
            t = (await client.complete(_ask(judge, ASK_PAYOFF.format(a=a, b=b), 700))).text
        except Exception as e:
            t = f"ERROR {type(e).__name__}: {str(e)[:200]}"
        rows.append({"group": i, "kind": kind, "right": payoff_right(t, first), "text": t, "longer": float(len(good.split()) > len(bad.split()))})
    await asyncio.gather(*(one(*p, f) for p in pairs for f in (True, False)))
    (out_dir / "planted").mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / "planted" / f"payoff_{'broken' if start < 0 else 'people' + (str(start) if start else '')}_{judge_id}.jsonl", rows)
    ok, problem = _answered(rows)
    if problem:
        return problem
    tail = f"Neither: {sum(r['right'] == 0.5 for r in ok) / len(ok):.2f}. Answered {len(ok)} of {len(rows)}."
    if start < 0:
        return "; ".join(f"intact over {k} {_f(clustered_ci((r['group'], r['right']) for r in ok if r['kind'] == k))}" for k in ("shuffle", "swap")) + ". " + tail
    ours, longer = (group_means((r["group"], r[k]) for r in ok) for k in ("right", "longer"))
    d = paired_diff_ci(ours, longer)
    return (f"Agrees with readers {_f(mean_ci(list(ours.values())))}; the longer story {_f(mean_ci(list(longer.values())))}; difference "
            f"{d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f}). {tail}")


def guess_report(rows: list[dict]) -> str:
    ok, problem = _answered(rows)
    if problem:
        return problem
    by = {e: {r["group"]: r["right"] for r in ok if r["early"] == e} for e in ("plain_early", "hint", "decoy")}
    out = ["Share of six guesses that name the twist beforehand.", "", "| Early passage | right |", "|---|---|"]
    out += [f"| {e} | {_f(mean_ci(list(v.values())))} |" for e, v in by.items()]
    for e in ("plain_early", "decoy"):
        d = paired_diff_ci(by["hint"], by[e])
        out.append(f"\nHint minus {e}: {d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f})")
    return "\n".join(out)
