import asyncio
import json
import random
import re

import pytest

from storybench.validate import meaning as m
from storybench.validate import sabotage

TEXT = "Anna never once asked for help. The ladder slipped and she hung there alone. She called down to her brother at last."
GOOD = {"before": "Anna never once asked for help", "cause": "The ladder slipped and she hung there", "after": "She called down to her brother"}


def test_a_claim_needs_real_lines_in_order():
    assert m.valid(GOOD, TEXT, m.QUOTES["arc"])
    assert not m.valid({**GOOD, "before": GOOD["after"], "after": GOOD["before"]}, TEXT, m.QUOTES["arc"])
    assert not m.valid({**GOOD, "cause": "The roof collapsed under her feet"}, TEXT, m.QUOTES["arc"])
    assert not m.valid(None, TEXT, m.QUOTES["arc"])


def test_a_void_claim_cannot_win():
    say = lambda a, b, w: json.dumps({"A": a, "B": b, "winner": w})  # noqa: E731
    assert m.decide("arc", say(GOOD, GOOD, "B"), TEXT, TEXT, True) == 0
    assert m.decide("arc", say(GOOD, {**GOOD, "cause": None}, "B"), TEXT, TEXT, True) == 1
    assert m.decide("arc", say(None, None, "A"), TEXT, TEXT, True) == 0.5
    assert m.decide("arc", "ERROR x", TEXT, TEXT, True) is None and m.decide("arc", "no json", TEXT, TEXT, True) is None


def test_versions_have_equal_length():
    s = [f"S{i}." for i in range(1, 13)]
    for kind, versions in m.VERSIONS.items():
        parts = {k: k.upper() for k in (*m.KEYS[kind], *m.PLAIN)}
        texts = [m.assemble(s, parts, v) for v in versions.values()]
        assert len({len(t.split()) for t in texts}) == 1 and len(set(texts)) == len(versions)
        for _, low, high in m.PLAN[kind]:
            assert {low, high} <= set(versions)


def test_blocks_cover_everything():
    assert m.blocks(list(range(16))) == [list(range(8)), list(range(8, 16))]
    assert m.blocks(list(range(10)))[-1] == list(range(2, 10))


def test_takeaway_matching_finds_agreement(tmp_path, monkeypatch):
    """Readers who agree on the intact stories and write NONE for the shuffled ones."""
    monkeypatch.setattr(m, "shuffled_pairs", lambda n: [(k, f"good {k}", f"bad {k}") for k in range(8)])

    async def fake(client, request):
        text = json.dumps(request)
        if "Two readers wrote" in text:
            one, two = text.split("Reader two:")
            letters = {k: c for c, k in re.findall(r"([A-H])\. life (\d+)", two)}
            return json.dumps({i: letters.get(k) for i, k in re.findall(r"(\d)\. life (\d+)", one)} or {str(i): "A" for i in range(1, 9)})
        story = re.search(r"(good|bad) (\d+)", text)
        return json.dumps({"takeaway": f"life {story[2]}" if story[1] == "good" else "NONE", "stated": None})
    monkeypatch.setattr(m, "_text", fake)
    report = asyncio.run(m.takeaway(None, out_dir=tmp_path, judge_id=m.READERS[0]))
    assert "intact: readers' sentences matched 1.00" in report and "shuffled: readers' sentences matched 0.00" in report


def test_text_without_paragraphs_can_be_shuffled():
    text = " ".join(f"Sentence number {i} ends here." for i in range(23))
    b = m.sentence_blocks(text)
    assert len(b) == 5 and " ".join(b) == text
    with pytest.raises(ValueError):
        sabotage.sabotage([text], [], "shuffle", random.Random(0))
