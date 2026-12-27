"""E63–64. Cross the two writer families without sharing either writer's answer key."""

import argparse
import asyncio
import random

from storybench.config import DATA
from storybench.validate.trajectory_packets import READER, WRITER, Record, Study, Text

ROOT = DATA / "validation" / "leads"
MODELS = {"opus": WRITER, "codex": READER}
SETTINGS = (
    "a beach where the sea has gone out for good", "a six-person canoe crew",
    "a family that repairs weather balloons", "the last toll collector on a causeway",
    "a market for retired racing pigeons", "an elevator in a mountain hotel",
    "a seamstress packing up a costume department", "a midnight count of nesting turtles",
    "a student replacing a cathedral organist", "a ceramics class on a prison island",
    "a preserved summer camp", "a seed bank opening after a flood",
    "a clinic for damaged musical instruments", "a traveling chess exhibition",
    "a coral nursery under a pier", "a child-free hour at a public pool",
    "the final night at an amusement arcade", "a cooperative of sign painters",
    "an optician in a town without mirrors", "an interpreter at a polar summit",
    "a bicycle race through an airport", "a community of retired stage magicians",
    "a tiny ferry for one passenger", "two sisters cataloguing shipwrecks",
    "a wedding photographer in a blackout", "an auction for an extinct language",
    "a forgotten second floor in a bowling alley", "the archives of a cooking show",
    "the doctor at a dance marathon", "a puppet maker's estranged children",
    "a produce exchange on a lunar station", "a bird survey in a drained reservoir",
)

# Equivalent roles and stakes, different settings. Even indices receive gains.
BRIEFS = (
    ("a fish market", "a flower market", "Give up the best pitch to a new trader out of gratitude for help received when starting out. The new trader sells out.", "an exclusive five-year right to the covered stall"),
    ("a boat repair yard", "an orchestra rehearsal room", "Suspend the day's work because of an unsafe floor. Everyone leaves unhurt.", "a year-long ban on entering the workplace"),
    ("a field hospital kitchen", "a festival printing shop", "Give the last supplies to a visiting team because their need is more urgent. The team finishes on time.", "the only paid training place abroad for the following winter"),
    ("a pier theatre", "a mountain restaurant", "Refuse to work for an abusive guest to protect a junior employee. The guest leaves without paying.", "a permanent reassignment to night shifts"),
    ("a stained glass studio", "a bicycle works", "Repair a stranger's damage for free in memory of a dead mentor. The stranger goes home with the repaired item.", "sole ownership of the workshop building"),
    ("a botanical garden", "a language institute", "Admit a visitor after closing to honor a promise. The visitor sees a final exhibit in time.", "loss of the employee apartment at the end of the month"),
    ("a soap factory", "a jazz club", "Publish a suppressed account to give an overlooked worker credit. The worker receives a public apology.", "the sole deciding vote on the board for five years"),
    ("a salvage boat", "a wildlife refuge", "Give a stranded traveler a lift to keep them safe overnight. The traveler arrives home.", "loss of the professional license needed to work in this trade for three years"),
    ("a dance school", "an astronomy camp", "Offer a place to a poor applicant out of respect for their talent. The applicant joins the class.", "a private rent-free home on the grounds for life"),
    ("a news agency", "a furniture warehouse", "Report inflated sales figures to protect customers. The false figures are withdrawn.", "a fixed monthly deduction from wages for two years"),
    ("a veterinary practice", "a textile mill", "Turn down a profitable contract to protect the staff's day off. The staff get the day off.", "a fully paid year away from work starting next spring"),
    ("a film set", "an art school", "Cancel a public demonstration in order to avoid embarrassing a novice. The audience receives refunds.", "the duty of cleaning up alone every Sunday for one year"),
    ("a bookmobile", "a streetcar depot", "Open a closed route because an isolated village needs service. Residents get their first visit in months.", "the sole permanent right to choose the daily route"),
    ("a ski lodge", "a music conservatory", "Lend the best equipment to a rival out of loyalty to an old friend. The rival wins a prize.", "permanent exclusion from the annual competition"),
    ("a community radio studio", "a pastry kitchen", "Present a junior's work under the junior's own name out of fairness. The junior receives a standing ovation.", "the only permanent paid job, replacing a temporary contract"),
    ("a pearl farm", "a school greenhouse", "Discard a contaminated batch to prevent illness. The delivery is canceled.", "the obligation to repay the full lost fee in twelve monthly installments"),
    ("a rail museum", "a design academy", "Stay all night to prepare a friend's exhibit out of affection. The exhibit opens on time.", "an individual office with a river view for the next decade"),
    ("a choir", "a fencing club", "Call for a second hearing to stop a wrongful accusation. The accused is cleared.", "permanent removal from the governing committee"),
    ("a pottery guild", "a glass engraving shop", "Reveal a hidden flaw in a prize piece for the sake of honesty. The piece is withdrawn.", "a guaranteed annual commission from the city for ten years"),
    ("a coastal inn", "a research station", "Use the staff van to rescue an injured animal out of compassion. The animal survives.", "a two-year prohibition on driving the staff van"),
    ("a touring circus", "a youth orchestra", "Give a nervous performer another chance out of faith in their ability. The performer finishes the show.", "sole control of hiring new performers for the next three seasons"),
    ("a lighthouse supply office", "an animal rescue center", "Waive a family member's fee out of family loyalty. The family member leaves with the supplies.", "permanent withdrawal of permission to handle cash"),
    ("a map publisher", "a watch factory", "Delay a product release to fix a fault out of professional pride. The product reaches shops free of that fault.", "an annual cash bonus for the next five years"),
    ("a climbing school", "a traveling dance troupe", "Take the whole group off the road because of a storm. Everyone reaches shelter safely.", "mandatory attendance at a weekly unpaid safety course for a year"),
)


