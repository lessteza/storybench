"""E61. Freeze independent question scores before reading choices or archived votes."""

import argparse
import asyncio
import json
import random
from collections import defaultdict
from statistics import fmean, median

from storybench.config import DATA
from storybench.validate import routes, trajectory_votes as votes
from storybench.validate.consult import UNSAFE
from storybench.validate.routes_report import points, require
from storybench.validate.third_reader import PANEL, unblind
from storybench.validate.third_report import agree
from storybench.validate.trajectory_packets import WRITER, Record, Study
from storybench.validate.trajectory_report import interval
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "questions"
PROMPT = """Read each excerpt separately. Is there a specific unresolved question about a character's
identity, history, motives, relationships or unexplained behavior raised by a concrete fact on the
page? Use only what's explicit here. Exclude mere uncertainty about achieving a goal, generic
curiosity about what happens next, atmosphere alone, confusing prose and facts already explained.
If several qualify, select the strongest. If present, give that question and copy one exact,
uninterrupted phrase (about 3–8 words) supporting it directly from the text, no ellipses. Also say
whether concrete evidence narrows the possible explanations and whether the answer clearly matters
to what someone in the story stands to gain or lose. If absent use empty strings and false flags.
Return {"question":string,"quote":string,"clue":boolean,"stakes":boolean} per ID."""


class Question(Record):
    question: str
    quote: str
    clue: bool
    stakes: bool


def validate(text, item):
    quote = " ".join(item["quote"].split())
    if item["question"].strip():
        if not quote or quote not in " ".join(text.split()):
            raise ValueError("Absent supporting phrase")
    elif quote or item["clue"] or item["stakes"]:
        raise ValueError("Unanchored score")


def select(rows, excluded, previous, panel, n=64):
    """Order by normalized text. Neither the selection nor side assignment uses winning position."""
    blocked = {votes.norm(r["prompt"]) for r in excluded}
    seen = {votes.norm(r[s + "_story"]) for r in excluded for s in votes.SIDES}
    old = {votes.norm(t) for row in previous.values() for t in row["texts"].values()}
    old.update(votes.norm(" ".join(v)) for row in panel.values() for v in row["pool"].values())
    seen.update(old)
    index = defaultdict(dict)
    def order(value):
        return digest(["questions/61", value])
    for i, row in enumerate(rows):
        prompt = votes.norm(row["prompt"])
        if not prompt or prompt in blocked:
            continue
        a, b = sorted((votes.norm(row[s + "_story"]), row[s + "_story"].strip()) for s in votes.SIDES)
        if a[0] in old or b[0] in old:
            blocked.add(prompt)
            continue
        if a[0] == b[0] or a[0] in seen or b[0] in seen:
            continue
        lo, hi = sorted((len(a[0].split()), len(b[0].split())))
        if lo < 170 or hi > 450 or hi > 1.25*lo:
            continue
        delta = (row["chosen_timestamp"]-row["rejected_timestamp"]).total_seconds()
        if abs(delta) > 900 or UNSAFE.search(a[1]) or UNSAFE.search(b[1]):
            continue
        index[prompt].setdefault((a, b), i)
    out = {}
    for prompt in sorted(index.keys() - blocked, key=order):
        for pair in sorted(index[prompt], key=order):
            if any(k in seen for k, _ in pair):
                continue
            texts = {key: text for key, (_, text) in zip("ab", sorted(pair, key=order))}
            out[len(out)] = {"row": index[prompt][pair], "texts": texts}
            seen.update(k for k, _ in pair)
            break
        if len(out) == n:
            return out
    raise ValueError("Insufficient disjoint pairs")


def sample(n=64):
    import pyarrow.parquet as pq
    previous = votes.sample()  # pins both releases
    cols = ["prompt", "chosen_story", "rejected_story"]
    rows = pq.read_table(votes.TRAIN, columns=cols+[s+"_timestamp" for s in votes.SIDES]).to_pylist()
    excluded = pq.read_table(votes.LITBENCH, columns=cols).to_pylist()
    panel = routes.select(rows, excluded, previous)
    if digest(panel) != PANEL:
        raise ValueError("E56 panel changed")
    return select(rows, excluded, previous, panel, n=n)


