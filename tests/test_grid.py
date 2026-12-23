import asyncio
import json
import re

import pytest

from storybench.llm.client import Completion
from storybench.validate import grid

MARK = {f: f"This line carries {f}." for f in grid.FACTORS}


def fake_pairs():
    text = lambda i: "\n\n".join([f"Story {i} begins here.", *MARK.values(), "Plain filler. " * 150, f"Story {i} ends."])  # noqa: E731
    return [{"prompt": f"p{i}", "chosen_story": text(i), "rejected_story": "x"} for i in range(130)]


class StandIn:
    """Edits by removing a factor's marked line; judges by looking for its own mark ("perfect") or for any mark ("halo")."""

    def __init__(self, kind):
        self.kind = kind

    async def complete(self, request):
        p = request["body"]["prompt"]
        if "Read this story and say" in p:
            out = json.dumps({f: 2 for f in grid.FACTORS})
        elif "WHAT TO WEAKEN" in p:
            f = next(f for f, v in grid.FACTORS.items() if f"WHAT TO WEAKEN: {v[0]}." in p)
            out = json.dumps({"edits": [{"old": MARK[f], "new": "This line carries nothing."}]})
        elif p.startswith("Copyedit"):
            out = p.split("story only.\n\n")[1]
        elif "Reword some passages" in p:
            i = re.search(r"Story (\d+) begins here\.", p)[0]
            out = json.dumps({"edits": [{"old": i, "new": i.replace("begins", "starts")}]})
        else:
            a, b = re.split(r"=== STORY B[^\n]*\n", p)
            f = next((f for f, v in grid.FACTORS.items() if v[2] in p), None)
            count = (lambda s: s.count(MARK[f])) if f and self.kind == "perfect" else (lambda s: s.count("This line carries") - s.count("nothing"))
            tie = "A" if request["body"]["prompt"].find("starts") < p.find("=== STORY B") else "B"
            out = "WINNER: " + ("A" if count(a) > count(b) else "B" if count(b) > count(a) else tie)
        return Completion(out, "stop", None, None, {}, False, {})


def play(kind, tmp_path, pool="pilot"):
    out = ""
    for part in grid.PARTS:
        out += asyncio.run(grid.run(part, StandIn(kind), out_dir=tmp_path, judge_id="claude-sonnet-5.5-cli",
                                    editor_id="claude-opus-5.5-cli", n=6, pool=pool, progress=lambda *_: None)) + "\n"
    return out


@pytest.fixture(autouse=True)
def data(monkeypatch):
    monkeypatch.setattr(grid, "fresh_pairs", fake_pairs)


def test_a_measure_that_sees_only_its_own_factor_separates(tmp_path):
    out = play("perfect", tmp_path)
    assert "6 of 6" in out
    assert "(the longer story) | 1.00" in out
    row = next(l for l in out.splitlines() if l.startswith("| goal | **"))
    assert "**1.00" in row
    assert re.search(r"\| humor \| 1\.00 \(1\.00 to 1\.00\) \|", out)  # different stories


def test_a_measure_that_only_sees_good_or_bad_fails(tmp_path):
    out = play("halo", tmp_path)
    assert "**1.00" in out
    assert "| yes |" not in out


def test_the_second_pool_works_from_a_copyedited_text(tmp_path, monkeypatch):
    monkeypatch.setitem(grid.POOLS, "main", (10, 30))
    out = play("perfect", tmp_path, "main")
    assert "The human text over its copyedited version" in out and "6 of 6" in out


def test_edits_must_match_exactly_once():
    text, stats = grid.apply_edits("One cat. Two cats. Two cats.", [{"old": "One cat.", "new": "A dog."}, {"old": "Two cats.", "new": "x"},
                                                                    {"old": "missing", "new": "x"}])
    assert text.startswith("A dog.") and stats["applied"] == 1 and stats["asked"] == 3
    assert not grid.usable(stats)


def test_unanswered_questions_are_not_scored():
    rows = [{"group": 1, "question": "goal", "edit": "goal", "right": None}] * 5
    assert "Not scored" in grid.judge_report(rows, grid.PILOT, "j")
