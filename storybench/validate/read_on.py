"""E62. Follow a secondary vote result on 128 fresh prompts. Read labels only on replay."""

import argparse
import asyncio
import json
from statistics import fmean

from storybench.config import DATA
from storybench.validate import questions as q
from storybench.validate.routes import PICK, Pick
from storybench.validate.trajectory_packets import READER, WRITER, Study
from storybench.validate.trajectory_report import interval
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "read_on"
PREVIOUS = "3713c5e8deed50eeab2c9ce1c823101ea23b7877ee554beffe0155a5529514b6"


def sample():
    panel = q.sample(192)
    if digest({i: panel[i] for i in range(64)}) != PREVIOUS:
        raise ValueError("Prior E61 selection changed")
    return {i: panel[i+64] for i in range(128)}


def score(texts, picks, labels):
    if set(picks) != {"codex", "opus"}:
        raise ValueError("Both readers needed")
    q.require(texts, 128)
    for group in picks.values():
        if any(set(row) != {0, 1} for row in q.require(group, 128)):
            raise ValueError("Two presentations needed")
    targets = [q.higher(r["votes"], 0) for r in q.require(labels, 128)]

    def credit(i, choice):
        return .5 if targets[i] == "tie" or choice in ("tie", "pass") else float(targets[i] == choice)

    length = [credit(i, q.higher(len(texts[i]["a"].split()), len(texts[i]["b"].split()))) for i in range(128)]
    before = [credit(i, q.higher(labels[i]["earlier"], 0)) for i in range(128)]
    result = {"length": interval(length), "earlier": interval(before)}
    for reader, group in picks.items():
        cells = [[credit(i, c) for c in group[i].values()] for i in range(128)]
        flat = [x for row in cells for x in row]
        scores = [fmean(r) for r in cells]
        repeat = interval(q.agree(*r.values()) for r in q.require(group, 128))
        valid = sum(c != "pass" for row in group.values() for c in row.values())
        gap = interval(a-b for a, b in zip(scores, length, strict=True))
        out = {**interval(scores), "usable": valid, "repeat": repeat, "vs_length": gap,
               "wins": flat.count(1), "losses": flat.count(0), "half": flat.count(.5)}
        out["pass"] = (out["mean"] >= .60 and out["ci90"][0] > .50 and gap["mean"] > 0
                       and valid >= 192 and repeat["mean"] >= .75)
        result[reader] = out
    result["pass"] = all(result[name]["pass"] for name in picks)
    together, aligned = [], []
    for i in range(128):
        a, b = (list(group[i].values()) for group in picks.values())
        aligned.append(fmean(q.agree(x, y) for x in a for y in b))
        if len(set(a+b)) == 1 and a[0] != "pass":
            together.append(credit(i, a[0]))
    result["agreement"] = interval(aligned)
    result["unanimous"] = {"n": len(together), "wins": together.count(1),
                           "votes": interval(together) if together else None}
    return result


async def run(phase):
    panel = sample()
    texts = {i: {k: "\n\n".join(q.votes.segments(t)[:3]) for k, t in r["texts"].items()}
             for i, r in panel.items()}
    study = Study(live=phase == "read", root=ROOT)
    try:
        frozen(ROOT / "sample.json", {"sample": digest(panel)}, create=study.live)
        picks = {}
        for name, model in (("codex", READER), ("opus", WRITER)):
            rows, key = q.pairs(texts, "choices/62/" + name)
            choices = await study.batch(name, rows, PICK, Pick, model=model, size=16)
            picks[name] = q.unblind(choices, key)
        frozen(ROOT / "choices.json", {"choices": digest(picks)}, create=study.live)
        if not study.live:
            out = {**score(texts, picks, q.votes.outcomes(panel)), "packets": digest(study.manifest)}
            frozen(ROOT / "results.json", out, create=True)
            print(json.dumps(out, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("read", "report"))
    asyncio.run(run(parser.parse_args().phase))
