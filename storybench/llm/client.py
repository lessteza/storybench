"""Async chat client for OpenRouter and local Ollama, with caching, retries and call records."""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from dataclasses import dataclass

import httpx
from tenacity import AsyncRetrying, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from storybench.config import ModelSpec
from storybench.llm.cache import Cache, request_key

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"
OLLAMA_DEFAULT_CTX = 8192


class TransientError(Exception):
    pass


class UsageLimitError(RuntimeError):
    """A plan's usage limit was hit. Later calls to that backend fail fast; re-run after reset."""


USAGE_LIMIT_MARKERS = ("hit your", "usage limit", "requires usage credits", "limit · resets")


@dataclass
class Completion:
    text: str
    finish_reason: str | None
    provider: str | None
    generation_id: str | None
    usage: dict
    cached: bool
    raw: dict


def build_request(
    model: ModelSpec,
    messages: list[dict],
    *,
    max_tokens: int,
    temperature: float | None = None,
    seed: int | None = None,
    json_mode: bool = False,
    sample_idx: int = 0,
    attempt: int = 0,
) -> dict:
    """The full request description. Everything in it is part of the cache key.

    `sample_idx` and `attempt` are not sent to the API; they make repeated samples of the
    same prompt distinct cache entries.
    """
    if model.backend == "codex":
        # Codex CLI (ChatGPT plan). Single-turn: a conversation is flattened into one prompt.
        # No temperature, seed or max_tokens control; recorded as such.
        body = {"model": model.slug, "prompt": flatten(messages), "json": json_mode,
                "reasoning_effort": model.options.get("reasoning_effort", "medium")}
        return {"backend": "codex", "body": body, "sample_idx": sample_idx, "attempt": attempt}
    if model.backend == "claude":
        # Claude Code CLI (Claude plan), with its agent prompt replaced and all tools off.
        system = next((m["content"] for m in messages if m["role"] == "system"), CLAUDE_SYSTEM)
        rest = [m for m in messages if m["role"] != "system"]
        body = {"model": model.slug, "system": system, "prompt": flatten(rest), "json": json_mode,
                "effort": model.options.get("effort", "medium")}
        if model.options.get("agent_prompt"):  # keep Claude Code's own agent instructions
            body["system"] = None
        return {"backend": "claude", "body": body, "sample_idx": sample_idx, "attempt": attempt}
    if model.backend == "ollama":
        options = {"num_ctx": OLLAMA_DEFAULT_CTX, "num_predict": max_tokens, **model.options}
        if temperature is not None:
            options["temperature"] = temperature
        if seed is not None:
            options["seed"] = seed
        body: dict = {"model": model.slug, "messages": messages, "stream": False, "options": options}
        if json_mode:
            body["format"] = "json"
    else:
        body = {"model": model.slug, "messages": messages, "max_tokens": max_tokens}
        if temperature is not None:
            body["temperature"] = temperature
        if seed is not None:
            body["seed"] = seed
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        body.update(model.params)
        provider: dict = {"allow_fallbacks": False, "require_parameters": True}
        if model.provider:
            provider["order"] = [model.provider]
        body["provider"] = provider
    return {"backend": model.backend, "body": body, "sample_idx": sample_idx, "attempt": attempt}


def flatten(messages: list[dict]) -> str:
    """Render a chat as one prompt, for single-turn backends."""
    if len(messages) == 1:
        return messages[0]["content"]
    parts = []
    for m in messages:
        label = {"system": "INSTRUCTIONS", "user": "USER", "assistant": "YOUR EARLIER ANSWER"}[m["role"]]
        parts.append(f"[{label}]\n{m['content']}")
    parts.append("[TASK]\nRespond to the last USER message only.")
    return "\n\n".join(parts)


CLAUDE_SYSTEM = "You are a helpful assistant."

CODEX_PREAMBLE = ("You are being used as a plain text model, not a coding agent. Do not run commands, "
                  "read or write files, or use tools. Answer the request below directly.\n\n")


