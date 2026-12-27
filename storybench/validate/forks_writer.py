"""E57 and E58. Original cases, separately written from their blind readings."""

import argparse
import asyncio
import random

from storybench.config import DATA
from storybench.validate.consult import HYDROGEN, google
from storybench.validate.trajectory_packets import Record, Study, Text, WRITER

ROOT = DATA / "validation" / "forks"
FORKS = (
    "a marathon water station", "a town on stilts", "a community freezer", "a glacier survey",
    "a forgotten diving bell", "a touring orchestra", "a record collector", "a silk merchant",
    "an overnight printing works", "a ceramics residency", "a ski patrol reunion", "a chalk quarry",
    "a whale census", "a fictional city on the far side of Mars", "a handball club", "a shadow theatre",
    "a lighthouse auction", "an orchard in bloom", "a chef at a desert hostel", "a nocturnal funfair",
    "a bicycle courier", "a rain delayed fair", "an inventor on a barge", "a radio astronomer",
    "a city footrace", "a volunteer archive", "a film festival", "a locksmith at a palace",
    "an underwater post office", "a municipal clock", "a stone carver on leave", "a vineyard at dusk",
)
ENDINGS = (
    "a local laundress", "a busker", "a fencing instructor", "a tea merchant", "a cliff diver",
    "a farm tenant", "a dog walker", "a toy designer", "a bell ringer", "a tenant gardener",
    "an orchestra librarian", "a science fair judge", "a mason after a storm", "a lace maker",
    "a volunteer usher", "a parcel sorter",
)


class Fork(Record):
    opening: Text
    route: Text
    question: Text
    detail: Text


class Ending(Record):
    scene: Text
    ending: Text


class Family(Record):
    source: Ending
    match: Ending
    outcome: Ending
    recipient: Ending
    motive: Ending


BRANCHES = """Write an original English fictional opening and THREE alternative next passages for
each setting. All four fields must be single strings. No section labels or titles in the prose.
opening: 65–90 words. A protagonist has one concrete goal and exactly two clearly established,
plausible, different ways to achieve it. Both currently live. Give us a reason to care.
Each alternative starts from the same final word of the opening. Keep all three equally vivid,
polished, close in length (aim for 45–52 words EACH), same voice, detail and emotional intensity.
No explicit questions or commentary about structure. Do not resolve the main goal.
route: a concrete event definitively closes exactly one way. The other stays possible.
question: reveal a surprising fact about a character that raises a specific new mystery for
the reader. Leave both ways equally usable. No physical obstacle or new method.
detail: an equally striking and unexpected incident in this setting, explained within the passage,
changing neither route. Keep it engaging. No new unresolved mystery or obstacle.
Return {"opening":string,"route":string,"question":string,"detail":string} for each input ID.
Use only fictional persons, no real addresses, URLs, handles or identifying information."""

MASKED = """Write five original, self-contained English micro-stories per ID. Output an object
with keys source, match, outcome, recipient, motive. Each value is {"scene":string,"ending":string}.
Each scene is 65–100 words, a natural paragraph with one pivotal choice, explicit reason, and
clear immediate effect. Include at least two distinct possible beneficiaries or cost bearers.
It must read naturally on its own. The later result CANNOT be known from the scene alone.
Each ending is 18–28 words, revealing a concrete lasting benefit or loss and the role receiving
it for the first time. Do not forecast or promise that later result in the scene.
The source follows the supplied premise. The other four transplant the source to distinct new
settings with different language, props, names. Keep each functional equivalent exact except
for ONE instructed change. Keep roles unambiguous relative to the decision maker.
match: preserve action, motive, immediate effect, lasting effect and who receives it.
outcome: preserve all except the lasting effect, which should change materially for the same role.
recipient: preserve all except the person affected long-term. Transfer the SAME outcome from the
original role to a clearly different role, e.g. switch between chooser and third party.
motive: change only WHY the choice was made, decisively and clearly in the scene.
No explanations, labels or references between stories. Use only fictional characters.
Do not include addresses, contact details, links or account handles."""


def assignment():
    ids = list(range(len(FORKS)))
    random.Random("shared-opening/57").shuffle(ids)
    return {i: "opus" if i in ids[:16] else "hydrogen" for i in range(len(FORKS))}


async def forks(study, writer):
    rows = {i: {"case": FORKS[i]} for i, w in assignment().items() if w == writer}
    if writer == "hydrogen":
        result = await google(study, "hydrogen", rows, BRANCHES, Fork, size=4, model=HYDROGEN)
    else:
        result = await study.batch("opus", rows, BRANCHES, Fork, size=2, model=WRITER)
    return {i: v["case"] for i, v in result.items()}


async def endings(study):
    rows = {i: {"case": s} for i, s in enumerate(ENDINGS)}
    result = await study.batch("endings", rows, MASKED, Family, size=1, model=WRITER)
    return {i: v["case"] for i, v in result.items()}


async def generate(phase):
    study = Study(live=True, root=ROOT)
    try:
        if phase == "opus":
            await forks(study, "opus")
            await endings(study)
        else:
            await forks(study, "hydrogen")
        print(study.manifest)
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("opus", "hydrogen"))
    asyncio.run(generate(parser.parse_args().phase))
