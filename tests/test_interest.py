import json
import re
from types import SimpleNamespace

import pytest

from storybench.validate import interest


def fake_pairs(n):
    story = lambda tag: "\n\n".join(f"{tag} paragraph {i} has some words in it." for i in range(16))  # noqa: E731
    return [{"prompt": "[WP] a door", "chosen_story": story("good"), "rejected_story": story("poor")} for _ in range(n)]


def fake_endings():
    out = []
    for stem in range(8):
        for w, quality in (("human", 3), ("gpt-4o zero-shot", 1), ("gpt-4o few-shot", 2)):
            out.append({"story_id": f"{stem}-{w[0]}{quality}", "writer": w, "prompt_id": stem,
                        "parts": [f"opening {stem}", f"ending quality{quality} of {stem}"], "raters": [1.0],
                        "predictable": 6 - quality, "afterwards": quality, "earned": 2.0 * quality, "vote": quality})
    return out


class Reader:
    """Answers as a perfect reader would: finishes the intact half, sees weak endings coming, rewards good ones."""

    async def complete(self, request):
        text = request["body"]["prompt"]
        if "Write the 6 endings" in text:
            return SimpleNamespace(text=json.dumps({"endings": [f"ending quality2.5 guess {i}" for i in range(6)]}))
        if "Which guesses saw" in text:
            q = int(re.search(r"REAL ENDING ===\nending quality(\d)", text)[1])
            return SimpleNamespace(text=json.dumps({"same": list(range(1, 7 - q))}))
        a, b = (re.search(rf"{k}(?:, FIRST HALF)? ===\n(.*?)(?=\n\n===|\n\nFor each|\n\nWhich ending|\Z)", text, re.S)[1]
                for k in ("[A-Z]+ A", "[A-Z]+ B"))
        if "ending quality" in a:
            stem = re.search(r"opening (\d)", text)[1]

            def score(e):
                own = re.search(r"of (\d)", e)
                return -1 if own and own[1] != stem else float(re.search(r"quality([\d.]+)", e)[1])
            return SimpleNamespace(text=f"WINNER: {'A' if score(a) > score(b) else 'B'}")

        def score(s):
            order = [int(x) for x in re.findall(r"paragraph (\d+)", s)]
            return ("good" in s) + (order == sorted(order))
        return SimpleNamespace(text=f"WINNER: {'A' if score(a) > score(b) else 'B'}")


@pytest.fixture(autouse=True)
def data(monkeypatch):
    monkeypatch.setattr(interest, "load_pairs", fake_pairs)
    monkeypatch.setattr(interest, "fresh_pairs", lambda: fake_pairs(interest.PULL_PAIRS.stop))
    monkeypatch.setattr(interest, "load_endings", fake_endings)


@pytest.mark.parametrize("part, line", [
    ("pull-known", "one to finish: 1.00"),
    ("payoff-known", "loses to an expected one: 1.00"),
    ("pull-people", "picks the upvoted story: 1.00"),
    ("payoff-people", "| Expected | predictable | 1.00"),
])
async def test_a_perfect_reader_passes_every_part(part, line, tmp_path):
    report = await interest.run(part, "claude-sonnet-5.5-cli", Reader(), out_dir=tmp_path, progress=lambda *_: None)
    assert line in report
    if part == "payoff-people":
        assert "Human endings lose to an expected one: 0.00" in report


async def test_unfinished_runs_are_not_scored(tmp_path):
    class Broken:
        async def complete(self, request):
            raise RuntimeError("limit")
    for part in interest.PARTS:
        report = await interest.run(part, "claude-sonnet-5.5-cli", Broken(), out_dir=tmp_path, progress=lambda *_: None)
        assert "Not scored" in report


def test_halves_hide_the_ending_and_shuffled_copies_differ():
    s = fake_pairs(1)[0]["chosen_story"]
    assert "paragraph 7" in interest.half(s) and "paragraph 15" not in interest.half(s)
    for h in interest.broken_halves():
        assert h["good"] != h["bad"] and sorted(h["good"]) == sorted(h["bad"])
