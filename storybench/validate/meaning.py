"""Character arcs, symbols and takeaways: do they work, not are they there. (plan: research/plan-2026-12-23e.md)

  arc, symbol   planted in plain stories, and intact against shuffled human stories. The judge quotes its lines; code checks that they
                exist and come in order, and voids the claim otherwise.
  takeaway      three simulated readers write one sentence each after the ending; blind matching shows whether they agree on something that
                belongs to this story.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import random
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.runs import paragraphs, parse_json, read_jsonl, write_jsonl
from storybench.stages.generate import split_title
from storybench.stages.judge import parse_winner
from storybench.validate import planted, sabotage
from storybench.validate.faceoff import pairwise_request
from storybench.validate.grid import PEOPLE_PAIRS, _answered, _ask, _f
from storybench.validate.humans import WRITE
from storybench.validate.litbench import fresh_pairs
from storybench.validate.reinterp_check import find_pos

SLOTS = (3, 6, 10)
READERS = ("claude-sonnet-5.5-cli", "claude-opus-5.5-cli", "claude-haiku-5.5-cli")
BLOCK = 8

WANTED = {
    "arc": """All about one person of the story, the same one each time.
After sentence 3: - "before": shows by an act or remark a habit or belief of this person that costs them something.
After sentence 6: - "cause": a small event that bears directly on that habit or belief. - "decoy": an event just as notable, which has nothing to do with it.
After sentence 10: - "after": shows by an act or remark that the person has changed in exactly this. - "firm": the person keeps to the habit or belief,
knowing what the "cause" event has shown, and pays for it.
Never name the change or its reason in any passage.""",
    "symbol": """All about one ordinary object.
After sentence 3: - "object": the object appears in passing, with one plain detail.
After sentence 10: - "changed": the object returns with the same detail, and by what is done with it now stands for something larger between the people. Do not
say what it stands for. - "repeated": the object returns with the same detail, mentioned as plainly as before and just as noticeably.""",
}
NEUTRAL = '- "plain_{n}": after sentence {n}, an ordinary detail that changes nothing.'
KEYS = {"arc": ("before", "cause", "decoy", "after", "firm"), "symbol": ("object", "changed", "repeated")}
PLAIN = tuple(f"plain_{n}" for n in SLOTS)
VERSIONS = {
    "arc": {"plain": PLAIN, "earned": ("before", "cause", "after"), "uncaused": ("before", "decoy", "after"), "firm": ("before", "cause", "firm")},
    "symbol": {"plain": PLAIN, "changed": ("object", "plain_6", "changed"), "repeated": ("object", "plain_6", "repeated")},
}
PLAN = {
    "arc": [("same", "uncaused", "earned"), ("same", "uncaused", "firm"), ("same", "firm", "earned"), ("ring", "uncaused", "earned")],
    "symbol": [("same", "repeated", "changed"), ("same", "plain", "repeated"), ("ring", "repeated", "changed")],
}
QUOTES = {"arc": ("before", "cause", "after"), "symbol": ("early", "return")}
ASK = {
    "arc": """Compare two stories on one thing only: whose inner path is better earned? A character may change, or may hold to who they are when that is
tested; both count the same. It is earned if an event in the story acts on exactly this side of the character, and the ending follows from it.

For each story quote three lines, word for word and in the order they stand in the story:
"before": shows who the character is; "cause": the event that acts on exactly that; "after": shows them changed in it, or holding to it.
If one of the three is missing, or the event has nothing to do with it, write null for that story.""",
    "symbol": """Compare two stories on one thing only: in which does a thing come to stand for more than itself? It must be something concrete that appears
early, returns later, and means something different or larger when it returns.

For each story quote two lines, word for word and in the order they stand in the story:
"early": the thing, before it means more; "return": the thing again, now meaning more. A thing that merely appears twice does not count,
nor does a comparison used once. If there is none, write null for that story.""",
}
FORM = """
=== STORY A ===
{a}

=== STORY B ===
{b}

Everything else is beside the point: which story is better, livelier or better written. Answer as JSON:
{{"A": {shape} or null, "B": the same or null, "reason": "one sentence", "winner": "A", "B" or "NEITHER"}}"""

TAKE = """Read this story once, as you would for pleasure.

