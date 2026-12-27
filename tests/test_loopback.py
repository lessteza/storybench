"""E69. Fail closed without starting Ollama or using network access."""

import json

import pytest

from storybench.validate import leads, loopback as local
from storybench.validate.trajectory_packets import packets


def tag():
    return {"name": local.MODEL, "digest": local.WEIGHTS}


def reply():
    return {"model": local.MODEL, "done": True, "done_reason": "stop",
            "prompt_eval_count": 20, "message": {"content": "{}"}}


def test_local_only_exact_digest_and_no_cloud_alias():
    assert local.URL == "http://127.0.0.1:11434"
    local.verify([tag()])
    for wrong in ([], [tag(), tag()], [tag() | {"name": "unknown"}], [tag() | {"digest": ""}],
                  [tag() | {"remote_host": "example.org"}], [tag() | {"remote_model": "x"}]):
        with pytest.raises(ValueError):
            local.verify(wrong)


@pytest.mark.parametrize("bad", [{"done": False}, {"model": "other"}, {"done_reason": "length"},
                                 {"message": {"thinking": "active"}}, {"prompt_eval_count": 0},
                                 {"prompt_eval_count": local.CTX-local.OUTPUT}])
def test_unexpected_or_truncated_response_rejected(bad):
    local.validate_response(reply())
    with pytest.raises(ValueError):
        local.validate_response(reply() | bad)


async def test_replay_cannot_send_and_checks_prompt_and_model(tmp_path, monkeypatch):
    s = local.LocalStudy(root=tmp_path, live=False)
    rows = {0: {"x": ["short"]}}
    token = next(iter(next(packets("demo", rows, 1))))
    async def blocked(*args):
        pytest.fail("Unexpected inference")
    monkeypatch.setattr(s, "post", blocked)
    async def run(question="q"):
        return await s.batch("demo", rows, question, leads.Effect, size=8)
    with pytest.raises(FileNotFoundError):
        await run()
    body = local.body({token: ["short"]}, "q", leads.Effect)
    assert body["options"]["temperature"] == 0 and not body["think"]
    raw = reply() | {"message": {"content": json.dumps({token: {"effect": "I"}})},
                     "eval_count": 1, "total_duration": 1}
    path = tmp_path / "demo" / "000.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"weights": local.WEIGHTS, "request": local.digest([local.WEIGHTS, body]),
                                "response": raw}))
    assert await run() == {0: {"x": {"effect": "I"}}}
    with pytest.raises(ValueError, match="Changed local input"):
        await run("different")


async def test_local_seeded_packets_cap_at_eight(tmp_path, monkeypatch):
    s = local.LocalStudy(root=tmp_path, live=True)
    seen = []
    async def mock(request):
        keys = request["format"]["required"]
        seen.append(len(keys))
        return reply() | {"message": {"content": json.dumps({k: {"effect": "S"} for k in keys})},
                          "eval_count": 1, "total_duration": 1}
    monkeypatch.setattr(s, "post", mock)
    rows = {i: {"a": "left", "b": "right"} for i in range(9)}
    out = await s.batch("test", rows, "question", leads.Effect, size=16)
    assert seen == [8, 1, 8, 1] and set(out) == set(rows)
