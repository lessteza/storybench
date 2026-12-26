from storybench.metrics import bt
from storybench.stages.controls import make_controls
from storybench.stages.judge import parse_winner, plan_pairs
from storybench.stages.read import chunk, verify_evidence
from storybench.runs import parse_json


def test_parse_winner():
    assert parse_winner("1. A\n2. B\nWINNER: B") == "B"
    assert parse_winner("**WINNER: A**") == "A"
    assert parse_winner("I like both") is None


def test_parse_json_lenient():
    assert parse_json('Sure! {"surprise": 4, "x": {"y": 1}} done') == {"surprise": 4, "x": {"y": 1}}
    assert parse_json("no json") is None


def test_chunk_balances():
    text = "\n\n".join(f"Paragraph {i} " + "word " * 20 for i in range(9))
    parts = chunk(text, 3)
    assert len(parts) == 3 and all(p.count("Paragraph") == 3 for p in parts)


def test_verify_evidence():
    earlier = "The lamp had been lit every night for forty years, she told him."
    assert verify_evidence("The lamp had been lit every night for forty years", earlier)
    assert not verify_evidence("The moon rose over the silent harbor that night", earlier)
    assert not verify_evidence("", earlier)


def test_bt_orders_players():
    outcomes = [("a", "b")] * 8 + [("b", "a")] * 2 + [("b", "c")] * 8 + [("c", "b")] * 2
    s = bt.fit(outcomes)
    assert s["a"] > s["b"] > s["c"]


def _story(w, p, k, n=6):
    text = "\n\n".join(f"{w} paragraph {i} of prompt {p}." for i in range(n))
    return {"story_id": f"{w}__{p}__s{k}", "writer": w, "family": w, "prompt_id": p,
            "sample_idx": k, "text": text, "title": "T", "words": len(text.split())}


def test_controls_and_pairs():
    stories = [_story(w, p, k) for w in ("x", "y", "z") for p in ("p1", "p2") for k in (0, 1)]
    ctl = make_controls(stories, per_prompt=2)
    assert {c["control"] for c in ctl} == {"shuffle", "swap"}
    for c in ctl:
        base = next(s for s in stories if s["story_id"] == c["story_id"].split("__ctl-")[0])
        assert c["text"] != base["text"]
    pairs = plan_pairs(stories)
    assert len(pairs) == 2 * 3 * 2 * 2  # prompts x writer pairs x samples x orders


def test_novelty_report_helpers():
    from storybench.stages.novelty import _same, _n_clusters
    rows = [{"prompt_id": "p", "story_id": str(i), "cluster": {"m": g}} for i, g in enumerate([0, 0, 1])]
    assert _same(rows[0], rows[1], "m") and not _same(rows[0], rows[2], "m")
    assert _n_clusters(rows, "m") == 2


def test_rubric_overall_and_faceoff_report():
    import json
    from storybench.validate.baselines import RUBRIC_NEGATIVE, RUBRIC_POSITIVE, rubric_overall
    from storybench.validate.faceoff import build_report
    d = {k: 8 for k in RUBRIC_POSITIVE} | {k: 2 for k in RUBRIC_NEGATIVE}
    assert rubric_overall(json.dumps(d)) == 8.0
    assert rubric_overall('{"Coherence": 5}') is None
    rows = [{"pair": 0, "method": "ours", "chosen_first": True, "correct": True},
            {"pair": 0, "method": "ours", "chosen_first": False, "correct": True},
            {"pair": 0, "method": "generic", "chosen_first": True, "correct": False},
            {"pair": 0, "method": "generic", "chosen_first": False, "correct": True},
            {"pair": 0, "method": "rubric", "correct": 0.5}]
    text = build_report(rows, "j", 1)
    assert "| ours | **1.000**" in text and "ours − generic: +0.500" in text