=== STORY ===
{story}

What does it say about life, beyond its own events? One plain sentence of at most 20 words that someone who has not read it would understand, without
names, objects or events from the story. If it says nothing beyond its events, write "NONE". And if a line in the story states this outright, quote that line.
Answer as JSON: {{"takeaway": "...", "stated": "quoted line" or null}}"""

MATCH = """Two readers wrote, for several stories, one sentence on what the story says about life. Their lists are in different orders.

Reader one:
{one}

Reader two:
{two}

For each number of reader one, give the letter of reader two's sentence that says most nearly the same about life. A letter may be used more than once.
Give null if nothing comes close.
Answer as JSON: {{"1": "letter", ...}}"""


def assemble(sentences: list[str], passages: dict, names: tuple[str, ...]) -> str:
    at, out = dict(zip(SLOTS, names)), []
    for i, s in enumerate(sentences, start=1):
        out.append(s.strip())
        if i in at:
            out.append(passages[at[i]].strip())
    return " ".join(out)


def valid(claim, text: str, names: tuple[str, ...]) -> bool:
    """Every quote is in the story, and they come in order."""
    if not isinstance(claim, dict):
        return False
    at = [find_pos(str(claim.get(n) or ""), text) for n in names]
    return -1 not in at and all(x < y for x, y in zip(at, at[1:]))


def decide(kind: str, answer: str, a: str, b: str, good_is_a: bool) -> float | None:
    """1 if the expected story wins, 0.5 for neither, None without an answer. A void claim cannot win."""
    got = None if answer.startswith("ERROR ") else parse_json(answer)
    if not got or str(got.get("winner")).upper() not in ("A", "B", "NEITHER"):
        return None
    ok = {"A": valid(got.get("A"), a, QUOTES[kind]), "B": valid(got.get("B"), b, QUOTES[kind])}
    if ok["A"] and ok["B"]:
        w = got["winner"].upper()
    else:
        w = "A" if ok["A"] else "B" if ok["B"] else "NEITHER"
    return 0.5 if w == "NEITHER" else float((w == "A") == good_is_a)


def compare(model, kind: str, a: str, b: str) -> dict:
    shape = "{" + ", ".join(f'"{n}": "..."' for n in QUOTES[kind]) + "}"
    return _ask(model, ASK[kind] + "\n" + FORM.format(a=a, b=b, shape=shape), 900, True)


def shuffled_pairs(n: int) -> list[tuple[int, str, str]]:
    rng, out = random.Random(0), []
    for k, s in enumerate(sabotage.pick_stories(n)):
        out.append((k, "\n\n".join(s["paras"]), "\n\n".join(sabotage.sabotage(s["paras"], [], "shuffle", rng))))
    return out


async def _text(client: LLMClient, request: dict) -> str:
    try:
        return (await client.complete(request)).text
    except Exception as e:
        return f"ERROR {type(e).__name__}: {str(e)[:200]}"


async def write(kind: str, client: LLMClient, *, out_dir: Path, writer_id: str) -> str:
    writer = load_registry()[writer_id]
    keys = (*KEYS[kind], *PLAIN)

    async def one(k: int, setting: str) -> dict:
        for attempt in range(3):
            got = parse_json(await _text(client, _ask(writer, planted.BASE.format(
                setting=setting, n=planted.SENTENCES, early=planted.EARLY, late=planted.LATE), 1500, True, attempt)))
            sentences = (got or {}).get("sentences") or []
            if len(sentences) == planted.SENTENCES:
                break
        else:
            return {"id": k, "ok": False}
        wanted = "\n".join([WANTED[kind], *(NEUTRAL.format(n=n) for n in SLOTS)])
        prompt = planted.PASSAGES.format(wanted=wanted, keys=", ".join(f'"{x}": "..."' for x in keys),
                                         story="\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1)))
        for attempt in range(3):
            p = parse_json(await _text(client, _ask(writer, prompt, 3000, True, attempt))) or {}
            bad = [x for x in keys if not 20 <= len(str(p.get(x, "")).split()) <= 42]
            if not bad:
                break
        return {"id": k, "ok": not bad, "bad": bad, "sentences": sentences, "passages": p}
    rows = await asyncio.gather(*(one(k, s) for k, s in enumerate(planted.SETTINGS)))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"{kind}.jsonl", rows)
    return f"{kind}: {sum(r['ok'] for r in rows)} of {len(rows)} stories ready. " + "; ".join(str(r.get("bad")) for r in rows if not r["ok"])


async def judge(kind: str, client: LLMClient, *, out_dir: Path, judge_id: str) -> str:
    model = load_registry()[judge_id]
    items = {r["id"]: r for r in read_jsonl(out_dir / f"{kind}.jsonl") if r["ok"]}
    ids, rows = sorted(items), []

    async def ask(part: str, group, good: str, bad: str, first: bool) -> None:
        a, b = (good, bad) if first else (bad, good)
        t = await _text(client, compare(model, kind, a, b))
        rows.append({"part": part, "group": group, "good_first": first, "right": decide(kind, t, a, b, first), "text": t})
    jobs = []
    for mode, low, high in PLAN[kind]:
        for n, x in enumerate(ids):
            y = x if mode == "same" else ids[(n + 1) % len(ids)]
            make = lambda i, v: assemble(items[i]["sentences"], items[i]["passages"], VERSIONS[kind][v])  # noqa: E731
            name = f"{high} over {low}, {mode}"
            jobs += [ask(name, f"{x}-{y}", make(y, high), make(x, low), n % 2 == 0), ask(name, f"{x}-{y}", make(x, high), make(y, low), n % 2 == 1)]
    jobs += [ask("intact over shuffled", k, good, bad, f) for k, good, bad in shuffled_pairs(20) for f in (True, False)]
    await asyncio.gather(*jobs)
    rows.sort(key=lambda r: (r["part"], str(r["group"]), r["good_first"]))
    write_jsonl(out_dir / f"{kind}_{judge_id}.jsonl", rows)
    report = judge_report(kind, rows, judge_id)
    (out_dir / f"{kind}_report_{judge_id}.md").write_text(report)
    return report


def judge_report(kind: str, rows: list[dict], judge_id: str) -> str:
    ok, problem = _answered(rows)
    head = [f"# {kind}: {judge_id}", ""]
    if problem:
        return "\n".join([*head, problem])
    out = [*head, "| Comparison | wins ('neither' = half) | with an answer | wins among those |", "|---|---|---|---|"]
    for part in dict.fromkeys([*(f"{h} over {lo}, {m}" for m, lo, h in PLAN[kind]), "intact over shuffled"]):
        rs = [r for r in ok if r["part"] == part]
        said = [r for r in rs if r["right"] != 0.5]
        out.append(f"| {part} | {_f(clustered_ci((r['group'], r['right']) for r in rs))} | {len(said) / max(1, len(rs)):.2f} | "
                   f"{_f(clustered_ci((r['group'], r['right']) for r in said))} |")
    return "\n".join([*out, "", f"Answered: {len(ok)} of {len(rows)}."])


async def people(kind: str, client: LLMClient, *, out_dir: Path, judge_id: str, start: int = 0) -> str:
    model, rows = load_registry()[judge_id], []

    async def one(i: int, p: dict, first: bool) -> None:
        a, b = (p["chosen_story"], p["rejected_story"])[:: 1 if first else -1]
        t = await _text(client, compare(model, kind, a, b))
        rows.append({"group": i, "right": decide(kind, t, a, b, first), "text": t,
                     "longer": float(len(p["chosen_story"].split()) > len(p["rejected_story"].split()))})
    await asyncio.gather(*(one(i, p, f) for i, p in enumerate(fresh_pairs()) if start <= i < start + PEOPLE_PAIRS for f in (True, False)))
    write_jsonl(out_dir / f"{kind}_people{start}_{judge_id}.jsonl", rows)
    return people_report(rows)


def people_report(rows: list[dict]) -> str:
    ok, problem = _answered(rows)
    if problem:
        return problem
    ours, longer = (group_means((r["group"], r[k]) for r in ok) for k in ("right", "longer"))
    d = paired_diff_ci(ours, longer)
    return (f"Agrees with readers {_f(mean_ci(list(ours.values())))}; the longer story {_f(mean_ci(list(longer.values())))}; difference {d[0]:+.2f} "
            f"({d[1]:+.2f} to {d[2]:+.2f}). Neither: {sum(r['right'] == 0.5 for r in ok) / len(ok):.2f}. Answered {len(ok)} of {len(rows)}.")


# --- takeaway ---------------------------------------------------------------------------------

def blocks(ids: list, size: int = BLOCK) -> list[list]:
    """Blocks of `size`; the last ones overlap if the number does not divide."""
    return [ids[i:i + size] if i + size <= len(ids) else ids[-size:] for i in range(0, len(ids), size)]


def match_request(model, one: list[str], two: list[str]) -> dict:
    return _ask(model, MATCH.format(one="\n".join(f"{i}. {s}" for i, s in enumerate(one, 1)),
                                    two="\n".join(f"{chr(65 + i)}. {s}" for i, s in enumerate(two))), 300, True)


async def takeaway(client: LLMClient, *, out_dir: Path, judge_id: str, pairs: int = 0) -> str:
    """pairs = 0: intact against shuffled stories. Otherwise that many fresh LitBench pairs."""
    reg = load_registry()
    if pairs:
        sets = {"people": {(i, side): p[f"{side}_story"] for i, p in enumerate(fresh_pairs()[:pairs]) for side in ("chosen", "rejected")}}
    else:
        known = shuffled_pairs(16)
        sets = {"intact": {k: good for k, good, _ in known}, "shuffled": {k: bad for k, _, bad in known}}
    said: dict = {}

    async def read(name: str, k, text: str, r: str) -> None:
        got = parse_json(await _text(client, _ask(reg[r], TAKE.format(story=text), 300, True)))
        stated = str((got or {}).get("stated") or "")
        said[name, k, r] = {"takeaway": str(got["takeaway"]).strip() if got and got.get("takeaway") else None, "stated": find_pos(stated, text) != -1}
    await asyncio.gather(*(read(n, k, t, r) for n, s in sets.items() for k, t in s.items() for r in READERS))
    missing = sum(v["takeaway"] is None for v in said.values())
    if missing > 0.05 * len(said):
        return f"Not scored: {missing} of {len(said)} readings are missing. Run it again."
    hits: list[dict] = []

    async def match(name: str, block: list, n: int, r1: str, r2: str) -> None:
        rng = random.Random(f"{n}-{r1}-{r2}")  # the same shuffles for intact and shuffled stories
        x, y = block[:], block[:]
        rng.shuffle(x)
        rng.shuffle(y)
        words = lambda ks, r: [said[name, k, r]["takeaway"] or "NONE" for k in ks]  # noqa: E731
        got = parse_json(await _text(client, match_request(reg[judge_id], words(x, r1), words(y, r2))))
        for i, k in enumerate(x, start=1):
            both = "NONE" not in (words([k], r1)[0].upper().strip("."), words([k], r2)[0].upper().strip("."))
            v = None if got is None or str(i) not in got else float(both and str(got[str(i)]).strip().upper()[:1] == chr(65 + y.index(k)))
            hits.append({"set": name, "group": k, "right": v, "readers": [r1, r2]})
    await asyncio.gather(*(match(name, b, n, r1, r2) for name, s in sets.items() for n, b in enumerate(blocks(list(s)))
                           for r1 in READERS for r2 in READERS if r1 != r2))
    tag = f"people{pairs}" if pairs else "known"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"takeaway_{tag}_{judge_id}.jsonl", hits)
    (out_dir / f"takeaway_{tag}_sentences.json").write_text(json.dumps([{"set": n, "story": k, "reader": r, **v} for (n, k, r), v in said.items()], indent=1))
    ok, problem = _answered(hits)
    if problem:
        return problem
    of = {name: group_means((h["group"], h["right"]) for h in ok if h["set"] == name) for name in sets}
    stated = {name: group_means((k, v["stated"]) for (n, k, _), v in said.items() if n == name) for name in sets}
    out = [f"{name}: readers' sentences matched {_f(mean_ci(list(v.values())))}, chance {1 / BLOCK:.2f}; stated outright {mean_ci(list(stated[name].values()))[0]:.2f}"
           for name, v in of.items()]
    if pairs:
        score = {i: (lambda c, r: 1.0 if c > r else 0.5 if c == r else 0.0)(of["people"][i, "chosen"], of["people"][i, "rejected"]) for i in range(pairs)}
        rows = [{"group": i, "right": v, "longer": float(len(sets["people"][i, "chosen"].split()) > len(sets["people"][i, "rejected"].split()))}
                for i, v in score.items()]
        out.append(people_report(rows))
        t = stated["people"]
        out.append("Stated outright, upvoted minus other: {:+.2f} ({:+.2f} to {:+.2f}).".format(*mean_ci([t[i, "chosen"] - t[i, "rejected"] for i in range(pairs)])))
    else:
        out.append("Intact minus shuffled: {:+.2f} ({:+.2f} to {:+.2f}).".format(*paired_diff_ci(of["intact"], of["shuffled"])[:3]))
    return "\n".join(out)


# --- professional stories (E32) ---------------------------------------------------------------

EXPERT = {"arc": 14, "symbol": 12}  # which of the experts' 14 questions a measure should agree with


def expert_pairs(root: Path) -> list[dict]:
    """All same-plot pairs of the 48 stories, the human story first where there is one, with experts' yes-counts per question."""
    stories = {s["story_id"]: s for s in json.loads((root / "ttcw/output/ttcw_short_stories.json").read_text())}
    yes: dict = {}
    for a in json.loads((root / "ttcw/input/ttcw_annotations.json").read_text()):
        yes[a["story_id"], a["ttcw_idx"]] = yes.get((a["story_id"], a["ttcw_idx"]), 0) + (a["binary_verdict"] == "Yes")
    clean = lambda t: "\n\n".join(paragraphs(t))  # noqa: E731
    out = []
    for plot in sorted({s.split("_")[0] for s in stories}, key=int):
        for x, y in itertools.combinations(("NewYorker", "Claude", "GPT3.5", "GPT4"), 2):
            a, b = f"{plot}_{x}", f"{plot}_{y}"
            out.append({"plot": plot, "x": x, "y": y, "prompt": stories[a]["plot"], "a": clean(stories[a]["content"]), "b": clean(stories[b]["content"]),
                        "yes": {q: (yes[a, q], yes[b, q]) for q in EXPERT.values()}})
    return out


