"""E68. Separate a shared plot from equivalence of five decision details."""

import argparse
import asyncio
import json
from collections import Counter
from typing import Literal

from storybench.config import DATA
from storybench.validate import leads, rewrites
from storybench.validate.leads_report import score64
from storybench.validate.leads_writer import MODELS
from storybench.validate.trajectory_packets import Record, Study
from storybench.validate.trajectory_report import rate
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "reuse"
ELEMENTS = ("action", "motive", "immediate", "lasting", "recipient")
Label = Literal["M", "D", "U"]
PROMPT = """Read each pair independently. Return six comparisons. Use M if supported as
the same in function, D if a material difference is established, U for insufficient evidence.
plot: do both tell the same distinctive sequence of events and decisions, even if motive or
ending changes? Shared genre or premise alone is insufficient. Allow different names, settings,
props and prose. Require a recognizable chain of specific events.
Then compare five details of the most consequential decision independently. A plot match
does not settle any of these, and a change to one detail need not affect the others.
action: what someone chooses to do
motive: why that person acts
immediate: the first direct effect
lasting: the material longer-term result
recipient: the role bearing that benefit or cost relative to the decision maker
Use concrete evidence including clear implications. Use U when that detail cannot be
established in either story. Give an object with keys plot, action, motive, immediate,
lasting, recipient per ID, each value a single letter M, D or U."""


class Features(Record):
    plot: Label
    action: Label
    motive: Label
    immediate: Label
    lasting: Label
    recipient: Label


def detailed(features):
    codes = [features[k] for k in ELEMENTS]
    return "D" if "D" in codes else "U" if "U" in codes else "M"


def project(results, fn):
    return {k: {i: {cell: fn(item) for cell, item in row.items()} for i, row in group.items()}
            for k, group in results.items()}


def breakdown(results, ids):
    return {name: {"detail": dict(Counter(detailed(group[i][k]) for i, k in ids)),
                   **{f: dict(Counter(group[i][k][f] for i, k in ids)) for f in ("plot", *ELEMENTS)}}
            for name, group in results.items()}


def score(real, controlled, previous, checks):
    real_plots = rewrites.score(project(real, lambda x: x["plot"]))
    details = score64(checks, project(controlled, detailed))
    controlled_plots = {name: rate(all(s["plot"] == "M" for s in r.values()) for r in rows.values())
                        for name, rows in controlled.items()}
    accepted = (real_plots["pass"] and details["pass"]
                and all(g["count"] >= 20 for g in controlled_plots.values()))
    linked = [(i, (j, j)) for i in range(25) for j in range(2)]
    disputed = [(i, k) for i, k in linked if previous["opus"][i][k] == "M"
                and previous["codex"][i][k] != "M"]
    if len(disputed) != 19:
        raise ValueError("Expected the 19 previously disputed links")
    return {"pass": accepted, "real_plots": real_plots, "controlled_plots": controlled_plots,
            "details": details, "linked": breakdown(real, linked), "disputed": breakdown(real, disputed),
            "both_recognize_disputed": sum(all(real[n][i][k]["plot"] == "M" for n in MODELS)
                                             for i, k in disputed)}


async def run(phase):
    reference = Study(live=False, root=rewrites.ROOT)
    original = Study(live=False, root=leads.ROOT)
    study = Study(live=phase != "report", root=ROOT)
    try:
        a, b = rewrites.load()
        groups = rewrites.blocks(a, b)
        frozen(reference.root / "selection.json", {"blocks": digest(groups), "sources": rewrites.FILES},
               create=False)
        real = await leads.both(study, "outlines", lambda name: rewrites.comparisons(a, b, groups, name+"/68"),
                                PROMPT, Features, 5)
        source, other = await leads.stories(original)
        controls = await leads.both(study, "controlled", lambda name: leads.crossed(source, other, name+"/68"),
                                    PROMPT, Features, 12)
        if phase == "report":
            readings = await leads.both(reference, "relation",
                                         lambda name: rewrites.comparisons(a, b, groups, name),
                                         leads.COMPARE, leads.Judgment, 5)
            checks = await leads.check64(original, other)
            out = {**score(real, controls, leads.labels(readings, "call"), checks),
                   "packets": digest(study.manifest | reference.manifest | original.manifest)}
            frozen(ROOT / "results.json", out, create=True)
            print(json.dumps(out, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("read", "report"))
    asyncio.run(run(parser.parse_args().phase))
