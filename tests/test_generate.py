"""Offline end-to-end test: a fake OpenRouter answers, the cache replays on re-run."""

import json

import httpx
import pytest

import storybench.stages.generate as gen
from storybench.config import Manifest, TrackPlan
from storybench.llm.cache import Cache
from storybench.llm.client import LLMClient


def fake_transport(calls):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        assert body["provider"]["allow_fallbacks"] is False
        assert "sample_idx" not in body
        text = f"The Title\n\nA story by {body['model']} number {len(calls)}."
        return httpx.Response(200, json={
            "id": f"gen-{len(calls)}", "provider": "FakeProvider",
            "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
        })
    return httpx.MockTransport(handler)


@pytest.fixture
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "DATA", tmp_path)
    return tmp_path


async def test_generate_and_replay(tmp_data):
    manifest = Manifest(run_id="t", prompt_set="pilot", writers=["claude-fable-5.2", "llama-3.3-70b"],
                        plans=[TrackPlan(track="flash", prompts=["trap-lighthouse", "open-door"], samples=3)])
    calls = []
    cache = Cache(tmp_data / "cache.sqlite")
    client = LLMClient(cache, "test-key", transport=fake_transport(calls))
    out = await gen.run_generation(manifest, client, progress=lambda *_: None)
    stories = [json.loads(l) for l in open(out / "stories.jsonl")]
    assert len(stories) == 12 and len(calls) == 12
    assert len({s["text"] for s in stories}) == 12          # samples are distinct requests
    assert all(s["title"] == "The Title" and s["status"] == "ok" for s in stories)

    # Re-run: everything comes from the cache, no new calls.
    await gen.run_generation(manifest, client, progress=lambda *_: None)
    assert len(calls) == 12
    lock = json.load(open(out / "manifest.lock.json"))
    assert lock["stories"] == 12 and lock["errors"] == []
    await client.aclose()


def test_pilot_manifest_plans():
    from storybench.config import load_manifest, ROOT
    jobs = gen.plan_jobs(load_manifest(ROOT / "runs" / "pilot.yaml"))
    assert len({j.story_id for j in jobs}) == len(jobs)


def test_split_title():
    assert gen.split_title("# Salt\n\nBody here.") == ("Salt", "Body here.")
    assert gen.split_title("**Salt**\nBody") == ("Salt", "Body")
