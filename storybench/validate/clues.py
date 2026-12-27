"""E60. Hold the surprising fact fixed. Separate a clue from a delay."""

import argparse
import asyncio
import json
from collections import Counter
from statistics import fmean
from typing import Literal

from storybench.config import DATA
from storybench.validate.forks import preferences
from storybench.validate.forks_report import checked, comparison, preference_gate
from storybench.validate.forks_writer import ROOT as PREVIOUS, forks
from storybench.validate.trajectory_packets import WRITER, Record, Study, Text
from storybench.validate.trajectory_report import rate
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "clues"
ARMS = ("clue", "answer", "pause")
PAIRS = (("clue", "answer"), ("pause", "answer"), ("clue", "pause"))
WRITE = """Each opening and next passage raises a specific puzzle about a character. Supply THREE
alternative continuations, each picking up exactly there. Write fresh fiction, no titles, no labels,
no literal questions or explanations of structure. Each in the same voice, polished, vivid, tense,
concrete and between 30 and 38 words. Match the three lengths as closely as possible. All must
leave the original goal open and both ways to achieve it viable. No new mystery or plot twist.
clue: give evidence narrowing the explanation for the specific puzzle, still genuinely unresolved.
answer: supply a surprising but fully satisfying and clear explanation for that very puzzle now.
pause: carry on with the urgent action in the setting, leaving the puzzle just as it was,
with no new evidence about it. Give this as much care and drama as the others.
Return {"clue":string,"answer":string,"pause":string} per ID. No links or contact details."""
INSPECT = """Read the opening through the surprising fact about a character. Read the next passage.
Does this passage settle the character puzzle with an explanation (answered), supply evidence that
narrows the possibilities but leaves it open (advanced), or give no real new evidence (unchanged)?
Also count how many of the original two ways of achieving the main goal are still live at the end.
Return {"puzzle":"answered"/"advanced"/"unchanged","routes_left":0/1/2} per ID."""
LABEL = {"clue": "advanced", "answer": "answered", "pause": "unchanged"}


class Continuations(Record):
    clue: Text
    answer: Text
    pause: Text


class Inspection(Record):
    puzzle: Literal["answered", "advanced", "unchanged"]
    routes_left: Literal[0, 1, 2]


async def materials(study, rows):
    brief = {i: {"v": row["opening"] + "\n\n" + row["question"]} for i, row in rows.items()}
    extra = await study.batch("continuations", brief, WRITE, Continuations, size=4, model=WRITER)
    return {i: {"opening": brief[i]["v"], **out["v"]} for i, out in extra.items()}


def score(cases, checks, choices):
    checked(cases, {"opening", *ARMS}, 32)
    checked(checks, set(ARMS), 32)
    if set(choices) != {"codex", "opus"}:
        raise ValueError("Missing E60 reader")
    for picks in choices.values():
        checked(picks, {(a, b, j) for a, b in PAIRS for j in range(2)}, 32)
    lengths = [{k: len(row[k].split()) for k in ARMS} for row in cases.values()]
    tests = {
        "labels": rate(all(r[k]["puzzle"] == LABEL[k] for k in ARMS) for r in checks.values()),
        "routes": rate(all(r[k]["routes_left"] == 2 for k in ARMS) for r in checks.values()),
        "length": rate(max(row.values()) * 4 <= min(row.values()) * 5 for row in lengths),
    }
    arms = {k: {"mean_words": fmean(r[k] for r in lengths),
                "labels": dict(Counter(r[k]["puzzle"] for r in checks.values())),
                "two_live": sum(r[k]["routes_left"] == 2 for r in checks.values())} for k in ARMS}
    scores = {a + "_" + b: comparison(cases, choices, a, b, PAIRS, "e60") for a, b in PAIRS}
    passed = all(v["count"] >= 24 for v in tests.values()) and preference_gate(scores["clue_answer"])
    return {**scores, "checks": tests, "arms": arms, "pass": passed}


async def run(phase):
    inputs = Study(live=False, root=PREVIOUS)
    rows = dict(sorted((await forks(inputs, "opus") | await forks(inputs, "hydrogen")).items()))
    study = Study(live=phase != "report", root=ROOT)
    try:
        cases = await materials(study, rows)
        tasks = {i: {k: {"opening": row["opening"], "passage": row[k]} for k in ARMS}
                 for i, row in cases.items()}
        checks = await study.batch("checks", tasks, INSPECT, Inspection, size=16)
        if phase == "checks":
            return
        choices = {k: await preferences(study, cases, k, PAIRS, "e60") for k in ("codex", "opus")}
        if phase == "report":
            out = {**score(cases, checks, choices), "packets": digest(inputs.manifest | study.manifest)}
            frozen(ROOT / "results.json", out, create=True)
            print(json.dumps(out, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("checks", "read", "report"))
    asyncio.run(run(parser.parse_args().phase))