class LLMClient:
    def __init__(self, cache: Cache, api_key: str | None, *, concurrency: int = 8,
                 transport: httpx.AsyncBaseTransport | None = None, timeout: float = 900.0):
        self.cache = cache
        self.api_key = api_key
        self._sem = {"openrouter": asyncio.Semaphore(concurrency),
                     "ollama": asyncio.Semaphore(1),          # one local model at a time
                     "codex": asyncio.Semaphore(4),
                     "claude": asyncio.Semaphore(4)}
        self._http = httpx.AsyncClient(timeout=timeout, transport=transport)
        self.limited: dict[str, str] = {}  # backend -> usage-limit message

    async def aclose(self) -> None:
        await self._http.aclose()

    def is_cached(self, request: dict) -> bool:
        return self.cache.get(request_key(request)) is not None

    async def complete(self, request: dict) -> Completion:
        key = request_key(request)
        backend = request.get("backend", "openrouter")
        if (hit := self.cache.get(key)) is not None:
            return _parse(hit, backend, cached=True)
        if backend in self.limited:
            raise UsageLimitError(self.limited[backend])
        if backend == "openrouter" and not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set (environment or .env)")

        async with self._sem[backend]:
            async for attempt in AsyncRetrying(
                retry=retry_if_exception(lambda e: isinstance(e, (TransientError, httpx.TransportError))),
                wait=wait_exponential_jitter(multiplier=2, max=120),
                stop=stop_after_attempt(8),
                reraise=True,
            ):
                with attempt:
                    try:
                        raw = await self._post(backend, request["body"])
                    except RuntimeError as e:
                        if any(m in str(e).lower() for m in USAGE_LIMIT_MARKERS):
                            self.limited[backend] = str(e)
                            raise UsageLimitError(str(e)) from e
                        raise
        self.cache.put(key, request, raw)
        return _parse(raw, backend, cached=False)

    async def _post(self, backend: str, body: dict) -> dict:
        if backend == "codex":
            return await _codex(body)
        if backend == "claude":
            return await _claude(body)
        if backend == "ollama":
            resp = await self._http.post(OLLAMA_URL, json=body)
        else:
            resp = await self._http.post(
                OPENROUTER_URL,
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}", "X-Title": "story-bench"},
            )
        if resp.status_code in (408, 429) or resp.status_code >= 500:
            raise TransientError(f"HTTP {resp.status_code}: {resp.text[:300]}")
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:1000]}")
        data = resp.json()
        if "error" in data and not data.get("choices") and not data.get("message"):
            code = data["error"].get("code") if isinstance(data["error"], dict) else None
            if code in (408, 429) or (isinstance(code, int) and code >= 500):
                raise TransientError(str(data["error"]))
            raise RuntimeError(str(data["error"]))
        return data


async def _codex(body: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="storybench-codex-") as tmp:
        out = Path(tmp) / "last.txt"
        cmd = ["codex", "exec", "-m", body["model"], "--skip-git-repo-check", "-s", "read-only",
               "--ephemeral", "--ignore-user-config", "--ignore-rules",
               "-c", f"model_reasoning_effort={body['reasoning_effort']}", "-o", str(out), "-"]
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=tmp, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        log, _ = await proc.communicate((CODEX_PREAMBLE + body["prompt"]).encode())
        log_text = log.decode(errors="replace")
        if proc.returncode != 0 or not out.exists():
            tail = log_text[-600:]
            if any(k in tail.lower() for k in ("rate limit", "429", "timeout", "temporarily", "overloaded")):
                raise TransientError(tail)
            raise RuntimeError(f"codex exit {proc.returncode}: {tail}")
        text = out.read_text()
    tokens = None
    lines = log_text.strip().splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "tokens used" and i + 1 < len(lines):
            tokens = int(lines[i + 1].replace(",", "").strip() or 0)
    return {"text": text, "tokens_used": tokens}


async def _claude(body: dict) -> dict:
    import json as _json
    with tempfile.TemporaryDirectory(prefix="storybench-claude-") as tmp:
        cmd = ["claude", "-p", "--model", body["model"]]
        if body["system"] is not None:
            cmd += ["--system-prompt", body["system"]]
        cmd += ["--tools", "", "--strict-mcp-config", "--setting-sources", "",
               "--no-session-persistence", "--output-format", "json", "--effort", body["effort"]]
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=tmp, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await proc.communicate(body["prompt"].encode())
    try:
        data = _json.loads(out.decode(errors="replace"))
    except ValueError:
        raise RuntimeError(f"claude exit {proc.returncode}: {err.decode(errors='replace')[-600:]}")
    if data.get("is_error"):
        msg = str(data.get("result"))
        if any(k in msg.lower() for k in ("rate limit", "overloaded", "429", "timeout")):
            raise TransientError(msg)
        raise RuntimeError(f"claude: {msg}")
    return {"text": data.get("result", ""), "stop_reason": data.get("stop_reason"),
            "usage": data.get("usage") or {}, "model_usage": data.get("modelUsage") or {}}


def _parse(raw: dict, backend: str, *, cached: bool) -> Completion:
    if backend == "claude":
        return Completion(text=raw.get("text", ""), finish_reason=raw.get("stop_reason"),
                          provider="claude-cli", generation_id=None, usage=raw.get("usage", {}),
                          cached=cached, raw=raw)
    if backend == "codex":
        return Completion(text=raw.get("text", ""), finish_reason="stop", provider="codex",
                          generation_id=None, usage={"total_tokens": raw.get("tokens_used")},
                          cached=cached, raw=raw)
    if backend == "ollama":
        return Completion(
            text=(raw.get("message") or {}).get("content") or "",
            finish_reason=raw.get("done_reason"),
            provider="ollama",
            generation_id=None,
            usage={"prompt_tokens": raw.get("prompt_eval_count"),
                   "completion_tokens": raw.get("eval_count"),
                   "seconds": round((raw.get("total_duration") or 0) / 1e9, 2)},
            cached=cached,
            raw=raw,
        )
    choice = (raw.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    return Completion(
        text=msg.get("content") or "",
        finish_reason=choice.get("finish_reason"),
        provider=raw.get("provider"),
        generation_id=raw.get("id"),
        usage=raw.get("usage") or {},
        cached=cached,
        raw=raw,
    )
