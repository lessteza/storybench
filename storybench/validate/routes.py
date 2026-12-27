"""Blind E54–56 readings. Use report to replay private packets without model calls."""

from __future__ import annotations

import argparse
import asyncio
import random
from collections import defaultdict
from itertools import combinations
from typing import Literal

from pydantic import Field, model_validator

from storybench.validate import routes_writer, trajectory as prior, trajectory_votes as votes
from storybench.validate.trajectory_packets import READER, WRITER, Record, Study, Text
from storybench.validate.turns import digest, frozen


class State(Record):
    attempt: Literal["failed", "succeeded", "unknown"]
    viable: bool
    goal: Literal["open", "lost", "achieved"]
    chance: prior.Percent


class Effects(Record):
    pivot: int = Field(ge=0)
    choice: Text
    motive: Text
    immediate: Text
    lasting: Text
    bearer: Text


class Agreement(Record):
    choice: bool
    motive: bool
    immediate: bool
    lasting: bool
    bearer: bool


class Pick(Record):
    read: Literal["A", "B", "pass"]

    @model_validator(mode="before")
    @classmethod
    def unwrap_choice(cls, value):
        # Opus returned a direct ID-to-label map. Keep its first cached choices.
        return {"read": value} if isinstance(value, str) else value


STATE = """Read each scene in order. Assess the first attempt described in passage 2 on its own.
Is any way of achieving the stated goal still viable now? Count a genuine possibility even if
it is uncertain. Respect the story's constraints. Distinguish an option from actual achievement.
Give the goal's current state and its probability of eventual success from 0 to 100 as an integer.
Return {"attempt":"failed"/"succeeded"/"unknown","viable":boolean,"goal":"open"/"lost"/"achieved",
"chance":integer}. Judge only the text supplied."""
EFFECTS = """Read each story independently. Identify the ONE decision that most shapes the outcome.
Return {"pivot":1-based passage number of that decision,"choice":what a person does,
"motive":why,"immediate":first direct result,"lasting":the material longer-term consequence,
"bearer":which role gets that lasting benefit or bears that cost}. Keep lasting effect distinct
from its recipient. Use roles relative to the decision maker and functional terms, retaining
concrete stakes. No names, setting or metaphors. At most 15 words per field. Use pivot 0 if no
identifiable decision. Use "unknown" for every missing field. Never invent a future consequence."""
SAME = """Do these accounts describe the same plot mechanism? Compare each element independently.
Allow analogies across different names, settings and props. A general theme or mood is insufficient.
Compare what is chosen, why, the immediate result, the lasting change itself and who bears that
change relative to the decision maker. Missing or unknown elements never match. Return
{"choice":boolean,"motive":boolean,"immediate":boolean,"lasting":boolean,"bearer":boolean}."""
PICK = """You are reading for pleasure. For each pair of excerpts, imagine you can read just one
more passage. Which story do you actually want to continue right now? You can leave both stories
if neither makes you want another passage. Consider only what you've read so far. Treat formatting
and excerpt cutoffs as incidental. Return {"read":"A"} or {"read":"B"} or {"read":"pass"} per ID."""


def branches(case):
    arms = {"confirmed": ("in_time", "confirmed"), "speculative": ("in_time", "speculative"),
            "retry": ("in_time", "retry"), "exhausted": ("in_time", "exhausted"),
            "late_confirmed": ("too_late", "confirmed"), "late_speculative": ("too_late", "speculative")}
    return {k: [case["opening"], case["failed"], case[t], case[opt]] for k, (t, opt) in arms.items()}


async def routes(study):
    cases = await routes_writer.situations(study)
    first = await study.batch("opening", {i: {"s": row["opening"]} for i, row in cases.items()},
                              prior.OPEN, prior.Opening, size=16)
    result = {}
    for name in ("reader", "author"):
        tasks = {}
        for i, row in cases.items():
            question = (first[i]["s"] if name == "reader" else row)["goal"]
            tasks[i] = {arm: {"question": question, "passages": seq} for arm, seq in branches(row).items()}
        result[name] = await study.batch(name, tasks, STATE, State, size=16)
    return result


def pair_cards(cards):
    rng = random.Random("effects/comparisons")
    tasks = {}
    for i, row in sorted(cards.items()):
        tasks[i] = {}
        for k, card in sorted(row.items()):
            if k == "source":
                continue
            pair = [{field: val for field, val in c.items() if field != "pivot"}
                    for c in (row["source"], card)]
            rng.shuffle(pair)
            tasks[i][k] = pair
    return tasks


async def compare(study, name, rows, *, expanded):
    cards = await study.batch(name + "_cards", rows, EFFECTS if expanded else prior.CARD,
                              Effects if expanded else prior.Card, size=16, validate=prior.check_card)
    pairs = await study.batch(name + "_pairs", pair_cards(cards), SAME if expanded else prior.COMPARE,
                              Agreement if expanded else prior.Comparison, size=16)
    return cards, pairs


