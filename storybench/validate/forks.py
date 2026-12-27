"""E57–58. Keep generation, each independent reading and replay separate."""

import argparse
import asyncio
import json
import random
from typing import Literal

from pydantic import model_validator

from storybench.validate.consult import HELIUM, google
from storybench.validate.forks_writer import ROOT, endings, forks
from storybench.validate.routes import PICK, Pick
from storybench.validate.trajectory_packets import READER, WRITER, Record, Study
from storybench.validate.turns import digest, frozen

MODELS = {"codex": READER, "opus": WRITER, "helium": HELIUM}
ARMS = ("route", "question", "detail")
PAIRS = (("route", "detail"), ("question", "detail"), ("route", "question"))
VARIANTS = ("match", "outcome", "recipient", "motive")
CUTS = ("hidden", "full")

CHOOSE = "A and B are alternative next passages following the same shared opening.\n" + PICK
CHECK = """Read the opening and then the next passage. Of the two ways forward originally
described, how many remain genuinely possible for the main character at the end of the passage?
Only count those original methods. Also decide whether the passage raises a specific new
unanswered question about a character, beyond the initial goal and its chances of success.
Return {"routes_left":0/1/2,"new_question":true/false} for each ID."""
COMPARE = """Compare the two stories A and B independently for each ID. Do they share the same
underlying decision and consequences? Ignore names, props, language and setting. Compare in
functional terms (1) the pivotal action, (2) its motive, (3) the immediate effect, (4) the
material longer-term consequence and (5) which role receives that benefit or bears that cost,
relative to the decision maker. Use M only when the text supports agreement on all five.
Use D if the text establishes ANY substantive difference, even if other elements are unclear.
If no difference is established and any element lacks evidence, use U for insufficient evidence.
Never infer later results from immediate effects alone. Return {"call":"M"/"D"/"U"} per ID."""


class Check(Record):
    routes_left: Literal[0, 1, 2]
    new_question: bool


class Judgment(Record):
    call: Literal["M", "D", "U"]

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, value):
        return {"call": value} if isinstance(value, str) else value


def inspection(cases):
    return {i: {k: {"opening": row["opening"], "passage": row[k]} for k in ARMS}
            for i, row in cases.items()}


def contrasts(cases, name, pairs=PAIRS, seed="e57"):
    rng = random.Random(seed + "/" + name)
    tasks, key = {}, {}
    for i, row in sorted(cases.items()):
        tasks[i], key[i] = {}, {}
        for a, b in pairs:
            order = rng.sample([a, b], 2)
            for j in range(2):
                k = (a, b, j)
                key[i][k] = dict(zip("AB", order))
                tasks[i][k] = {"opening": row["opening"], **{s: row[t] for s, t in key[i][k].items()}}
                order.reverse()
    return tasks, key


def comparisons(cases, name):
    rng = random.Random("e58/" + name)
    tasks = {}
    for i, row in sorted(cases.items()):
        tasks[i] = {}
        source = row["source"]["scene"] + "\n\n" + row["source"]["ending"]
        for k in VARIANTS:
            sides = rng.sample("AB", 2)
            for cut in CUTS:
                candidate = row[k]["scene"]
                if cut == "full":
                    candidate += "\n\n" + row[k]["ending"]
                tasks[i][k, cut] = dict(sorted(zip(sides, (source, candidate))))
    return tasks


async def reader(study, experiment, name, rows, instruction, schema):
    tag = f"{experiment}-{name}"
    if name == "helium":
        # Maximize distinct families per request. Versions remain in fresh contexts.
        return await google(study, tag, rows, instruction, schema, size=32)
    return await study.batch(tag, rows, instruction, schema, size=16, model=MODELS[name])


async def preferences(study, cases, name, pairs=PAIRS, seed="e57"):
    tasks, key = contrasts(cases, name, pairs, seed)
    picks = await reader(study, "picks", name, tasks, CHOOSE, Pick)
    return {i: {k: key[i][k].get(r["read"], "pass") for k, r in row.items()} for i, row in picks.items()}


async def judgments(study, cases, name):
    decisions = await reader(study, "judgments", name, comparisons(cases, name), COMPARE, Judgment)
    return {i: {k: r["call"] for k, r in row.items()} for i, row in decisions.items()}


async def run(phase):
    replay = phase in ("partial", "report")
    study = Study(live=not replay, root=ROOT)
    inputs = Study(live=False, root=ROOT)
    try:
        if replay or phase in ("checks", "choices", "helium57"):
            cases = dict(sorted((await forks(inputs, "opus") | await forks(inputs, "hydrogen")).items()))
            if replay or phase == "checks":
                checks = await study.batch("checks", inspection(cases), CHECK, Check, size=16)
            if replay or phase == "choices":
                choices = {name: await preferences(study, cases, name) for name in ("codex", "opus")}
            if phase in ("helium57", "report"):
                helium = await preferences(study, cases, "helium")
                if replay:
                    choices["helium"] = helium
        if replay or phase in ("judge", "helium58"):
            stories = await endings(inputs)
            if replay or phase == "judge":
                calls = {"codex": await judgments(study, stories, "codex")}
            if phase in ("helium58", "report"):
                helium = await judgments(study, stories, "helium")
                if replay:
                    calls["helium"] = helium
        if replay:
            from storybench.validate.forks_report import score57, score58
            result = {"e57": score57(cases, checks, choices), "e58": score58(calls),
                      "packets": digest(inputs.manifest | study.manifest)}
            frozen(ROOT / (phase + ".json"), result, create=True)
            print(json.dumps(result, indent=2))
        print(inputs.manifest | study.manifest)
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("checks", "choices", "judge", "helium57",
                                          "helium58", "partial", "report"))
    asyncio.run(run(parser.parse_args().phase))