async def professional(kind: str, client: LLMClient, *, out_dir: Path, judge_id: str, writer_id: str, root: Path,
                       flat: bool = False) -> str:
    """flat: no paragraph breaks on either side, human against model only (the human texts were published without breaks)."""
    reg, out, rows = load_registry(), [], []
    model, pairs = reg[judge_id], expert_pairs(root)
    if flat:
        pairs = [p for p in pairs if p["x"] == "NewYorker"]
    human = [p for p in pairs if p["x"] == "NewYorker" and p["y"] == "GPT4"]

    async def ask(part: str, plot: str, a: str, b: str, first: bool, **extra) -> None:
        if flat:
            a, b = (" ".join(t.split()) for t in (a, b))
        one, two = (a, b) if first else (b, a)
        if part.endswith("judge"):
            t = await _text(client, pairwise_request(model, "v2", extra["prompt"], one, two))
            v = None if t.startswith("ERROR ") else parse_winner(t)
            right = None if v is None else float(v == ("A" if first else "B"))
        else:
            t = await _text(client, compare(model, kind, one, two))
            right = decide(kind, t, one, two, first)
        rows.append({"part": part, "group": plot, "right": right, "text": t, "longer": float(len(a.split()) > len(b.split())), **extra})
    if kind == "symbol":
        rng = random.Random(0)
        # these texts have no paragraph breaks: both copies are cut into the same blocks
        cut = [(p["plot"], sentence_blocks(p["a"])) for p in human]
        await asyncio.gather(*(ask("shuffled", plot, "\n\n".join(b), bad, f) for plot, b in cut
                               for bad in ["\n\n".join(sabotage.sabotage(b, [], "shuffle", rng))] for f in (True, False)))
        ok, problem = _answered(rows)
        if problem:
            return problem
        said = [r["right"] for r in ok if r["right"] != 0.5]
        share, won = len(said) / len(ok), sum(said) / max(1, len(said))
        out.append(f"New Yorker stories over shuffled copies: answered {share:.2f}, right among those {won:.2f}")
        if share < 0.5 or won < 0.8:
            return "\n".join([*out, "Stops here, by the rule."])
        await asyncio.gather(*(ask("measure", p["plot"], p["a"], p["b"], f, x=p["x"], y=p["y"], yes=p["yes"][EXPERT[kind]])
                               for p in pairs if p["x"] == "NewYorker" for f in (True, False)))
    else:
        async def new(p: dict) -> tuple[str, str, str]:
            t = await _text(client, build_request(reg[writer_id], [{"role": "user", "content": WRITE.format(
                plot=p["prompt"], words=round(len(p["a"].split()), -2))}], max_tokens=16000))
            return p["plot"], p["a"], "" if t.startswith("ERROR ") else "\n\n".join(paragraphs(split_title(t)[1]))
        fresh = [x for x in await asyncio.gather(*(new(p) for p in human)) if x[2]]
        plots = {p["plot"]: p["prompt"] for p in human}
        await asyncio.gather(*(ask(part, *x, f, prompt=plots[x[0]]) for x in fresh for part in ("new", "new judge") for f in (True, False)),
                             *(ask(part, p["plot"], p["a"], p["b"], f, x=p["x"], y=p["y"], yes=p["yes"][EXPERT[kind]], prompt=p["prompt"])
                               for p in pairs for part in ("measure", "judge") for f in (True, False)))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"{kind}_professional{'_flat' if flat else ''}_{judge_id}.jsonl", rows)
    ok, problem = _answered(rows)
    return "\n".join([*out, problem]) if problem else "\n".join([*out, *expert_report(ok)])


