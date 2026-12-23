"""A blind page for the question no public data answers: do readers prefer a current model's stories to good human ones?

The judge picked the model's story in every one of these pairs (E20). Human stories have their typos corrected, because errors
would give the writer away; the judge's answer was the same with and without them.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci
from storybench.runs import paragraphs
from storybench.validate.polish import _corrected
from storybench.validate.whole_stories import human_stories, own_pairs
from storybench.viewer import _load_votes, _rater_agreement, _write_votes

FOLDER = DATA / "votes" / "human-model"
QUESTIONS = [("better", "Which is the better story?"), ("interest", "Which one held your interest more?"),
             ("idea", "Which has the fresher idea?")]


async def load(client: LLMClient, writer_id: str, editor_id: str, n: int = 30) -> list[dict]:
    reg = load_registry()
    prompts = {h["id"]: h["prompt"] for h in human_stories(n)}
    out = []
    for pid, human, ai in await own_pairs(client, reg[writer_id], n):
        fixed = await _corrected(client, reg[editor_id], "\n\n".join(paragraphs(human)))
        if fixed:
            out.append({"id": pid, "prompt": prompts[pid], "human": fixed, "model": "\n\n".join(paragraphs(ai)), "writer": writer_id})
    return out


def build_page(pairs: list[dict], n: int = 10, seed: int = 0, d: Path = FOLDER) -> tuple[Path, int]:
    """The n shortest pairs. The human story is on each side equally often."""
    chosen = sorted(pairs, key=lambda p: len((p["human"] + " " + p["model"]).split()))[:n]
    rng = random.Random(seed)
    sides = [k % 2 == 0 for k in range(len(chosen))]
    rng.shuffle(chosen)
    rng.shuffle(sides)
    kit = f"human-model-{seed}-{len(chosen)}"
    data: dict = {"kit": kit, "questions": QUESTIONS, "pairs": []}
    key: dict = {"kit": kit, "pairs": {}}
    for i, (p, human_first) in enumerate(zip(chosen, sides)):
        a, b = (p["human"], p["model"])[:: 1 if human_first else -1]
        data["pairs"].append({"id": f"p{i:03d}", "prompt": p["prompt"], "a": {"title": "", "text": a}, "b": {"title": "", "text": b}})
        key["pairs"][f"p{i:03d}"] = {"pair": p["id"], "human": "A" if human_first else "B", "writer": p["writer"]}
    _write_votes(d, data, key)
    return d / "vote.html", len(chosen)


def report(vote_files: list[Path], d: Path = FOLDER) -> str:
    key = json.loads((d / "vote_key.json").read_text())
    votes = _load_votes(key, vote_files)
    out = ["# Do readers prefer the human story?", "", f"{len(votes)} raters, {sum(map(len, votes.values()))} pairs answered.", "",
           "| Question | human story chosen (tie = half) |", "|---|---|"]
    for q, text in QUESTIONS:
        items = [(pid, 0.5 if v[pid][q] == "tie" else float(v[pid][q] == k["human"]))
                 for v in votes.values() for pid, k in key["pairs"].items() if pid in v]
        out.append("| {} | {:.2f} ({:.2f}-{:.2f}) |".format(text, *clustered_ci(items)))
    return "\n".join([*out, "", "The judge chose the human story in none of these pairs.", *filter(None, [_rater_agreement(votes)])]) + "\n"
