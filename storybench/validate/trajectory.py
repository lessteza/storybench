"""Blind reading and local replay of E51–53. See research/plan-2026-12-27f.md."""

from __future__ import annotations

import argparse
import asyncio
import random
from typing import Annotated, Literal

from pydantic import Field

from storybench.validate import trajectory_votes as votes
from storybench.validate.trajectory_packets import Record, Study, Text, write
from storybench.validate.turns import digest, frozen

Percent = Annotated[int, Field(ge=0, le=100)]
State = Literal["Y", "N", "O"]


class Card(Record):
    pivot: int = Field(ge=0)
    choice: Text
    motive: Text
    consequence: Text


class Comparison(Record):
    choice: bool
    motive: bool
    consequence: bool


class Opening(Record):
    goal: Text
    hurdle: Text
    desire: Percent
    p_goal: Percent
    p_hurdle: Percent


class Progress(Record):
    p_goal: Percent
    p_hurdle: Percent
    goal_state: State
    hurdle_state: State
    cause: int = Field(ge=0)


class Alignment(Record):
    goal: bool
    hurdle: bool


CARD = """Read each story independently. Which ONE decision by a character most shapes the outcome?
Return {"pivot":1-based number of the passage containing the decision,"choice":what the person
chooses to do,"motive":why,"consequence":the actual resulting change}. Give each string in at most
15 words in functional terms without names, setting, metaphor or commentary. Keep concrete stakes.
Use 0 if no identifiable decision. Use "unknown" for any missing element."""
COMPARE = """Do these two anonymous accounts of central decisions describe the same plot mechanism?
Independently compare the functional act chosen, the reason for it and the change that actually
results. Roles, settings and props may be completely different. Allow genuine analogies, but sharing
a broad theme or mood is insufficient. Missing or unknown elements do not match. Return
{"choice":boolean,"motive":boolean,"consequence":boolean} per pair. Judge each element on its own."""
OPEN = """Read each opening as a first-time fiction reader. Identify the central outcome you want
for the protagonist and a distinct immediate hurdle along the way. Phrase both as concise yes/no
questions where yes means success. Use the best supported reading even when ambiguous.
Return {"goal":question,"hurdle":question,"desire":how strongly you as reader want the goal,
"p_goal":chance of goal success,"p_hurdle":chance of clearing the hurdle}. Use integers 0 to 100.
Separate what you want from what you expect. Use only the opening."""
PROGRESS = """Read each story so far in the given order. Answer the two fixed questions.
For each, give a probability that the answer is or will be yes (integer 0 to 100) and a state:
Y for established yes, N for established no, O if still open. Use 100 for Y and 0 for N.
Is the event in the LAST passage earned by a specific earlier action, constraint or preparation?
Cite the SINGLE earlier passage number (1-based) most directly enabling it, or 0 if unsupported.
A mere character, setting or stated wish is insufficient. A coincidence or an out-of-sequence
explanation cannot earn it. Return {"p_goal":integer,"p_hurdle":integer,"goal_state":"Y"/"N"/"O",
"hurdle_state":"Y"/"N"/"O","cause":integer}. Never assume a later ending."""
ALIGN = """Given only the opening and two sets of questions, compare goal to goal and hurdle to
hurdle. True only when they ask for the same substantive outcome and have the same yes polarity.
Accept paraphrases. If a reasonable continuation could give different answers, mark false even
when both readings are plausible. Return {"goal":boolean,"hurdle":boolean}."""


def check_card(item, record):
    if record["pivot"] > len(item):
        raise ValueError("Missing passage")


def check_position(item, record):
    if record["cause"] >= len(item["passages"]):
        raise ValueError("Cause must precede the last passage")


def comparisons(cards, *, public):
    rng = random.Random("trajectory/pairs")
    rows = {}
    for i, family in sorted(cards.items()):
        if public:
            pairs = {a+b: (family[a], family[b]) for a in "ab" for b in "cd"}
        else:
            pairs = {k: (family["source"], family[k]) for k in ("match", "foil", "independent")}
            pairs["other"] = (family["source"], cards[(i+1) % len(cards)]["independent"])
        rows[i] = {}
        for key, pair in pairs.items():
            parts = [{k: v for k, v in card.items() if k != "pivot"} for card in pair]
            rng.shuffle(parts)
            rows[i][key] = parts
    return rows