def sentence_blocks(text: str, size: int = 5) -> list[str]:
    """Blocks of sentences, for texts published without paragraph breaks."""
    parts = re.split(r"(?<=[.!?”\"])\s+(?=[A-Z“\"])", " ".join(text.split()))
    return [" ".join(parts[i:i + size]) for i in range(0, len(parts), size)]


def expert_report(rows: list[dict]) -> list[str]:
    """Does the measure pick the story to which more experts said yes?"""
    out = []
    sure = [r for r in rows if r.get("yes") and r["yes"][0] != r["yes"][1]]
    agree = lambda r, k: r[k] if r["yes"][0] > r["yes"][1] else 1 - r[k]  # noqa: E731
    for name, keep in (("all pairs", lambda r: True), ("human against model", lambda r: r["x"] == "NewYorker"), ("two models", lambda r: r["x"] != "NewYorker")):
        by = {part: [r for r in sure if r["part"] == part and keep(r)] for part in ("measure", "judge")}
        if not by["measure"]:
            continue
        line = f"{name}, {len(by['measure']) // 2} pairs: measure agrees with experts {_f(clustered_ci((r['group'], agree(r, 'right')) for r in by['measure']))}"
        line += f", longer story {_f(clustered_ci((r['group'], agree(r, 'longer')) for r in by['measure']))}"
        if by["judge"]:
            ours, judge_ = (group_means((r["group"], agree(r, "right")) for r in by[p]) for p in ("measure", "judge"))
            line += ", ordinary judge {}, measure minus judge {:+.2f} ({:+.2f} to {:+.2f})".format(
                _f(clustered_ci((r["group"], agree(r, "right")) for r in by["judge"])), *paired_diff_ci(ours, judge_)[:3])
        out.append(line + f"; neither {sum(r['right'] == 0.5 for r in by['measure']) / len(by['measure']):.2f}")
    for name in ("measure", "judge"):
        rs = [r for r in rows if r["part"] == name and r.get("x") == "NewYorker"]
        if rs:
            out.append(f"New Yorker over 2023 models, {name}: {_f(clustered_ci((r['group'], r['right']) for r in rs))}")
    for name in ("new", "new judge"):
        new = [r for r in rows if r["part"] == name]
        if new:
            out.append(f"New Yorker over a new model on the same plots, {name}: {_f(clustered_ci((r['group'], r['right']) for r in new))}, {len(new) // 2} plots")
    return out
