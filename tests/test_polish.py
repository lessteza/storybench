import asyncio
import json
import re

from storybench.llm.client import Completion
from storybench.validate import polish

TEXT = "\n\n".join(f"This is sentence number {i} of the storry we are telling here." for i in range(20))


class StandIn:
    async def complete(self, request):
        p = request["body"]["prompt"]
        if p.startswith("Correct"):
            out = json.dumps({"edits": [{"old": "number 3 of the storry", "new": "number 3 of the story"}]})
        elif p.startswith("Here is a story, then"):
            got = re.findall(r"=== PASSAGE \d+ ===\n(.+)", p)
            out = json.dumps({"new": [g.replace("we are telling", "being told") for g in got]})
        else:  # likes only the new wording
            a, b = p[: len(p) // 2].count("being told"), p[len(p) // 2:].count("being told")
            out = "WINNER: " + ("A" if a > b else "B")
        return Completion(out, "stop", None, None, {}, False, {})


def test_a_judge_that_likes_the_wording_shows_only_in_reword(tmp_path, monkeypatch):
    monkeypatch.setattr(polish, "candidates", lambda pool: [{"id": i, "prompt": "p", "text": TEXT} for i in range(5)])
    r = asyncio.run(polish.run(StandIn(), out_dir=tmp_path, judge_id="claude-sonnet-5.5-cli",
                               editor_id="claude-opus-5.5-cli", progress=lambda *_: None))
    lines = {x.split("|")[1].strip(): x for x in r.splitlines() if x.startswith("| ")}
    assert "1.00" in lines["reword"] and "0.50" in lines["typos"]


def test_a_judge_that_only_hates_typos(tmp_path, monkeypatch):
    class TypoHater(StandIn):
        async def complete(self, request):
            p = request["body"]["prompt"]
            if p.startswith("Correct"):
                out = json.dumps({"edits": [{"old": f"number {i} of the storry", "new": f"number {i} of the story"} for i in range(20)]})
            elif p.startswith("Copyedit"):
                out = p.split("story only.\n\n")[1].replace("storry", "story")
            else:
                a, b = p[: len(p) // 2].count("storry"), p[len(p) // 2:].count("storry")
                out = "WINNER: " + ("A" if a < b else "B")
            return Completion(out, "stop", None, None, {}, False, {})

    async def pairs(*_):
        return [(i, TEXT, TEXT.replace("storry", "tale")) for i in range(4)]
    monkeypatch.setattr(polish, "candidates", lambda pool: [{"id": i, "prompt": "p", "text": TEXT} for i in range(5)])
    monkeypatch.setattr(polish, "own_pairs", pairs)
    monkeypatch.setattr(polish, "human_stories", lambda n: [{"id": i, "prompt": "p"} for i in range(4)])
    r = asyncio.run(polish.run_fair(TypoHater(), out_dir=tmp_path, judge_id="claude-sonnet-5.5-cli",
                                    editor_id="claude-opus-5.5-cli", writer_id="claude-opus-5.5-cli", progress=lambda *_: None))
    assert "| as written | 0.00" in r and "| typos corrected | 0.50" in r and "corrected one wins 1.00" in r
