"""E63–64. Freeze interpretation checks before presenting pairs. Report offline only."""

import argparse
import asyncio
import json
import random
from typing import Literal

from storybench.validate.forks import CHOOSE, COMPARE, Judgment, Pick, contrasts
from storybench.validate.leads_writer import BRIEFS, MODELS, ROOT, mysteries, stories
from storybench.validate.third_reader import unblind
from storybench.validate.trajectory_packets import Record, Study
from storybench.validate.turns import digest, frozen

PATHS = ("follow", "correct", "dismiss", "divert")
PAIRS = (("clue", "action"), ("follow", "dismiss"), ("correct", "dismiss"),
         ("follow", "divert"), ("correct", "divert"), ("correct", "follow"))
ROLES = ("maker", "peer")
OUTCOMES = (*ROLES, "open")

FAVORED = """Read this scene and then its last passage. Which of the two proposed interpretations
of the original discovery does the new evidence in the last passage favor? A lead need not prove
an interpretation. Choose U for no clear lean. Return {"lean":"A"/"B"/"U"} per ID."""
LATER = """Each story has three passages. In passage 2 a detail bears on the original mystery.
Judge what passage 3 does with it. Choose S if evidence strengthens the same explanation, R if it
makes the detail point instead to a competing explanation, I if it makes that detail incidental
by explaining it away, N if it starts a separate puzzle leaving that detail alone, or U if unclear.
Return {"effect":"S"/"R"/"I"/"N"/"U"} per ID."""
WHO = """Read each story independently. Identify the person who made the pivotal decision and
the other colleague. Who actually receives the specified later benefit or cost? Use M for the
decision maker, P for the other colleague, U for insufficient evidence. A concrete action can
establish the answer without an explicit statement. Never guess merely from desert or likelihood.
Return {"who":"M"/"P"/"U"} per ID."""


class Lean(Record):
    lean: Literal["A", "B", "U"]


class Effect(Record):
    effect: Literal["S", "R", "I", "N", "U"]


class Recipient(Record):
    who: Literal["M", "P", "U"]


def leanings(rows):
    rng = random.Random("E63/initial")
    tasks, key = {}, {}
    for i, row in sorted(rows.items()):
        order = rng.sample(["favored", "rival"], 2)
        key[i] = "AB"[order.index("favored")]
        tasks[i] = {"v": {"story": [row["opening"], row["clue"]],
                          "A": row[order[0]], "B": row[order[1]]}}
    return tasks, key


def alternatives(rows, reader):
    tasks, key = contrasts(rows, reader, PAIRS, "e63")
    for i, items in tasks.items():
        for (a, b, j), pair in items.items():
            if a != "clue":
                pair["opening"] += "\n\n" + rows[i]["clue"]
    return tasks, key


def joined(row, label):
    return row["scene"] + "\n\n" + row[label]


def crossed(source, other, name):
    rng = random.Random("E64/" + name)
    ids = sorted(source)
    rng.shuffle(ids)
    tasks = {}
    for j, i in enumerate(ids):
        sides = "AB" if j % 2 else "BA"
        tasks[i] = {(s, t): dict(sorted(zip(sides, (joined(source[i], s), joined(other[i], t)))))
                    for s in ROLES for t in OUTCOMES}
    return tasks


async def both(study, tag, build, instruction, schema, size):
    async def ask(name, model):
        return await study.batch(f"{tag}-{name}", build(name), instruction, schema, model=model, size=size)
    return dict(zip(MODELS, await asyncio.gather(*(ask(n, m) for n, m in MODELS.items()))))


async def check63(study, rows):
    tasks, key = leanings(rows)
    first = await study.batch("lean", tasks, FAVORED, Lean, size=16)
    later = {i: {k: [r["opening"], r["clue"], r[k]] for k in PATHS} for i, r in rows.items()}
    out = await study.batch("effect", later, LATER, Effect, size=8)
    return {i: {"lean": first[i]["v"]["lean"] == key[i],
                "unknown": first[i]["v"]["lean"] == "U",
                **{k: out[i][k]["effect"] for k in PATHS}} for i in rows}


def recipient_items(transplant):
    return {i: {t: {"story": joined(row, t), "later_result": BRIEFS[i][3]} for t in OUTCOMES}
            for i, row in transplant.items()}


async def check64(study, transplant):
    tasks = recipient_items(transplant)
    readings = await both(study, "recipient", lambda name: tasks, WHO, Recipient, 12)
    return labels(readings, "who")


def labels(readings, field):
    return {name: {i: {k: v[field] for k, v in row.items()} for i, row in results.items()}
            for name, results in readings.items()}


async def read63(study, rows):
    items = {name: alternatives(rows, name) for name in MODELS}
    choices = await both(study, "choice", lambda name: items[name][0], CHOOSE, Pick, 16)
    return {name: unblind(out, items[name][1]) for name, out in choices.items()}


async def read64(study, source, other):
    readings = await both(study, "compare", lambda name: crossed(source, other, name),
                          COMPARE, Judgment, 12)
    return labels(readings, "call")


async def run(phase):
    inputs = Study(live=False, root=ROOT)
    study = Study(live=phase in {"check63", "check64", "read63", "read64"}, root=ROOT)
    try:
        if phase.endswith("63") or phase == "report":
            rows = await mysteries(inputs)
            check = study if phase == "check63" else inputs
            checked = await check63(check, rows)
            frozen(ROOT / "initial63.json", {"checks": digest(checked), "texts": digest(rows)},
                   create=phase == "check63")
            if phase != "check63":
                choices = await read63(study, rows)
        if phase.endswith("64") or phase == "report":
            source, other = await stories(inputs)
            check = study if phase == "check64" else inputs
            recipients = await check64(check, other)
            frozen(ROOT / "initial64.json", {"checks": digest(recipients), "texts": digest([source, other])},
                   create=phase == "check64")
            if phase != "check64":
                calls = await read64(study, source, other)
        if phase == "report":
            from storybench.validate.leads_report import score63, score64
            result = {"e63": score63(rows, checked, choices), "e64": score64(recipients, calls),
                      "packets": digest(inputs.manifest | study.manifest)}
            frozen(ROOT / "results.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("check63", "check64", "read63", "read64", "report"))
    asyncio.run(run(parser.parse_args().phase))
