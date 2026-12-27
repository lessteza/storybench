"""E59. Same ending texts, same length, opposite testimony or no verdict."""

import argparse
import asyncio
import json
import random
from collections import Counter

from storybench.config import DATA
from storybench.validate.forks import COMPARE, Judgment, reader
from storybench.validate.forks_report import checked
from storybench.validate.forks_writer import ROOT as PREVIOUS, endings
from storybench.validate.trajectory_packets import WRITER, Record, Study, Text
from storybench.validate.trajectory_report import rate
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "accounts"
CHANGES = ("outcome", "recipient")
LABELS = ("M", "D", "U")
WRITE = """Read each scene and its ending. Write TWO alternative endings to the same scene.
Each is one natural 18–30 word sentence. Use the original names and writing style. Leave the
scene exactly as given. The new sentence will replace the entire ending.
outcome: change the lasting result materially for the SAME person who got the original benefit
or loss. Make it incompatible with the original result.
recipient: preserve the exact same lasting outcome, transfer it to a DIFFERENT established
character in a different role relative to the person making the decision. Make it unambiguous
who gets the result. Do not add a second benefit to anyone else.
Return {"outcome":string,"recipient":string} for each ID."""


class Alternatives(Record):
    outcome: Text
    recipient: Text


async def alternatives(study, rows):
    extra = await study.batch("alternatives", {i: {"v": r["match"]} for i, r in rows.items()},
                              WRITE, Alternatives, model=WRITER, size=4)
    return {i: item["v"] for i, item in extra.items()}


def testimony(first, second, correct):
    if correct is None:
        verdict = "The surviving records could not establish which account was actually true."
    else:
        which = ("first", "second")[correct]
        verdict = f"The surviving records confirmed the {which} account and disproved the other."
    return f'Two conflicting accounts circulated about what happened later.\n\n“{first}”\n\n“{second}”\n\n{verdict}'


def comparisons(rows, extra, name):
    rng = random.Random("accounts/" + name)
    ids = sorted(rows)
    rng.shuffle(ids)
    tasks = {}
    for n, i in enumerate(ids):
        source, twin = rows[i]["source"], rows[i]["match"]
        reference = source["scene"] + "\n\n" + source["ending"]
        tasks[i] = {}
        for v, change in enumerate(CHANGES):
            sides = "AB" if (n+v) % 2 else "BA"
            for j in (0, 1):
                pair = [twin["ending"], extra[i][change]]
                if j:
                    pair.reverse()
                for label, truth in zip(LABELS, (j, 1-j, None)):
                    candidate = twin["scene"] + "\n\n" + testimony(*pair, truth)
                    tasks[i][change, j, label] = dict(sorted(zip(sides, (reference, candidate))))
    return tasks


def score(calls):
    result = {}
    for name in ("codex", "opus"):
        rows = calls[name]
        keys = {(c, j, t) for c in CHANGES for j in (0, 1) for t in LABELS}
        checked(rows, keys, 16)
        matrix = {t: dict(Counter(row[k] for row in rows.values() for k in keys if k[2] == t))
                  for t in LABELS}
        complete = rate(all(row[k] == k[2] for k in keys) for row in rows.values())
        result[name] = {
            "complete": complete, "matrix": matrix,
            "pass": complete["count"] >= 12 and all(matrix[t].get(t, 0) >= 56 for t in LABELS)
                    and matrix["U"].get("D", 0) <= 4,
            "correct": {c: sum(row[k] == k[2] for row in rows.values() for k in keys if k[0] == c)
                        for c in CHANGES},
            "flips": sum(row[c, 0, t] != row[c, 1, t] for row in rows.values() for c in CHANGES for t in LABELS),
            "by_order": [sum(row[k] == k[2] for row in rows.values() for k in keys if k[1] == j)
                         for j in (0, 1)],
        }
    return {**result, "pass": all(r["pass"] for r in result.values())}


async def run(phase):
    inputs = Study(live=False, root=PREVIOUS)
    rows = await endings(inputs)
    study = Study(live=phase != "report", root=ROOT)
    try:
        extra = await alternatives(study, rows)
        if phase == "write":
            return
        calls = {}
        for name in ("codex", "opus"):
            tasks = comparisons(rows, extra, name)
            out = await reader(study, "accounts", name, tasks, COMPARE, Judgment)
            calls[name] = {i: {k: r["call"] for k, r in group.items()} for i, group in out.items()}
        if phase == "report":
            results = {**score(calls), "packets": digest(inputs.manifest | study.manifest)}
            frozen(ROOT / "results.json", results, create=True)
            print(json.dumps(results, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("write", "read", "report"))
    asyncio.run(run(parser.parse_args().phase))