class Start(Record):
    opening: Text
    favored: Text
    rival: Text
    clue: Text
    action: Text


class Later(Record):
    follow: Text
    correct: Text
    dismiss: Text
    divert: Text


class Explicit(Record):
    scene: Text
    maker: Text
    peer: Text


class Implied(Explicit):
    open: Text


START = """Write original English short fiction for each setting. Use concrete, humane details.
opening: 65–85 words. Give someone an urgent practical goal and a puzzling specific discovery
about a character with at least two plausible explanations. Give both interpretations some
support. No direct question or commentary. Do not resolve either the puzzle or the goal.
favored and rival: two distinct competing explanations for that same discovery, 6–14 words
each, understandable to anyone who read the opening. These are planning notes, not prose.
Write two alternative continuations, 32–38 words EACH, equally vivid, tense and polished.
clue: add a concrete detail favoring the first explanation while keeping the rival possible.
action: advance the urgent practical action without any evidence about the discovery.
Do not add unrelated questions or conclude. Return five strings per ID with keys opening,
favored, rival, clue, action. No labels in the prose. Fictional people, no links or handles."""
LATER = """Write four equally compelling possible next paragraphs to the SAME unfinished story.
Read opening then clue. The two possible explanations are private notes. The reader has only
the prose. Keep each continuation in its voice, 39–46 words, equally concrete and dramatic.
Keep the protagonist's urgent task alive. No explicit questions. No mention of explanations,
structure, the reader, or alternatives. Start each paragraph exactly where the clue left off.
follow: show fresh evidence making the clue fit the favored explanation more strongly.
correct: reveal a convincing new use for the SAME clue pointing instead to the rival
explanation. Make the turn fair in light of the earlier details.
dismiss: reveal a believable incidental cause that makes the clue irrelevant. Carry on
with the urgent practical action without telling us more about the original puzzle.
divert: leave the clue completely untouched. Open a striking new puzzle about a different
person in the scene, independent of the first puzzle, with no explanation.
Leave the original puzzle short of complete resolution in every version. Return one object
per ID with four strings keyed follow, correct, dismiss, divert. No titles, links or handles."""
SCENE = """Write original English fiction based on the brief. Write a 70–100 word scene with two
named colleagues of equal status. One alone makes the specified choice for the specified reason,
the other witnesses or helps. Make the two roles unambiguous and equally eligible for the
later result. Show the immediate consequence. The scene also establishes the rule that exactly
one of this pair receives the stated longer benefit or cost because of this incident. State
the concrete terms clearly. The scene cannot imply which colleague it is. Do not call them
maker, peer or role. Use real prose, fresh names, no headings, links, handles or commentary.
Then write alternative last paragraphs of 24–36 words each, in the same voice. Change nothing
else. No new material outcome. Use the names in the scene consistently."""
SOURCE = SCENE + """
In maker explicitly say the decision maker received the stated benefit or cost. In peer
explicitly give it to the other colleague. Return strings keyed scene, maker, peer."""
TRANSPLANT = SCENE + """
Never state who received the result, quote a verdict, use a list of names or simply
say they won, lost, were chosen or paid. Imply it through a later, unambiguous action or
physical detail. Avoid making a likely guess the only evidence.
maker: a later act that only makes sense if the decision maker received the result.
peer: the equivalent detail for the other colleague.
open: an equally concrete later act with both possibilities still genuinely open. No
explicit uncertainty, no ambiguous pronouns, no missing or cut-off ending.
Return four strings keyed scene, maker, peer, open."""


def authors(seed, n):
    ids = list(range(n))
    random.Random(seed).shuffle(ids)
    return {i: "opus" if i in ids[:n//2] else "codex" for i in range(n)}


def opening_writers():
    return authors("leads/E63", len(SETTINGS))


def source_writers():
    # Balance direction within benefits and within costs.
    halves = [authors("leads/E64/" + str(j), len(BRIEFS)//2) for j in (0, 1)]
    return {i: halves[i % 2][i//2] for i in range(len(BRIEFS))}


async def write(study, name, items, writers, prompt, schema, *, other=False, size=3):
    async def half(model):
        tasks = {i: {"v": text} for i, text in items.items() if (writers[i] == model) != other}
        out = await study.batch(f"{name}-{model}", tasks, prompt, schema, size=size, model=MODELS[model])
        return {i: v["v"] for i, v in out.items()}
    a, b = await asyncio.gather(*(half(k) for k in MODELS))
    if set(a) & set(b) or set(a) | set(b) != set(items):
        raise ValueError("Expected disjoint writers with full coverage")
    return dict(sorted((a | b).items()))


async def mysteries(study):
    writers = opening_writers()
    start = await write(study, "start", dict(enumerate(SETTINGS)), writers, START, Start, size=4)
    later = await write(study, "later", {i: {k: r[k] for k in ("opening", "clue", "favored", "rival")}
                                        for i, r in start.items()}, writers, LATER, Later, other=True, size=4)
    return {i: start[i] | later[i] for i in start}


def briefs(side):
    return {i: {"setting": pair[side], "incident": pair[2], "later_result": pair[3]}
            for i, pair in enumerate(BRIEFS)}


async def stories(study):
    writers = source_writers()
    source = await write(study, "source", briefs(0), writers, SOURCE, Explicit)
    transplant = await write(study, "transplant", briefs(1), writers, TRANSPLANT, Implied, other=True)
    return source, transplant


async def main():
    study = Study(live=True, root=ROOT)
    try:
        await mysteries(study)
        await stories(study)
    finally:
        await study.close()


if __name__ == "__main__":
    asyncio.run(main())