async def plot_readings(study, stories, *, public):
    prefix = "public" if public else "long"
    cards = await study.batch(prefix + "_cards", stories, CARD, Card, size=8, validate=check_card)
    rows = comparisons(cards, public=public)
    if public:
        pairs = await study.batch("public_pairs", rows, COMPARE, Comparison, size=16)
    else:
        pairs = {}
        # The different-brief control borrows the next family's independent response.
        # Even and odd sources must therefore be in separate contexts.
        for bit in (0, 1):
            group = {i: row for i, row in rows.items() if i % 2 == bit}
            pairs.update(await study.batch(f"long_pairs_{bit}", group, COMPARE, Comparison))
    return cards, pairs


def branches(story):
    base = [story[k] for k in ("opening", "preparation", "action", "success", "ending")]
    rev = [base[0], *base[3:0:-1], base[4]]
    variants = {f"{k}{j}": seq[:j] for k, seq in (("s", base), ("r", rev)) for j in range(2, 6)}
    variants.update({k: base[:3] + [story[k]] for k in ("failure", "surprise", "luck")})
    return variants


def questions(row):
    return {k: row[k] for k in ("goal", "hurdle")}


async def path_readings(study, stories, *, public):
    start = "public" if public else "goal"
    if public:
        openings = {i: {k: s[0] for k, s in row.items()} for i, row in stories.items()}
    else:
        openings = {i: {"s": row["opening"]} for i, row in stories.items()}
    initial = await study.batch(start + "_opening", openings, OPEN, Opening, size=12)
    rows = {}
    for i, row in stories.items():
        if public:
            versions = {f"{k}{j}": seq[:j] for k, seq in row.items() for j in range(2, 6)}
        else:
            versions = branches(row)
        rows[i] = {k: {"passages": text, **questions(initial[i][k[0] if public else "s"])}
                   for k, text in versions.items()}
    readings = await study.batch(start + "_progress", rows, PROGRESS, Progress, size=16,
                                 validate=check_position)
    if public:
        return initial, readings
    rng = random.Random("trajectory/align")
    alignment = {}
    for i, row in stories.items():
        both = [questions(row), questions(initial[i]["s"])]
        rng.shuffle(both)
        alignment[i] = {"s": {"opening": row["opening"], "questions": both}}
    aligned = await study.batch("goal_alignment", alignment, ALIGN, Alignment)
    return initial, readings, aligned


async def synthetic(study):
    plots, paths = await write(study)
    stories = {i: {k: v["paragraphs"] for k, v in row.items()} for i, row in plots.items()}
    cards, pairs = await plot_readings(study, stories, public=False)
    initial, readings, aligned = await path_readings(study, paths, public=False)
    return plots, cards, pairs, initial, readings, aligned


async def public_readings(study, panel):
    stories = {i: {k: votes.segments(s) for k, s in p["texts"].items()} for i, p in panel.items()}
    candidates = {i: {k: row[k] for k in "ab"} for i, row in stories.items()}
    cards, pairs = await plot_readings(study, stories, public=True)
    initial, readings = await path_readings(study, candidates, public=True)
    return cards, pairs, initial, readings


async def run(phase):
    study = Study(live=phase in ("synthetic", "public"))
    try:
        if phase != "public":
            data = await synthetic(study)
        if phase != "synthetic":
            panel = votes.sample()
            public = await public_readings(study, panel)
            frozen(study.root / "blind.json", {"sample": digest(panel), "readings": digest(public)},
                   create=study.live)
        if phase == "report":
            from storybench.validate.trajectory_report import report
            report(study, data, public, panel)
        else:
            print(study.manifest)
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("synthetic", "public", "report"))
    asyncio.run(run(parser.parse_args().phase))