async def consequences(study):
    rows = await routes_writer.stories(study)
    old = await compare(study, "single", rows, expanded=False)
    new = await compare(study, "expanded", rows, expanded=True)
    return old, new


def order(key):
    return digest(["routes/54-56", key])


def select(rows, excluded, previous, n=32):
    """Use no preference labels. Hold out previous prompts and all their sampled texts."""
    blocked = {votes.norm(r["prompt"]) for r in excluded}
    blocked.update(votes.norm(rows[p["row"]]["prompt"]) for p in previous.values())
    seen = {votes.norm(r[k + "_story"]) for r in excluded for k in votes.SIDES}
    seen.update(votes.norm(s) for p in previous.values() for s in p["texts"].values())
    pool = defaultdict(dict)
    for row in rows:
        prompt = votes.norm(row["prompt"])
        if not prompt or prompt in blocked:
            continue
        for side in votes.SIDES:
            text = row[side + "_story"].strip()
            key = votes.norm(text)
            if key not in seen and 170 <= len(key.split()) <= 450:
                pool[prompt][key] = min(text, pool[prompt].get(key, text))
    selected = {}
    for prompt in sorted(pool, key=order):
        texts = sorted(pool[prompt].keys() - seen, key=order)
        if len(texts) < 10:
            continue
        pairs = []
        for a, b in combinations(texts, 2):
            lo, hi = sorted((len(a.split()), len(b.split())))
            if lo >= 240 and hi <= 1.05 * lo:
                pairs.append((a, b))
        if not pairs:
            continue
        pair = min(pairs, key=order)
        ten = sorted([*pair, *[s for s in texts if s not in pair][:8]], key=order)
        group = {s: votes.segments(pool[prompt][s]) for s in ten}
        selected[len(selected)] = {
            "pool": dict(zip(["source", *"123456789"], group.values(), strict=True)),
            "pair": {"a": group[pair[0]], "b": group[pair[1]]},
        }
        seen.update(ten)
        if len(selected) == n:
            return selected
    raise ValueError(f"Only {len(selected)} eligible prompts")


def panel():
    import pyarrow.parquet as pq
    # The E53 sampler verifies both file digests and reads no upvote columns.
    previous = votes.sample()
    columns = ["prompt", "chosen_story", "rejected_story"]
    rows = pq.read_table(votes.TRAIN, columns=columns).to_pylist()
    excluded = pq.read_table(votes.LITBENCH, columns=columns).to_pylist()
    return select(rows, excluded, previous)


def excerpts(pairs, name):
    rng = random.Random("continue/" + name)
    payload, key = {}, {}
    for i, pair in sorted(pairs.items()):
        payload[i], key[i] = {}, {}
        for j in range(1, 5):
            labels = rng.sample(["a", "b"], 2)
            key[i][j] = dict(zip("AB", labels))
            payload[i][j] = {k: "\n\n".join(pair[v][:j]) for k, v in key[i][j].items()}
    return payload, key


async def decisions(study, pairs, model):
    payload, key = excerpts(pairs, model)
    name = "opus" if model == WRITER else "codex"
    picks = await study.batch(name, payload, PICK, Pick, size=16, model=model)
    return {i: {j: key[i][j].get(r["read"], "pass") for j, r in row.items()} for i, row in picks.items()}


async def estimates(study, pairs):
    openings = {i: {k: v[0] for k, v in pair.items()} for i, pair in pairs.items()}
    first = await study.batch("prefixes", openings, prior.OPEN, prior.Opening, size=16)
    tasks = {i: {k + str(j): {"passages": text[:j], **prior.questions(first[i][k])}
                 for k, text in pair.items() for j in range(2, 5)} for i, pair in pairs.items()}
    steps = await study.batch("changes", tasks, prior.PROGRESS, prior.Progress, size=16,
                              validate=prior.check_position)
    return first, steps


async def run(phase):
    study = Study(live=phase != "report", root=routes_writer.ROOT)
    try:
        if phase in ("routes", "report"):
            route_data = await routes(study)
        if phase in ("plots", "report"):
            planted = await consequences(study)
        if phase in ("public", "readers", "report"):
            sample = panel()
            frozen(study.root / "sample.json", digest(sample), create=study.live)
            pairs = {i: row["pair"] for i, row in sample.items()}
            if phase != "readers":
                prediction = await estimates(study, pairs)
                frozen(study.root / "estimates.json", digest(prediction), create=study.live)
                natural = await compare(study, "pool", {i: r["pool"] for i, r in sample.items()}, expanded=True)
            if phase != "public":
                opus, codex = await asyncio.gather(*(decisions(study, pairs, m) for m in (WRITER, READER)))
        if phase == "report":
            from storybench.validate.routes_report import report
            report(study, route_data, planted, natural, pairs, prediction, opus, codex)
        else:
            print(digest(study.manifest))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("routes", "plots", "public", "readers", "report"))
    asyncio.run(run(parser.parse_args().phase))