async def test_mind_reader_metrics():
    import json
    from types import SimpleNamespace
    from storybench.config import ModelSpec
    from storybench.stages.mind import read_mind

    class Fake:
        async def complete(self, req):
            prompt = req["body"]["prompt"]
            if "Predictions at each break" in prompt:
                return SimpleNamespace(text=json.dumps({"matches": [{"break": b, "option": 1 if b % 2 else 3}
                                                                    for b in range(1, 5)]}))
            if prompt.rstrip().endswith("(how much you enjoyed reading it)}") or "The story has ended" in prompt.split("Here is the final part")[-1]:
                return SimpleNamespace(text=json.dumps({"answered": ["q"], "revised": "",
                    "surprises": [{"what": "x", "setup": "the old keeper climbed the stairs again"},
                                  {"what": "y", "setup": "never written anywhere"}], "engagement": 4}))
            return SimpleNamespace(text=json.dumps({"predictions": [{"what": "a", "p": 50}, {"what": "b", "p": 25},
                                                                    {"what": "something else", "p": 25}],
                                                    "concern": 5, "characters": [{"name": "K", "unaware_of": "z"}],
                                                    "new_questions": ["q"], "answered": [], "revised": "yes"}))

    m = ModelSpec(id="c", slug="c", family="anthropic", open_weight=False, backend="claude")
    text = "\n\n".join(f"Paragraph {i}: the old keeper climbed the stairs again and looked out." for i in range(10))
    r = await read_mind(Fake(), m, m, {"story_id": "s", "text": text})
    assert r["parts"] == 5
    # breaks 1,3 matched option 1 (p .5 -> 1 bit); breaks 2,4 matched "something else" (.25 -> 2 bits)
    assert abs(r["surprise_bits"] - 1.5) < 1e-9
    assert r["n_surprises"] == 2 and r["n_earned"] == 1 and r["earned_share"] == 0.5
    assert abs(r["interest"] - 0.75) < 1e-9 and r["tom_revisions"] == 4 and r["dramatic_irony"] == 1


async def test_judge_prompt_is_selectable_and_shared_with_validation(tmp_path, monkeypatch):
    from storybench import runs
    from storybench.config import Manifest, load_registry
    from storybench.llm.client import Completion
    from storybench.stages.judge import JUDGE_PROMPTS, run_judging
    from storybench.validate.baselines import pairwise_request

    monkeypatch.setattr(runs, "DATA", tmp_path)
    stories = [{**_story(w, "open-door", 0), "family": f, "track": "flash", "status": "ok", "title": "T", "words": 9}
               for w, f in (("w1", "openai"), ("w2", "google"))]
    runs.write_jsonl(runs.run_dir("t") / "stories.jsonl", stories)
    sent = []

    class Client:
        async def complete(self, request):
            sent.append(request)
            return Completion("WINNER: A", "stop", None, None, {}, False, {})

    judge = "claude-sonnet-5.5-cli"
    assert Manifest(run_id="t", prompt_set="pilot").judge_prompt == "v2"
    for version in JUDGE_PROMPTS:
        sent.clear()
        rows = await run_judging(Manifest(run_id="t", prompt_set="pilot", judges=[judge], judge_prompt=version),
                                 Client(), progress=lambda *_: None)
        assert {r["judge_prompt"] for r in rows} == {version} and len(rows) == 2
        # validation must test exactly what the pipeline sends (same request = same cache entry)
        body = [f"{s['title']}\n\n{s['text']}".strip() for s in stories]
        method = "ours" if version == "v1" else version
        assert pairwise_request(load_registry()[judge], method, "A story about a door.", *body) in sent


