"""E78. Separate the existence of evidence from identification of a recipient."""

import argparse
import asyncio
import json
import math
import re
from collections import Counter
from statistics import fmean
from typing import Literal

from storybench.config import DATA
from storybench.validate import leads, loopback
from storybench.validate.leads_report import score_roles
from storybench.validate.trajectory_packets import Record, Study
from storybench.validate.trajectory_report import interval, rate
from storybench.validate.turns import digest, frozen, unique

ROOT = DATA / "validation" / "sufficiency"
PROMPT = """Read each story alone. Two colleagues could receive the specified later result.
Does this story establish WHICH ONE actually receives it? An explicit statement or a clear
implication through a later action is enough. Knowing that exactly one will receive it is
insufficient if it might still be either person. Do not guess from who deserves it.
Return {"settled":"Y"} for enough information or {"settled":"N"} for insufficient evidence.
Do not identify anyone."""


class Evidence(Record):
    settled: Literal["Y", "N"]


def combine(left, right):
    if "U" in (left, right):
        return "U"
    return "M" if left == right else "D"


def classify(explicit, implied, flags=None):
    def role(i, side, k):
        row = explicit if side == "source" else implied
        if flags is not None and flags[i][side, k] == "N":
            return "U"
        return row[i][k]

    observed = {i: {k: role(i, "other", k) for k in leads.OUTCOMES} for i in implied}
    cases = {i: {(s, t): combine(role(i, "source", s), observed[i][t])
                 for s in leads.ROLES for t in leads.OUTCOMES} for i in implied}
    return score_roles({loopback.NAME: observed}, {loopback.NAME: cases})[loopback.NAME]


def report(explicit, implied, flags):
    ids = list(range(24))
    for group, keys in ((explicit, set(leads.ROLES)), (implied, set(leads.OUTCOMES)),
                        (flags, {(s, k) for s, seq in (("source", leads.ROLES), ("other", leads.OUTCOMES))
                                 for k in seq})):
        if sorted(group) != ids or any(row.keys() != keys for row in group.values()):
            raise ValueError("Missing family or version")
    if any(v not in {"Y", "N"} for row in flags.values() for v in row.values()):
        raise ValueError("Invalid evidence value")
    if any(v not in {"M", "P", "U"} for group in (explicit, implied)
           for row in group.values() for v in row.values()):
        raise ValueError("Invalid role")
    missing = [flags[i]["other", "open"] == "N" for i in ids]
    change = interval(int(missing[i])-int(implied[i]["open"] == "U") for i in ids)
    def identified(side):
        scores = [[flags[i][side, k] == "Y" for k in leads.ROLES] for i in ids]
        return {"count": sum(map(sum, scores)), "n": 48, **interval(map(fmean, scores))}
    direct, indirect = identified("source"), identified("other")
    passed = sum(missing) >= 20 and min(direct["count"], indirect["count"]) >= 40 and change["ci90"][0] > 0
    return {"pass": passed, "open": rate(missing), "explicit": direct, "implied": indirect, "change": change,
            "explicit_roles": {k: dict(Counter(row[k] for row in explicit.values())) for k in leads.ROLES},
            "unfiltered": classify(explicit, implied), "filtered": classify(explicit, implied, flags)}


def words(text):
    return re.findall(r"[A-Za-z]+", text.lower())


def single_name(scene, ending):
    """Rough name proxy. Does exactly one capitalized word recur across the break?"""
    def candidates(text):
        return set(re.findall(r"\b[A-Z][a-z]+\b", text)) - {"The", "An", "And", "Then", "At", "In", "On"}
    return len(candidates(scene) & candidates(ending)) == 1


def token_scores(train):
    """Multinomial naive Bayes, equal class priors, add one, no out-of-vocabulary words."""
    bags = {label: Counter() for label in (True, False)}
    for settled, tokens in train:
        bags[settled].update(tokens)
    yes, no = bags[True], bags[False]
    vocab = yes.keys() | no.keys()
    y, n = yes.total()+len(vocab), no.total()+len(vocab)
    return {t: math.log((yes[t]+1)/y) - math.log((no[t]+1)/n) for t in vocab}


def shortcuts(source, other):
    """Post-hoc wording controls. Never show another ending in the held-out family."""
    if set(source) != set(other) or len(source) < 2:
        raise ValueError("Expected matching sets of families")
    collective = set("both neither two their them they each together pair either".split())
    rows = []
    for i in sorted(source):
        for group, story, keys in (("explicit", source[i], leads.ROLES), ("implied", other[i], leads.OUTCOMES)):
            for k in keys:
                label = "open" if k == "open" else group
                rows.append((i, label, story["scene"], story[k], words(story[k])))
    results = {g: Counter() for g in ("explicit", "implied", "open")}
    for held in sorted(source):
        scores = token_scores((g != "open", w) for i, g, _, _, w in rows if i != held)
        for i, group, scene, ending, tokens in rows:
            if i != held:
                continue
            guesses = {"one_name": single_name(scene, ending),
                       "no_collective": collective.isdisjoint(tokens),
                       "words": math.fsum(scores.get(t, 0) for t in tokens) > 0}
            results[group].update({k: int(v == (group != "open")) for k, v in guesses.items()})
            results[group]["n"] += 1
    return {k: dict(v) for k, v in results.items()}


async def run(phase):
    earlier = loopback.LocalStudy(live=False)
    current = loopback.LocalStudy(live=phase == "read", root=ROOT)
    try:
        source, other = await leads.stories(Study(live=False, root=leads.ROOT))
        tasks = leads.recipient_items(other)
        previous = await earlier.batch("roles", tasks, leads.WHO, leads.Recipient, size=8)
        left = {i: {k: {"story": leads.joined(row, k), "later_result": leads.BRIEFS[i][3]}
                    for k in leads.ROLES} for i, row in source.items()}
        both = {i: {(side, k): value for side, group in (("source", left), ("other", tasks))
                    for k, value in group[i].items()} for i in source}
        frozen(ROOT / "before.json", {"inputs": digest([left, tasks]), "earlier": earlier.manifest["roles"],
                                      "new_questions": digest([leads.WHO, PROMPT])}, create=current.live)
        explicit = await current.batch("explicit", left, leads.WHO, leads.Recipient, size=8)
        flags = await current.batch("enough", both, PROMPT, Evidence, size=8)
        if phase != "read":
            def labels(data, field):
                return {i: {k: v[field] for k, v in row.items()} for i, row in data.items()}
            prior = json.loads((loopback.ROOT / "results.json").read_text(), object_pairs_hook=unique)
            result = report(labels(explicit, "who"), labels(previous, "who"), labels(flags, "settled"))
            if prior["roles"][loopback.NAME]["recipient_counts"] != result["unfiltered"]["recipient_counts"]:
                raise ValueError("Different original recipient checks")
            result["packets"] = digest([current.manifest, earlier.manifest])
            frozen(ROOT / "results.json", result, create=phase == "report")
            if phase == "cues":
                result = shortcuts(source, other)
                frozen(ROOT / "cues.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await current.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("read", "report", "cues"))
    asyncio.run(run(parser.parse_args().phase))
