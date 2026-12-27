"""E67. Reverse which person has authority, keeping every word and both alternatives."""

import argparse
import asyncio
import json
import random
import re
from collections import Counter
from itertools import product
from typing import Literal

from pydantic import model_validator

from storybench.config import DATA
from storybench.validate.forks import CHOOSE, Pick
from storybench.validate.leads import both
from storybench.validate.leads_writer import MODELS, authors, write
from storybench.validate.third_reader import unblind
from storybench.validate.trajectory_packets import Record, Study, Text
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "relevance"
SETTINGS = (
    "a butterfly conservatory", "the dressing room of a theater on a ship",
    "a traveling ice rink", "the bakehouse at a seaside monastery",
    "the first return flight from a drifting city", "a company that rents historic cars",
    "a high school robotics fair", "a union of mountain guides",
    "the coat check at a diplomatic reception", "a regional airport in a dust storm",
    "a factory turning sails into coats", "an all-night rehearsal at a dance academy",
    "a film crew at an empty amusement park", "the departure of an archaeological expedition",
    "the kitchen of a newly opened town hall", "the animal ward of a storm shelter",
    "a theater for experimental music", "a ferry terminal on the first day of the thaw",
    "a flooded sports stadium", "a train carrying a greenhouse",
    "an installation on a floating stage", "the premiere of a silent documentary",
    "a hotel for an international science delegation", "the final flight of an airship",
    "a village emergency radio network", "an aquarium about to change owners",
    "a race meeting for solar cars", "a cooperative of book conservators",
    "a language school at a border crossing", "a municipal hall on election night",
    "an opening in the walls of a walled city", "a public trial of an automatic weaving loom",
)
CONTEXTS = tuple(product((0, 1), repeat=2))  # key person's index, position of pivotal sentence
OPEN = """Write original fiction for each setting. The protagonist has an urgent specific goal
that requires permission or a resource from one of two other adults at the scene. Give these
two people distinct single first names, x and y. Keep them both physically present. It must be
equally plausible for either one to control access. No status or job clues. Both are new to
the protagonist. In the opening (90–120 words) show one intriguing, independent mystery about
each of the two adults involving the person's private behavior or past. No evidence as to
which one has authority. The main practical goal is distinct from either personal mystery.
Write two alternative vivid next passages px and py, 35–43 words each, same voice and intensity.
px gives a concrete clue about x's puzzle, py about y's. Neither settles it. Name that person
in each passage. No mention of the other adult, no reference to their jobs, authority or the
protagonist's practical task. Both passages need to stand alone after either role assignment.
No labels in the fiction. Return five strings opening, x, y, px, py per ID."""
ROLES = """Read the opening. Supply exactly two independent, grammatical English sentences to go
immediately after it. One gives one of the two named people sole authority or practical control
over the protagonist's urgent concrete goal. The other gives the remaining person a vividly
specific but peripheral task completely unrelated to that goal. Keep both in the scene.
Each sentence must start with the literal placeholder NAME followed by a space, once only.
Use NO other names or pronouns, including possessive pronouns. Neither sentence should refer
to the other. The sentences must work in either order with either name substituted. No new
evidence for the personal puzzles. Aim for 12–18 words each. Return two strings central and
peripheral per ID."""
WHO = """Read the scene. Who has the authority or resource that most directly controls whether
the protagonist can achieve the stated practical goal? Choose from A and B, or U if unclear.
Return {"person":"A"/"B"/"U"} per ID."""
ABOUT = """Read the opening and the new passage. About which person's private mystery does the
new passage give evidence? Choose from A and B, or U if unclear. Return {"person":"A"/"B"/"U"} per ID."""


class Scene(Record):
    opening: Text
    x: Text
    y: Text
    px: Text
    py: Text

    @model_validator(mode="before")
    @classmethod
    def expand_named_passages(cls, v):
        # A compact response used x and y for the prose itself. The first
        # named person in each passage is the focus. Keep every word intact.
        if (not isinstance(v, dict) or set(v) != {"opening", "x", "y"}
                or not all(isinstance(s, str) for s in v.values())):
            return v
        out = {"opening": v["opening"]}
        for k, other in ("xy", "yx"):
            passage = v[k]
            names = [n for n in re.findall(r"\b[A-Z][a-z]+\b", passage)
                     if n not in {"The", "An", "Under", "His", "Her", "She", "He", "In", "On", "At", "It"}
                     and n in v["opening"].split() and not has(v[other], n)]
            if len(passage.split()) < 15 or not names:
                return v
            out[k], out["p"+k] = names[0], passage
        return out

    @model_validator(mode="after")
    def check_names(self):
        if self.x.casefold() == self.y.casefold() or any(
                not has(self.opening, n) or not has(t, n) or has(t, other)
                for n, other, t in ((self.x, self.y, self.px), (self.y, self.x, self.py))):
            raise ValueError("Expected two distinct characters, each with a separate continuation")
        return self


