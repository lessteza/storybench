"""E79. Change a rule without changing the ending or the bag of words."""

import argparse
import asyncio
import json
import random
from collections import Counter
from itertools import product
from statistics import fmean

from storybench.config import DATA
from storybench.validate import leads, loopback, sufficiency
from storybench.validate.trajectory_report import interval, rate
from storybench.validate.turns import digest, frozen, unique

ROOT = DATA / "validation" / "rule_swap"
SCENES = "57814627c67b5280e85d2d32564659330a37041ffcb008b645804d1515d7a7b4"
INPUTS = "742951bd52d8cb4b4cd8456561e2d075fb968f27f6b8079b257715fc57f97e58"
CELLS = tuple(product(range(2), repeat=2))
BOTH = (False, True)


def design():
    factors = list(product(BOTH, repeat=3))*3
    random.Random("E79/assign").shuffle(factors)
    return factors


def build(row, actor_made, admits_recipient, restricted_first):
    maker, helper, workplace, choice, effect, left, right, site, detail = row
    if (maker == helper or left == right or not all(row)
            or effect.partition(" ")[0] not in ("a", "an")):
        raise ValueError("Expected distinct colleagues and locations and a named assignment")
    actor, bystander = (maker, helper) if actor_made else (helper, maker)
    intro = (f"At the {workplace}, {maker} decided to {choice}. {helper} helped carry out the decision. "
             f"A week later exactly one of them received {effect}. Access rules are strictly enforced.")
    received = "received" if admits_recipient else "did not receive"
    descriptor = effect.split(" ", 1)[1]
    tasks = {}
    for restricted, entered in CELLS:
        labels = left, right
        rule = f"Only the colleague who {received} the {descriptor} can enter the {labels[restricted]} {site}."
        other = f"Both colleagues can enter the {labels[1-restricted]} {site}, regardless of the assignment."
        order = (rule, other) if restricted_first else (other, rule)
        ending = f"The next morning {bystander} {detail}. {actor} entered the {labels[entered]} {site}."
        story = intro + " " + " ".join(order) + "\n\n" + ending
        tasks[restricted, entered] = {"story": story, "later_result": effect}
    for j in range(2):
        a, b = (tasks[i, j]["story"] for i in range(2))
        if (a == b or a.split("\n\n")[-1] != b.split("\n\n")[-1]
                or Counter(a.split()) != Counter(b.split())):
            raise ValueError("Changing the rule must preserve the ending and every word count")
    return tasks


def expected(flags):
    actor_made, admits_recipient, _ = flags
    who = "M" if actor_made == admits_recipient else "P"
    return {(r, e): who if r == e else "U" for r, e in CELLS}


def tasks():
    items = json.loads((ROOT / "scenes.json").read_text(), object_pairs_hook=unique)
    if digest(items) != SCENES:
        raise ValueError("Changed E79 material")
    return {i: build(row, *flags) for i, (row, flags) in enumerate(zip(items, design(), strict=True))}


def signature(rows):
    return digest([[rows[i][k] for k in CELLS] for i in sorted(rows)])


def summarize(targets, guesses, *, binary):
    rows = list(zip(targets, guesses, strict=True))
    exact = rate(k == g for k, g in rows)
    def tally(labels, subset=range(24)):
        cells = [[guesses[i][j] == v for j, v in targets[i].items() if v in labels] for i in subset]
        cells = [c for c in cells if c]
        return {"count": sum(map(sum, cells)), "n": sum(map(len, cells)), **interval(map(fmean, cells))}
    decided = "Y" if binary else "MP"
    open_label = "N" if binary else "U"
    counts = {k: tally(k) for k in (*decided, open_label)}
    passed = exact["count"] >= 18 and all(v["count"] >= (40 if v["n"] == 48 else 20)
                                          for v in counts.values())
    splits = {}
    for j, names in enumerate((("helper_acts", "maker_acts"), ("inverted", "direct"),
                               ("restricted_last", "restricted_first"))):
        for flag, name in zip(BOTH, names, strict=True):
            ids = [i for i, factors in enumerate(design()) if factors[j] == flag]
            splits[name] = {"decided": tally(decided, ids), "open": tally(open_label, ids)}
    return {"pass": passed, "families": exact, "correct": counts, "splits": splits}


def report(enough, who):
    for group, labels in ((enough, {"Y", "N"}), (who, {"M", "P", "U"})):
        if sorted(group) != list(range(24)) or any(set(r) != set(CELLS)
                                                  or set(r.values())-labels for r in group.values()):
            raise ValueError("Expected 24 complete families with valid labels")
    roles = [expected(f) for f in design()]
    targets = [{k: "N" if v == "U" else "Y" for k, v in row.items()} for row in roles]
    flags, guesses = ([data[i] for i in range(24)] for data in (enough, who))
    veto = [{k: v if enough[i][k] == "Y" else "U" for k, v in row.items()}
            for i, row in enumerate(guesses)]
    pairs = Counter()
    for row in flags:
        for e in range(2):
            a, b = row[e, e], row[1-e, e]
            if a == b:
                pairs["same_"+a] += 1
            else:
                pairs["both_right" if a == "Y" else "reversed"] += 1
    return {"evidence": summarize(targets, flags, binary=True), "identical_endings": dict(pairs),
            "roles": summarize(roles, guesses, binary=False), "veto": summarize(roles, veto, binary=False)}


async def run(phase):
    rows = tasks()
    if signature(rows) != INPUTS:
        raise ValueError("Changed E79 stories")
    study = loopback.LocalStudy(live=phase == "read", root=ROOT)
    try:
        frozen(ROOT / "before.json", {"inputs": INPUTS, "questions": digest([sufficiency.PROMPT, leads.WHO]),
                                      "weights": loopback.WEIGHTS}, create=study.live)
        enough = await study.batch("rule_enough", rows, sufficiency.PROMPT, sufficiency.Evidence, size=8)
        who = await study.batch("rule_who", rows, leads.WHO, leads.Recipient, size=8)
        if phase == "report":
            def labels(data, field):
                return {i: {k: v[field] for k, v in row.items()} for i, row in data.items()}
            result = report(labels(enough, "settled"), labels(who, "who"))
            result["packets"] = digest(study.manifest)
            frozen(ROOT / "results.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("read", "report"))
    asyncio.run(run(parser.parse_args().phase))
