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
# E26: asked after the verdicts, so that thinking about oneself does not steer them
PERSONAL = [*QUESTIONS[:2], ("closer", "Which comes closer to something in your own life?"),
            ("topic", "Going by topic alone, which would you sooner pick up?")]
PERSONAL_FOLDER = DATA / "votes" / "personal"


async def load(client: LLMClient, writer_id: str, editor_id: str, n: int = 30) -> list[dict]:
    reg = load_registry()
    prompts = {h["id"]: h["prompt"] for h in human_stories(n)}
    out = []
    for pid, human, ai in await own_pairs(client, reg[writer_id], n):
        fixed = await _corrected(client, reg[editor_id], "\n\n".join(paragraphs(human)))
        if fixed:
            out.append({"id": pid, "prompt": prompts[pid], "human": fixed, "model": "\n\n".join(paragraphs(ai)), "writer": writer_id})
    return out


def build_page(pairs: list[dict], n: int = 10, seed: int = 0, d: Path = FOLDER, skip: int = 0, questions=QUESTIONS,
               name: str = "human-model") -> tuple[Path, int]:
    """The n shortest pairs after the first `skip`. The human story is on each side equally often."""
    chosen = sorted(pairs, key=lambda p: len((p["human"] + " " + p["model"]).split()))[skip : skip + n]
    rng = random.Random(seed)
    sides = [k % 2 == 0 for k in range(len(chosen))]
    rng.shuffle(chosen)
    rng.shuffle(sides)
    kit = f"{name}-{seed}-{len(chosen)}"
    data: dict = {"kit": kit, "questions": questions, "pairs": []}
    key: dict = {"kit": kit, "pairs": {}}
    for i, (p, human_first) in enumerate(zip(chosen, sides)):
        a, b = (p["human"], p["model"])[:: 1 if human_first else -1]
        data["pairs"].append({"id": f"p{i:03d}", "prompt": p["prompt"], "a": {"title": "", "text": a}, "b": {"title": "", "text": b}})
        key["pairs"][f"p{i:03d}"] = {"pair": p["id"], "human": "A" if human_first else "B", "writer": p["writer"]}
    _write_votes(d, data, key)
    return d / "vote.html", len(chosen)


def pull_of(votes: dict, question: str) -> list[tuple[str, float]]:
    """Does a reader find the story that is closer to them more interesting than the OTHER readers of that pair do?"""
    side = {"A": 1.0, "B": 0.0, "tie": 0.5}
    out = []
    for u, v in votes.items():
        for pid, a in v.items():
            rest = [side[w[pid]["interest"]] for x, w in votes.items() if x != u and pid in w]
            if rest and a[question] != "tie":
                gap = side[a["interest"]] - sum(rest) / len(rest)
                out.append((pid, gap if a[question] == "A" else -gap))
    return out


def personal_report(vote_files: list[Path], d: Path = PERSONAL_FOLDER) -> str:
    key = json.loads((d / "vote_key.json").read_text())
    votes = _load_votes(key, vote_files)
    out = ["# Does it matter how close a story is to the reader?", "", f"{len(votes)} raters, {sum(map(len, votes.values()))} pairs answered.", ""]
    for q, text in PERSONAL[2:]:
        items = pull_of(votes, q)
        out.append(f"- {text} That story is chosen as more interesting " + (
            "{:+.2f} ({:+.2f} to {:+.2f}) more often than by the pair's other readers.".format(*clustered_ci(items)) if items else
            "(needs at least two readers of the same pairs)."))
    human = [(pid, 0.5 if v[pid]["better"] == "tie" else float(v[pid]["better"] == k["human"]))
             for v in votes.values() for pid, k in key["pairs"].items() if pid in v]
    out.append("- The human story is chosen as better {:.2f} ({:.2f}-{:.2f}).".format(*clustered_ci(human)))
    return "\n".join(out) + "\n"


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
