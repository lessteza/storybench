"""E76. Separate manual scenes. Loopback only. No external credentials or model clients."""

import argparse
import asyncio
import json
import re
from statistics import fmean

from storybench.config import DATA
from storybench.validate import loopback, relevance as role
from storybench.validate.relevance_report import switching
from storybench.validate.third_report import agree
from storybench.validate.trajectory_report import interval
from storybench.validate.turns import digest, frozen, unique

ROOT = DATA / "validation" / "pivot"
SCENES = "d834a15e63ddc7b5d743010d07fd60685a0658ac01a5cec252826f7b28e91316"


def verify(rows):
    if len(rows) != 16:
        raise ValueError("Expected 16 scenes")
    for i, r in enumerate(rows):
        role.Scene.model_validate({k: r[k] for k in role.Scene.model_fields})
        role.Roles.model_validate({k: r[k] for k in role.Roles.model_fields})
        if (r["opening"].index(r["x"]) < r["opening"].index(r["y"])) != (i % 2 == 0):
            raise ValueError("Unbalanced introduction order")
        for k in ("x", "y"):
            if len(re.findall(r"\b"+re.escape(r[k])+r"\b", r["p"+k], re.I)) != 1:
                raise ValueError("Expected one clear name")
        role.contexts(r)


def load():
    stories = json.loads((ROOT / "scenes.json").read_text(), object_pairs_hook=unique)
    if digest(stories) != SCENES:
        raise ValueError("Changed private scenes")
    verify(stories)
    return dict(enumerate(stories))


def report(rows, tests, decisions, key):
    result = switching(rows, tests, {loopback.NAME: decisions}, authors=dict.fromkeys(rows, "codex"), n=16)
    metrics = {}
    for metric in ("side_A", "last_named", "first_introduced", "central_introduced_first",
                   "central_introduced_last", "central_on_A", "central_on_B"):
        means = []
        for i, choices in decisions.items():
            scores = []
            for (central, position, j), choice in choices.items():
                opts = key[i][central, position, j]
                focus = ("px", "py")[central]
                if metric.startswith("central_introduced"):
                    if (central == i % 2) != metric.endswith("first"):
                        continue
                if metric.startswith("central_on") and opts[metric[-1]] != focus:
                    continue
                target = {"side_A": opts["A"], "last_named": focus if position else ("py", "px")[central],
                          "first_introduced": ("px", "py")[i % 2]}.get(metric, focus)
                scores.append(agree(choice, target))
            means.append(fmean(scores))
        metrics[metric] = interval(means)
    return {**result, "position": metrics}


async def run(phase):
    rows = load()
    local = loopback.LocalStudy(live=phase == "read", root=ROOT)
    try:
        checks = await role.checks(local, rows)
        frozen(ROOT / "before.json", {"scenes": SCENES, "checks": digest(checks),
                                      "weights": loopback.WEIGHTS}, create=local.live)
        tasks, key = role.choices(rows, "local76")
        answers = await local.batch("choices", tasks, role.CHOOSE, role.Pick, size=8)
        if phase == "report":
            decisions = role.unblind(answers, key)
            result = {**report(rows, checks, decisions, key), "packets": digest(local.manifest)}
            frozen(ROOT / "results.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await local.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("read", "report"))
    asyncio.run(run(parser.parse_args().phase))
