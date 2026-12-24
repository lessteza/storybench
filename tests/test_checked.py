from storybench.validate import checked as c
from storybench.validate.meaning import expert_report

STORY = "He never took off the ring on his left hand. They talked about the weather all day. The ring was his brother's, taken from the grave."
SAID = '''**STORY A**
- Early line: "He never took off the ring on his left hand."
- Later line: "The ring was his brother's, taken from the grave."
**STORY B:** NONE. "They talked about the weather all day." is never explained.

WINNER: A'''


def test_reads_the_claimed_lines():
    assert c.claimed(SAID, "A", STORY)[1].startswith("The ring was")
    assert c.claimed(SAID, "B", STORY) is None
    back = "The ring was his brother's, taken from the grave. He never took off the ring on his left hand."
    assert c.claimed(SAID, "A", back) is None


def test_a_void_claim_cannot_win():
    assert c.sides(SAID, 1.0) == ("A", "A") and c.sides(SAID, 0.0) == ("A", "B") and c.sides(SAID, 0.5) is None
    assert c.settle("A", "A", {"A": True, "B": True}) == 1 and c.settle("A", "A", {"A": False, "B": True}) == 0
    assert c.settle("A", "B", {"A": False, "B": True}) == 1 and c.settle("A", "A", {"A": False, "B": False}) == 0.5


def test_expert_report_follows_the_experts():
    rows = [{"part": p, "group": g, "x": "Claude", "y": "GPT4", "yes": y, "right": r, "longer": 1.0}
            for g, y, r in (("0", (3, 1), 1.0), ("1", (0, 2), 0.0), ("2", (1, 1), 0.0)) for p in ("measure", "judge") for _ in range(2)]
    text = "\n".join(expert_report(rows))
    assert "two models, 2 pairs: measure agrees with experts 1.00" in text and "human against model" not in text
