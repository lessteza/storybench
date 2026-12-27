"""E55/E54 private writer sets. No calls on replay."""

import asyncio

from storybench.config import DATA
from storybench.validate.trajectory_packets import Record, Study, Text, WRITER

ROOT = DATA / "validation" / "routes"
SETTINGS = (
    "an outdoor film screening", "a seed exchange", "a winter rescue drill", "a pottery sale",
    "a bakery on a port island", "a county spelling contest", "an eclipse expedition",
    "a homecoming ceremony", "a student robotics final", "a coral nursery", "a rooftop concert",
    "a sailmaker at a regatta", "an archive closing for renovation", "a town lantern parade",
    "a wildlife census", "an observatory on a moon",
)
BRIEFS = (
    "a first shift on a tugboat", "an unexpected inheritance of costumes", "a shepherd and a wall",
    "an ice sculptor at a wedding", "a gamekeeper's last week", "the map in a station cafe",
    "a noisy rooftop rehearsal", "two neighbors and a storm drain", "a market stall on a comet",
    "a traffic diversion during a pageant", "a translator in a recording booth", "the cook at a dig",
    "a village post office and a locked trunk", "an old amateur football team", "a seaside darkroom",
    "a laundrette hired for a film",
)


class Scenario(Record):
    opening: Text
    goal: Text
    failed: Text
    in_time: Text
    too_late: Text
    confirmed: Text
    speculative: Text
    retry: Text
    exhausted: Text


class Plots(Record):
    source: list[Text]
    retelling: list[Text]
    later: list[Text]
    bearer: list[Text]


def check_plots(item, group):
    if any(len(text) != 4 for text in group.values()):
        raise ValueError("Expected four paragraphs per story")


ROUTES = """Write original short fiction in English for each setting. Return an object of strings
for each ID. We will assemble parallel readings as opening + failed + one time line + one option.
opening: 50–75 words. A sympathetic protagonist wants ONE concrete result before a specific hard
deadline. Make it clear why it matters and why a late result cannot count. No explicit question.
goal: one positive yes/no question asking whether the protagonist achieves the result in time.
failed: 25–40 words. A first attempt decisively fails. Do not settle the goal, time or alternatives.
in_time: one natural sentence placing us after the failure with ample time to use any option below.
too_late: parallel time sentence where the hard deadline has just passed. The goal is still unmet.
confirmed: 20–35 words. A different viable method is definitely available right now with everything
needed to use it. Stop before the decision or achievement. Leave actual success open.
speculative: parallel alternative. The SAME different method could still work, but a necessary
person or resource might not be available. Make it a genuine long shot, not impossible.
retry: parallel alternative. Another attempt by the original method is definitely available now.
exhausted: parallel alternative. No other possible way and no retry remain, despite remaining time.
Confirmed and speculative MUST each make factual sense immediately after EITHER time sentence.
Use present facts independent of the clock, don't repeat the time in the options or imply the
deadline can be waived. No second goal. Natural scenes with no labels or meta-commentary."""

PLOTS = """Write four original, equally convincing short stories in English for each brief.
Return one object with keys source, retelling, later, bearer. Each value is an array of FOUR
substantial paragraphs, 135–200 words per story. Use concrete prose. No titles, labels or commentary.
Source follows the brief. Include several choices, ONE pivotal decision with a clear motive,
a concrete immediate effect and a distinct, substantial long-term gain or loss. Make clear
which role pays the cost or receives the benefit. Show the long-term result in the last paragraph.
All three other stories disguise the source using different names, settings, props and language.
Retelling preserves the functional decision, motive, immediate effect, lasting result and who
bears it. Later changes ONLY the long-term result, preserving the affected role and everything
else functionally. Bearer changes ONLY which role bears the long-term cost or benefit, keeping
the type of consequence. Use plausible, visible consequences, no new side costs. Give the four
endings similar attention. Do not refer to other versions or explain the changes."""


async def situations(study: Study):
    routes = await study.batch("situations", {i: {"story": x} for i, x in enumerate(SETTINGS)},
                               ROUTES, Scenario, size=2, model=WRITER)
    return {i: row["story"] for i, row in routes.items()}


async def stories(study: Study):
    plots = await study.batch("plots", {i: {"story": x} for i, x in enumerate(BRIEFS)},
                              PLOTS, Plots, size=1, model=WRITER, validate=check_plots)
    return {i: row["story"] for i, row in plots.items()}


async def generate():
    study = Study(live=True, root=ROOT)
    try:
        await situations(study)
        await stories(study)
        print(study.manifest)
    finally:
        await study.close()


if __name__ == "__main__":
    asyncio.run(generate())