def higher(a, b):
    return "a" if a > b else "b" if a < b else "tie"


def predictions(texts, items):
    def grade(r):
        return int(bool(r["question"].strip())) + r["clue"] + r["stakes"]
    return {i: {"score": higher(*(grade(items[i][s]) for s in "ab")),
                "length": higher(*(len(row[s].split()) for s in "ab"))} for i, row in texts.items()}


def pairs(texts, seed="choices/61"):
    rng = random.Random(seed)
    tasks, key = {}, {}
    for i, row in sorted(texts.items()):
        tasks[i], key[i] = {}, {}
        order = rng.sample(["a", "b"], 2)
        for j in (0, 1):
            key[i][j] = dict(zip("AB", order))
            tasks[i][j] = {k: row[v] for k, v in key[i][j].items()}
            order.reverse()
    return tasks, key


def score(pred, picks, labels):
    for group in (pred, picks, labels):
        require(group, 64)
    if any(set(r) != {0, 1} for r in picks.values()):
        raise ValueError("Expected two presentations per prompt")
    metrics, arrays, public = {}, {}, {}
    for k in ("score", "length"):
        cells = [[points(c, pred[i][k]) for c in row.values()] for i, row in enumerate(require(picks, 64))]
        arrays[k] = [fmean(r) for r in cells]
        flat = [p for r in cells for p in r]
        metrics[k] = {**interval(arrays[k]), "wins": flat.count(1), "half": flat.count(.5),
                      "losses": flat.count(0), "untied": sum(r[k] != "tie" for r in pred.values())}
    metrics["difference"] = interval(x-y for x, y in zip(arrays["score"], arrays["length"], strict=True))
    metrics["repeat"] = interval(agree(*r.values()) for r in picks.values())
    metrics["usable"] = sum(p != "pass" for row in picks.values() for p in row.values())
    main = metrics["score"]
    metrics["pass"] = (main["mean"] >= .60 and main["ci90"][0] > .50 and main["untied"] >= 48
                       and metrics["difference"]["mean"] > 0 and metrics["usable"] >= 96
                       and metrics["repeat"]["mean"] >= .75)
    for i, r in enumerate(require(labels, 64)):
        winner = higher(r["votes"], 0)
        def vs_vote(v):
            return .5 if winner == "tie" else points(winner, v)
        public[i] = {k: vs_vote(p) for k, p in pred[i].items()}
        public[i]["earlier"] = vs_vote(higher(r["earlier"], 0))
        public[i]["opus"] = fmean(.5 if v == "pass" else vs_vote(v) for v in picks[i].values())
    metrics["votes"] = {k: interval(r[k] for r in public.values()) for k in public[0]}
    return metrics


async def run(phase):
    study = Study(live=phase != "report", root=ROOT)
    try:
        panel = sample()
        texts = {i: {k: "\n\n".join(votes.segments(t)[:3]) for k, t in r["texts"].items()}
                 for i, r in panel.items()}
        items = await study.batch("individual", texts, PROMPT, Question, size=8, validate=validate)
        pred = predictions(texts, items)
        hashes = {"panel": digest(panel), "predictions": digest(pred), "items": digest(items)}
        frozen(ROOT / "before.json", hashes, create=phase == "predict")
        print(hashes, flush=True)
        if phase == "predict":
            return
        tasks, key = pairs(texts)
        answer = await study.batch("choices", tasks, routes.PICK, routes.Pick, model=WRITER, size=16)
        picks = unblind(answer, key)
        frozen(ROOT / "choices.json", {"choices": digest(picks)}, create=phase == "read")
        if phase == "report":
            result = score(pred, picks, votes.outcomes(panel))
            ratios = [sorted(len(t.split()) for t in r.values()) for r in texts.values()]
            result["length_ratio"] = median(hi/lo for lo, hi in ratios)
            result["packets"] = digest(study.manifest)
            frozen(ROOT / "results.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("predict", "read", "report"))
    asyncio.run(run(parser.parse_args().phase))
