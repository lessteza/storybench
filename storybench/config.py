"""Registry, prompt sets, track templates and run manifests."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

Role = Literal["writer", "judge", "reader", "summarizer"]


class ModelSpec(BaseModel):
    id: str
    slug: str
    family: str
    open_weight: bool
    provider: str | None = None
    backend: Literal["openrouter", "ollama", "codex", "claude"] = "openrouter"
    roles: list[Role] = Field(default_factory=list)
    params: dict = Field(default_factory=dict)  # extra request params (e.g. reasoning)
    options: dict = Field(default_factory=dict)  # ollama runtime options (num_ctx, ...)


class Prompt(BaseModel):
    id: str
    category: str
    text: str
    checks: list[dict] = Field(default_factory=list)


class Track(BaseModel):
    """How a prompt is turned into a writing request. The template hash versions it."""

    name: str
    target_words: int
    max_tokens: int
    template: str

    def render(self, prompt: Prompt) -> str:
        return self.template.format(prompt=prompt.text.strip(), words=f"{self.target_words:,}")

    @property
    def version(self) -> str:
        h = hashlib.sha256(f"{self.target_words}|{self.template}".encode()).hexdigest()
        return h[:12]


WRITE_TEMPLATE = (
    "Write a short story of about {words} words.\n\n"
    "Prompt: {prompt}\n\n"
    "Output only the story: its title on the first line, then the story. "
    "No preamble, notes or commentary."
)

LONG_TEMPLATE = (
    "Write a long story of about {words} words.\n\n"
    "Prompt: {prompt}\n\n"
    "Output only the story: its title on the first line, then the story. "
    "Use a line with three asterisks (***) between scenes. "
    "No preamble, notes or commentary."
)

TRACKS: dict[str, Track] = {
    "flash": Track(name="flash", target_words=1000, max_tokens=16000, template=WRITE_TEMPLATE),
    "long": Track(name="long", target_words=7000, max_tokens=48000, template=LONG_TEMPLATE),
    "curve-300": Track(name="curve-300", target_words=300, max_tokens=8000, template=WRITE_TEMPLATE),
    "local-500": Track(name="local-500", target_words=500, max_tokens=1500, template=WRITE_TEMPLATE),
    "curve-3000": Track(name="curve-3000", target_words=3000, max_tokens=24000, template=WRITE_TEMPLATE),
}


class TrackPlan(BaseModel):
    track: str
    prompts: list[str] | Literal["all"] = "all"
    categories: list[str] | None = None  # filter by prompt category
    exclude_categories: list[str] = Field(default_factory=list)
    samples: int = 1


class Manifest(BaseModel):
    run_id: str
    prompt_set: str
    writers: list[str] = Field(default_factory=list)
    plans: list[TrackPlan] = Field(default_factory=list)
    concurrency: int = 8
    judges: list[str] = Field(default_factory=list)
    judge_prompt: Literal["v1", "v2", "v3"] = "v2"  # see stages/judge.py; v2 chosen 2026-12-22
    readers: list[str] = Field(default_factory=list)
    reader_version: Literal["v1", "v2"] = "v2"  # see stages/read.py; v2 adopted 2026-12-22 (E8)
    continuity_checkers: list[str] = Field(default_factory=list)  # look for contradictions in each story
    originality_judges: list[str] = Field(default_factory=list)  # which of two stories is closer to a third
    originality_triplets: int = 30  # questions per prompt and judge
    verifier: str | None = None  # checks reinterpretation claims; None = skip
    summarizers: list[str] = Field(default_factory=list)  # novelty: one per family
    controls_per_prompt: int = 2  # stories per prompt turned into negative controls
    # exclude_any: a judge never sees a pair involving its own family.
    # exclude_within: a judge skips only pairs where BOTH writers are its family, so
    #   cross-family pairs are judged by both families and self-preference can be measured.
    family_rule: Literal["exclude_any", "exclude_within"] = "exclude_any"
    # transform runs: stories are rewrites of another run's stories (see stages/transform.py)
    source_run: str | None = None
    transform: Literal["plain"] | None = None
    rewriter: str | None = None
    checker: str | None = None  # checks each rewrite kept the content; use another family
    mind_reader: str | None = None  # belief-tracking reader (stages/mind.py)
    mind_grader: str | None = None  # grades its predictions against what happened


def load_registry(directory: Path | None = None) -> dict[str, ModelSpec]:
    """All models from every registry/*.yaml file (models.yaml, local.yaml, ...)."""
    out: dict[str, ModelSpec] = {}
    for path in sorted((directory or ROOT / "registry").glob("*.yaml")):
        for m in yaml.safe_load(path.read_text())["models"]:
            if m["id"] in out:
                raise ValueError(f"duplicate model id {m['id']} in {path}")
            out[m["id"]] = ModelSpec(**m)
    return out


def load_prompts(prompt_set: str) -> dict[str, Prompt]:
    path = ROOT / "prompts" / prompt_set / "prompts.yaml"
    raw = yaml.safe_load(path.read_text())
    return {p["id"]: Prompt(**p) for p in raw["prompts"]}


def load_manifest(path: Path) -> Manifest:
    return Manifest(**yaml.safe_load(Path(path).read_text()))


def select_prompts(plan: TrackPlan, prompts: dict[str, Prompt]) -> list[Prompt]:
    chosen = list(prompts.values()) if plan.prompts == "all" else [prompts[p] for p in plan.prompts]
    if plan.categories is not None:
        chosen = [p for p in chosen if p.category in plan.categories]
    return [p for p in chosen if p.category not in plan.exclude_categories]


def api_key() -> str | None:
    """Read OPENROUTER_API_KEY from the environment, or from .env at the repo root."""
    if key := os.environ.get("OPENROUTER_API_KEY"):
        return key
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("OPENROUTER_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None