async def test_reader_v2_and_continuity_stages_reach_the_report(tmp_path, monkeypatch):
    """Both stages on a stand-in model: rows are written and show up in the report."""
    import json
    from types import SimpleNamespace
    from storybench import report, runs
    from storybench.config import Manifest
    from storybench.stages.continuity import run_continuity
    from storybench.stages.read import run_reading
    monkeypatch.setattr(runs, "DATA", tmp_path)
    paras = [f"Paragraph number {i} says the red key lay under the old stone step." for i in range(1, 7)]
    text = "\n\n".join(paras)
    runs.write_jsonl(runs.run_dir("t") / "stories.jsonl", [
        {"story_id": f"p-{w}", "writer": w, "family": w, "prompt_id": "p", "sample_idx": 0, "track": "flash", "title": "T",
         "text": text, "words": len(text.split()), "status": "ok"} for w in ("w1", "w2")])

    class Stub:
        async def complete(self, request):
            ask = json.dumps(request)
            if "continuity errors" in ask:
                out = {"errors": [{"first": paras[0], "second": paras[3], "why": "x", "severity": 4}]}
            elif "changed_lines" in ask:
                out = {"changed_lines": [paras[0]], "surprise": 3, "reinterpretation": 3, "coherence": 4}
            elif "turn" in ask:
                out = {"checks": [{"line": 1, "turn": paras[5], "valid": True}]}
            else:
                out = {"stakes": 2, "confidence": 50, "questions": []}
            return SimpleNamespace(text=json.dumps(out))
    m = Manifest(run_id="t", prompt_set="pilot", readers=["claude-sonnet-5.5-cli"], verifier="claude-opus-5.5-cli",
                 continuity_checkers=["claude-sonnet-5.5-cli"], controls_per_prompt=0)
    reads = await run_reading(m, Stub(), progress=lambda *_: None)
    assert [r.get("accepted_lines") for r in reads] == [1.0, 1.0], reads
    found = await run_continuity(m, Stub(), progress=lambda *_: None)
    assert [r["severity"] for r in found] == [4.0, 4.0]
    text = report.build("t")
    assert "accepted_lines" in text and "| w1 | 4.00 (4.00-4.00) | 1.00 (1.00-1.00) | 1.00 | 1 |" in text


async def test_originality_stage_ranks_the_odd_writer_and_filters_broken_stories(tmp_path, monkeypatch):
    import json
    import re
    from types import SimpleNamespace
    from storybench import runs
    from storybench.config import Manifest
    from storybench.stages.originality import plan_triplets, report, run_originality, sound_stories
    monkeypatch.setattr(runs, "DATA", tmp_path)
    stories = [{"story_id": f"{p}-{w}", "writer": w, "family": w, "prompt_id": p, "sample_idx": 0, "track": "flash",
                "title": "", "text": "odd tale" if w == "odd" else "usual tale", "words": 2, "status": "ok"}
               for p in "pq" for w in ("odd", "w1", "w2", "w3")]
    runs.write_jsonl(runs.run_dir("t") / "stories.jsonl", stories)
    plan = plan_triplets(stories, 6)
    assert len(plan) == 12 and all(len({s["writer"] for s in t}) == 3 and len({s["prompt_id"] for s in t}) == 1 for t in plan)
    counts = [sum(s["story_id"] in (a["story_id"], b["story_id"]) for _, a, b in plan) for s in stories]
    assert max(counts) - min(counts) <= 1

    class Stub:
        async def complete(self, request):
            a = re.search(r"=== STORY A ===\\n(\w+)", json.dumps(request))[1]
            return SimpleNamespace(text=f"WINNER: {'B' if a == 'odd' else 'A'}")
    m = Manifest(run_id="t", prompt_set="pilot", originality_judges=["claude-sonnet-5.5-cli"], originality_triplets=6)
    rows = await run_originality(m, Stub(), progress=lambda *_: None)
    assert sound_stories("t") is None and "checks not run" in "".join(report(rows))
    runs.write_jsonl(runs.run_dir("t") / "continuity.jsonl", [
        {"story_id": s["story_id"], "parsed": True, "severity": 4.0 if s["story_id"] == "p-odd" else 0.0} for s in stories])
    runs.write_jsonl(runs.run_dir("t") / "judgments.jsonl", [
        {"story_a": f"{p}-{x}", "story_b": f"{p}-w3", "verdict": "A"} for p in "pq" for x in ("odd", "w1", "w2")])
    sound = sound_stories("t")
    assert sound == {"q-odd", "p-w1", "q-w1", "p-w2", "q-w2"}
    table = [r for r in report(rows, sound) if r.startswith("| ")][1:]
    assert table[0].startswith("| odd | 0.00 (0.00-0.00), 2 stories | 0.00 (0.00-0.00), 1 stories")
    assert any(r.startswith("| w3") and r.endswith("| – |") for r in table)
