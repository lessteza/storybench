"""Stage: generate stories for every (writer, track, prompt, sample) in a manifest."""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from storybench.config import (
    DATA, TRACKS, Manifest, ModelSpec, Prompt, Track, load_prompts, load_registry, select_prompts,
)
from storybench.llm.client import Completion, LLMClient, build_request
from storybench.llm.cache import request_key


@dataclass(frozen=True)
class Job:
    writer: ModelSpec
    track: Track
    prompt: Prompt
    sample_idx: int

    @property
    def story_id(self) -> str:
        return f"{self.writer.id}__{self.track.name}__{self.prompt.id}__s{self.sample_idx:02d}"

    def request(self) -> dict:
        messages = [{"role": "user", "content": self.track.render(self.prompt)}]
        return build_request(self.writer, messages, max_tokens=self.track.max_tokens,
                             sample_idx=self.sample_idx)


def plan_jobs(manifest: Manifest) -> list[Job]:
    registry = load_registry()
    prompts = load_prompts(manifest.prompt_set)
    unknown = [w for w in manifest.writers if w not in registry]
    if unknown:
        raise ValueError(f"writers not in registry: {unknown}")
    jobs = []
    for plan in manifest.plans:
        track = TRACKS[plan.track]
        for prompt in select_prompts(plan, prompts):
            for w in manifest.writers:
                for s in range(plan.samples):
                    jobs.append(Job(registry[w], track, prompt, s))
    return jobs


_TITLE_RE = re.compile(r"^\s*(#+\s*|\*\*)?(?P<t>.+?)(\*\*)?\s*$")


def split_title(text: str) -> tuple[str, str]:
    lines = text.strip().splitlines()
    if not lines:
        return "", ""
    m = _TITLE_RE.match(lines[0])
    title = (m.group("t") if m else lines[0]).strip().strip('"')
    return title, "\n".join(lines[1:]).strip()


def classify(c: Completion) -> str:
    """ok | truncated | empty. Refusals are detected later by a classifier, not here."""
    if not c.text.strip():
        return "empty"
    if c.finish_reason == "length":
        return "truncated"
    return "ok"


def story_record(job: Job, c: Completion) -> dict:
    title, body = split_title(c.text)
    return {
        "story_id": job.story_id,
        "writer": job.writer.id,
        "family": job.writer.family,
        "open_weight": job.writer.open_weight,
        "track": job.track.name,
        "track_version": job.track.version,
        "target_words": job.track.target_words,
        "prompt_id": job.prompt.id,
        "category": job.prompt.category,
        "sample_idx": job.sample_idx,
        "title": title,
        "text": body,
        "words": len(body.split()),
        "status": classify(c),
        "finish_reason": c.finish_reason,
        "provider": c.provider,
        "generation_id": c.generation_id,
        "usage": c.usage,
        "request_key": request_key(job.request()),
    }


async def run_generation(manifest: Manifest, client: LLMClient, *, progress=print) -> Path:
    # grouped by writer, so a local server keeps one model loaded at a time
    jobs = sorted(plan_jobs(manifest), key=lambda j: (j.writer.id, j.story_id))
    out_dir = DATA / "runs" / manifest.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    errors: list[dict] = []
    done = 0

    async def one(job: Job) -> None:
        nonlocal done
        try:
            c = await client.complete(job.request())
            records.append(story_record(job, c))
        except Exception as e:  # recorded, the run continues; a re-run retries only these
            errors.append({"story_id": job.story_id, "error": f"{type(e).__name__}: {e}"})
        done += 1
        if done % 25 == 0 or done == len(jobs):
            progress(f"  {done}/{len(jobs)} done, {len(errors)} errors")

    progress(f"{manifest.run_id}: {len(jobs)} stories planned")
    started = time.time()
    await asyncio.gather(*(one(j) for j in jobs))

    records.sort(key=lambda r: r["story_id"])
    with open(out_dir / "stories.jsonl", "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    lock = {
        "run_id": manifest.run_id,
        "manifest": manifest.model_dump(),
        "git_sha": _git_sha(),
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seconds": round(time.time() - started, 1),
        "planned": len(jobs),
        "stories": len(records),
        "errors": errors,
        "status_counts": _count(records, "status"),
        "providers": _count(records, "provider"),
        "track_versions": {t.name: t.version for t in TRACKS.values()},
    }
    (out_dir / "manifest.lock.json").write_text(json.dumps(lock, indent=2, ensure_ascii=False))
    return out_dir


def _count(records: list[dict], field: str) -> dict:
    out: dict = {}
    for r in records:
        out[str(r[field])] = out.get(str(r[field]), 0) + 1
    return out


def _git_sha() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              cwd=DATA.parent, check=True).stdout.strip()
    except Exception:
        return None