def has(text, name):
    return bool(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I))


class Roles(Record):
    central: Text
    peripheral: Text

    @model_validator(mode="after")
    def slots(self):
        for text in (self.central, self.peripheral):
            if not text.startswith("NAME ") or text.count("NAME") != 1:
                raise ValueError("Expected a single initial name slot")
        return self


class Person(Record):
    person: Literal["A", "B", "U"]

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, v):
        return {"person": v} if isinstance(v, str) else v


def writers():
    return authors("e67/opening", len(SETTINGS))


async def scenes(study):
    who = writers()
    rows = await write(study, "scene", dict(enumerate(SETTINGS)), who, OPEN, Scene, size=4)
    inputs = {i: {k: r[k] for k in ("opening", "x", "y")} for i, r in rows.items()}
    roles = await write(study, "role", inputs, who, ROLES, Roles, other=True, size=8)
    return {i: r | roles[i] for i, r in rows.items()}


def contexts(row):
    names = (row["x"], row["y"])
    if any(has(row[k], name) for name in names for k in ("central", "peripheral")):
        raise ValueError("A role sentence refers to an actual character name")
    result = {}
    for which, position in CONTEXTS:
        lines = [row["central"].replace("NAME", names[which]),
                 row["peripheral"].replace("NAME", names[1-which])]
        if position:
            lines.reverse()
        result[which, position] = row["opening"] + "\n\n" + " ".join(lines)
    if any(Counter(x.split()) != Counter(result[0, 0].split()) for x in result.values()):
        raise ValueError("Context changes must preserve the word multiset")
    return result


def check_items(rows, about):
    rng = random.Random("e67/check/" + str(about))
    tasks, key = {}, {}
    for i, r in sorted(rows.items()):
        tasks[i], key[i] = {}, {}
        items = {(j, 0): [r["opening"], r[k]] for j, k in enumerate(("px", "py"))} if about else contexts(r)
        for k, text in items.items():
            order = rng.sample(["x", "y"], 2)
            tasks[i][k] = {"story": text, "A": r[order[0]], "B": r[order[1]]}
            key[i][k] = "AB"[order.index("xy"[k[0]])]
    return tasks, key


async def checks(study, rows):
    result = {}
    for tag, about, question in [("power", False, WHO), ("about", True, ABOUT)]:
        tasks, key = check_items(rows, about)
        out = await study.batch(tag, tasks, question, Person, size=16)
        result[tag] = {i: sum(v["person"] == key[i][k] for k, v in r.items()) for i, r in out.items()}
    return result


def choices(rows, name):
    rng = random.Random("e67/choices/" + name)
    tasks, key = {}, {}
    for i, r in sorted(rows.items()):
        tasks[i], key[i] = {}, {}
        for k, context in contexts(r).items():
            order = rng.sample(["px", "py"], 2)
            for j in range(2):
                key[i][*k, j] = dict(zip("AB", order))
                tasks[i][*k, j] = {"opening": context, "A": r[order[0]], "B": r[order[1]]}
                order.reverse()
    return tasks, key


async def read(study, rows):
    jobs = {name: choices(rows, name) for name in MODELS}
    answers = await both(study, "choose", lambda n: jobs[n][0], CHOOSE, Pick, 16)
    return {name: unblind(data, jobs[name][1]) for name, data in answers.items()}


async def run(phase):
    original = Study(live=False, root=ROOT)
    study = Study(live=phase != "report", root=ROOT)
    try:
        build = study if phase == "prepare" else original
        rows = await scenes(build)
        tests = await checks(build, rows)
        frozen(ROOT / "before.json", {"stories": digest(rows), "checks": digest(tests)},
               create=phase == "prepare")
        if phase != "prepare":
            decisions = await read(study, rows)
            if phase == "report":
                from storybench.validate.relevance_report import score
                out = {**score(rows, tests, decisions), "packets": digest(original.manifest | study.manifest)}
                frozen(ROOT / "results.json", out, create=True)
                print(json.dumps(out, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "read", "report"))
    asyncio.run(run(parser.parse_args().phase))
