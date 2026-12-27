"""E56G. Reconstruct the same prefixes in new, unlabelled reading contexts."""

from __future__ import annotations

import argparse
import asyncio

from storybench.config import DATA
from storybench.validate import routes
from storybench.validate.consult import HELIUM, UNSAFE, google, scrub
from storybench.validate.trajectory_packets import Study
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "third_reader"
PANEL = "09228983b7e707d6e197432d76e965391de4737aeae52c7e1a4259c7ea8281e7"


def prepare(pairs):
    tasks, key = routes.excerpts(pairs, HELIUM)
    affected = set()
    for i, row in tasks.items():
        for packet in row.values():
            for side, story in packet.items():
                clean = scrub(story)
                if clean != story:
                    affected.add(i)
                if UNSAFE.search(clean):
                    raise ValueError(f"Review public prompt {i} before any requests")
                packet[side] = clean
    return tasks, key, sorted(affected)


def reverse(rows):
    return {i: {k: {"A": pair["B"], "B": pair["A"]} for k, pair in row.items()}
            for i, row in rows.items()}


def unblind(readings, key):
    return {i: {j: key[i][j].get(answer["read"], "pass") for j, answer in row.items()}
            for i, row in readings.items()}


async def replicate(study, pairs, *, pilot=False, primary=False):
    tasks, key, scrubbed = prepare(pairs)
    print(f"{len(tasks)} prompts, removed links or handles in {len(scrubbed)}", flush=True)
    first = await google(study, "helium", tasks, routes.PICK, routes.Pick, limit=1 if pilot else None)
    if pilot:
        return
    if primary:
        return unblind(first, key), None, scrubbed
    second = await google(study, "reverse", reverse(tasks), routes.PICK, routes.Pick)
    return unblind(first, key), unblind(second, reverse(key)), scrubbed


def pairs():
    panel = routes.panel()
    if digest(panel) != PANEL:
        raise ValueError("E56 public panel changed")
    return {i: r["pair"] for i, r in panel.items()}


async def run(phase):
    study = Study(live=phase in ("pilot", "read"), root=ROOT)
    try:
        sample = pairs()
        new = await replicate(study, sample, pilot=phase == "pilot", primary=phase == "primary")
        if not study.live:
            from storybench.validate.third_report import replication
            original = Study(live=False, root=routes.routes_writer.ROOT)
            result = await replication(original, sample, *new)
            result["packets"] = digest(study.manifest)
            filename = "primary.json" if phase == "primary" else "results.json"
            frozen(ROOT / filename, result, create=True)
            print(result)
        print(study.manifest)
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("pilot", "read", "primary", "report"))
    asyncio.run(run(parser.parse_args().phase))
