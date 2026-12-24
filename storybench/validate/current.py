"""Current models: do model judges rank them as people do? (plan: research/plan-2026-12-24.md, E36)

Stories and ranking: a clone of github.com/lechmazur/writing. People's scores: lmarena-ai/leaderboard-dataset. No story text is stored in the repository.
"""

from __future__ import annotations

import asyncio
import math
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.runs import read_jsonl, write_jsonl
from storybench.stages.judge import parse_winner
from storybench.validate import arena, meaning
from storybench.validate.faceoff import pairwise_request

DATE, PAIRS = "2026-12-23", 700
# folder with stories: (name in their table, name on Arena)
STORIES = {
    "claude-fable-5-2-high": ("Claude Fable 5.2 (high)", "Claude Fable 5.2 (Max)"), "claude-opus-5-5-high": ("Claude Opus 5.5 (high)", "Claude Opus 5.5 (High)"),
    "deepseek-v4-pro-high": ("DeepSeek V4 Pro (high)", "DeepSeek-V4-Pro (High, 20260813)"), "ernie-5.1": ("Baidu Ernie 5.1", "ERNIE 5.1"),
    "gemini-3.8-flash-high": ("Gemini 3.8 Flash (high)", "Gemini 3.8 Flash (High)"), "gemini-4-argon-high": ("Gemini 4 Argon (high)", "Gemini 4 Argon (High)"),
    "gemini-4-carbon-high": ("Gemini 4 Carbon (high)", "Gemini 4 Carbon (High)"), "gemma-4-31b-it-reasoning": ("Gemma 4 31B Reasoning", "Gemma 4 31B"),
    "glm-5.3": ("GLM-5.3 (max)", "GLM-5.3 (Max)"), "gpt-6.3-astra-high": ("GPT-6.3 Astra (high)", "GPT-6.3 Astra (Max)"),
    "gpt-oss-120b": ("GPT-OSS-120B", "gpt-oss-120b"), "grok-4.7-high": ("Grok 4.7 (high)", "Grok 4.7 (xHigh)"),
    "kimi-k3.1-pro-high": ("Kimi K3.1 Pro (high)", "Kimi K3.1 Pro (Max)"), "mimo-v2.6-pro": ("Xiaomi MiMo V2.6 Pro (thinking)", "MiMo-V2.6-Pro"),
    "minimax-m3": ("MiniMax-M3", "MiniMax-M3"), "minimax-m4-high": ("MiniMax M4 (high)", "MiniMax-M4"), "mistral-5-flash-high": ("Mistral 5 Flash (high)", "Mistral 5 Flash (max)"),
    "mistral-large-4-high": ("Mistral Large 4 (high)", "Mistral Large 4"), "mistral-medium-3.5": ("Mistral Medium 3.5", "Mistral Medium 3.5"),
    "muse-spark-1.3-high": ("Muse Spark 1.3 (high)", "Muse Spark 1.3 (Max)"), "muse-wonder-high": ("Muse Wonder (high)", "Muse Wonder (Max)"),
    "qwen3.8-27b": ("Qwen3.8-27B", "Qwen3.8-27B"), "step-5-preview-high": ("Step 5 Preview (high)", "Step 5 Preview"),
}
# the rest of their table that Arena has scored
TABLE_ONLY = {
    "GPT-6.2 Astra (high)": "GPT-6.2 Astra (Max)", "Claude Fable 5.1 (high)": "Claude Fable 5.1 (Max)", "Claude Opus 5 (high)": "Claude Opus 5 (High)",
    "Claude Opus 5 (xhigh)": "Claude Opus 5 (Max)", "GPT-6 Astra (high)": "GPT-6 Astra (Max)", "Claude Fable 5 (high)": "Claude Fable 5 (High)",
    "GPT-5.6 Sol (xhigh)": "GPT-5.6 Sol (xHigh)", "GPT-5.5 (xhigh)": "GPT-5.5 (High)", "Kimi K3": "Kimi K3 (Max)", "GPT-5.4 (medium)": "GPT-5.4", "GPT-5.4 (xhigh)": "GPT-5.4 (High)",
    "Claude Opus 4.7 (high)": "Claude Opus 4.7 (High)", "Claude Sonnet 4.6 Thinking 16K": "Claude Sonnet 4.6", "Claude Opus 4.6 Thinking 16K": "Claude Opus 4.6 (High)",
    "Claude Opus 4.8 (high)": "Claude Opus 4.8 (High)", "Muse Spark 1.1 (high)": "Muse Spark 1.1", "GLM-5.2 (max)": "GLM-5.2 (Max)", "GPT-5.2 (medium)": "GPT-5.2", "Qwen 3.8 Max": "Qwen3.8-Max",
    "Kimi K2.6": "Kimi K2.6", "Muse Spark 1.2 (high)": "Muse Spark 1.2 (xHigh)", "Mistral Medium 3.1": "Mistral Medium 3.1 (2508)", "DeepSeek V4 Pro Preview": "DeepSeek-V4-Pro Preview (High)",
    "Xiaomi MiMo V2.5 Pro": "MiMo-V2.5-Pro", "Qwen 3 Max Preview": "Qwen3-Max-Preview", "Gemini 3.7 Flash (high)": "Gemini 3.7 Flash (High)", "Qwen 3.6 Max Preview": "Qwen3.6-Max-Preview",
    "GLM-5.1": "GLM-5.1", "Kimi K2.5 Thinking": "Kimi K2.5 (Thinking)", "Xiaomi MiMo V2 Pro": "MiMo-V2-Pro", "Mistral Large 3": "Mistral Large 3", "ByteDance Seed2.0 Pro": "Dola Seed 2.0 Pro",
    "Gemini 3.5 Flash": "Gemini 3.5 Flash (High)", "Gemini 3.1 Pro Preview": "Gemini 3.1 Pro Preview", "Qwen 3.6 Plus": "Qwen3.6-Plus", "Qwen 3.7 Max": "Qwen3.7-Max-Preview", "DeepSeek V3.2": "DeepSeek-V3.2",
    "Grok 4.6 (high)": "Grok 4.6 (High)", "MiniMax-M2.7": "MiniMax-M2.7", "Grok 4.3": "Grok 4.3", "Grok 4.5 (high)": "Grok 4.5",
}
MAKERS = ("Claude", "Gemini", "GPT", "Mistral", "MiniMax", "Muse", "Qwen", "GLM", "Kimi", "Grok", "DeepSeek", "MiMo")
r_of = lambda x, y: float(np.corrcoef(x, y)[0, 1])  # noqa: E731


def their_table(root: Path) -> dict[str, float]:
    rows = re.findall(r"^\| \d+ \| (.+?) \| (-?[\d.]+) \| \d+% \|", (root / "README.md").read_text(), re.M)
    return {re.sub(r"[*†‡§¶⁂※^¹²³]", "", name).strip(): float(v) for name, v in rows}


def story(root: Path, model: str, n: int) -> str | None:
    f = root / "stories_wc" / model / f"story_wc_{n}.txt"
    if not f.exists():
        return None
    text = re.sub(r"</?story>", "", f.read_text())
    return re.sub(r"[ \t]*\[\d+\]", "", text).strip()  # the running word counts


def brief(root: Path, n: int) -> str:
    text = (root / "prompts_wc" / f"prompt_wc_{n}.txt").read_text()
    parts = [x.strip() for x in text.split("Required narrative elements:")[1].strip().splitlines() if x.strip() and not x.strip().endswith(": None")]
    return "Write a short story that makes sense and brings in all of these elements:\n" + "\n".join(parts)


def draw(models: list[str], n: int, briefs: int = 400) -> list[tuple[str, str, int, bool]]:
    """n pairs with every model used about equally often, no pair of models twice on one brief."""
    rng, used, out, seen = random.Random(0), Counter(), [], set()
    while len(out) < n:
        a = min(models, key=lambda m: (used[m], rng.random()))
        b = min((m for m in models if m != a), key=lambda m: (sum({a, m} == {x[0], x[1]} for x in out), used[m], rng.random()))
        k = rng.randrange(briefs)
        if (frozenset((a, b)), k) not in seen:
            seen.add((frozenset((a, b)), k))
            out.append((a, b, k, rng.random() < 0.5))
            used.update([a, b])
    return out


async def run(client: LLMClient, *, root: Path, board_root: Path, out_dir: Path, judge_id: str) -> str:
    model, rows, score = load_registry()[judge_id], [], arena.board(board_root, DATE)
    names = sorted(m for m, (_, there) in STORIES.items() if there in score)

    async def ask(a: str, b: str, k: int, first: bool) -> None:
        x, y = story(root, a, k), story(root, b, k)
        if x is None or y is None:
            return
        t = await meaning._text(client, pairwise_request(model, "v2", brief(root, k), *((x, y) if first else (y, x))))
        v = None if t.startswith("ERROR ") else parse_winner(t)
        rows.append({"a": a, "b": b, "brief": k, "a_first": first, "log_length": math.log(arena.words(x) / arena.words(y)), "words": [arena.words(x), arena.words(y)],
                     "right": None if v is None else float(v == ("A" if first else "B")), "text": t})
    await asyncio.gather(*(ask(*j) for j in draw(names, PAIRS)))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"current_{judge_id}.jsonl", rows)
    return report(root, board_root, out_dir, judge_id)


def theirs_report(root: Path, board_root: Path) -> str:
    table, score = their_table(root), arena.board(board_root, DATE)
    names = dict(STORIES.values()) | TABLE_ONLY
    missing = [n for n, there in names.items() if n not in table or there not in score]
    pts = [(table[n], score[there]) for n, there in names.items() if n not in missing]
    rng = random.Random(0)
    bs = sorted(r_of(*zip(*rng.choices(pts, k=len(pts)))) for _ in range(2000))
    return f"Their ranking against people's scores: r {r_of(*zip(*pts)):.2f} ({bs[100]:.2f} to {bs[-100]:.2f}), {len(pts)} models. Without a match: {missing}"


def report(root: Path, board_root: Path, out_dir: Path, judge_id: str) -> str:
    rows = [r for r in read_jsonl(out_dir / f"current_{judge_id}.jsonl")]
    ok = [r for r in rows if r["right"] is not None]
    if len(ok) < 0.95 * len(rows):
        return f"Not scored: only {len(ok)} of {len(rows)} answered. Run it again."
    score, table = arena.board(board_root, DATE), their_table(root)
    names = sorted({m for r in ok for m in (r["a"], r["b"])})
    people, theirs = ({m: v[STORIES[m][i]] for m in names} for v, i in ((score, 1), (table, 0)))

    def ours(sample: list[dict]) -> dict[str, float]:
        return arena.strengths([(r["a"], r["b"], r["log_length"], r["right"]) for r in sample])
    w, by = ours(ok), {}
    for r in ok:
        by.setdefault(r["brief"], []).append(r)
    rng, ks = random.Random(0), sorted(by)
    draws = [ours([r for k in rng.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(500)]
    vec = lambda d, ms=names: [d.get(m, 0.0) for m in ms]  # noqa: E731
    bs = sorted(r_of(vec(d), vec(people)) for d in draws)
    out = [f"{len(ok)} of {len(rows)} pairs answered, {len(names)} models, median lengths differ by {100 * (math.exp(float(np.median([abs(r['log_length']) for r in ok]))) - 1):.0f}%.",
           f"- ours against people: r {r_of(vec(w), vec(people)):.2f} ({bs[25]:.2f} to {bs[-25]:.2f})",
           f"- theirs against people, same models: r {r_of(vec(theirs), vec(people)):.2f}", f"- ours against theirs: r {r_of(vec(w), vec(theirs)):.2f}"]
    d = []
    for _ in range(2000):
        ms = rng.choices(names, k=len(names))
        d.append((r_of(vec(w, ms), vec(people, ms)), r_of(vec(theirs, ms), vec(people, ms))))
    for label, xs in (("ours", [x for x, _ in d]), ("theirs", [y for _, y in d]), ("ours minus theirs", [x - y for x, y in d])):
        xs = sorted(xs)
        out.append(f"- resampling models, {label}: {xs[100]:+.2f} to {xs[-100]:+.2f}")
    rank = lambda v: {m: 1 + sum(v[n] > v[m] for n in names) for m in names}  # noqa: E731
    rp, ro, rt = rank(people), rank(w), rank(theirs)
    out += ["", "| Model | people | ours | theirs |", "|---|---|---|---|"] + [f"| {STORIES[m][0]} | {rp[m]} | {ro[m]} | {rt[m]} |" for m in sorted(names, key=rp.get)]
    out += ["", "Mean places the judge ranks a maker above people (minus: below):"]
    for maker in MAKERS:
        ms = [m for m in names if STORIES[m][0].startswith(maker)]
        if len(ms) > 1:
            out.append(f"- {maker} ({len(ms)}): ours {np.mean([rp[m] - ro[m] for m in ms]):+.1f}, theirs {np.mean([rp[m] - rt[m] for m in ms]):+.1f}")
    return "\n".join(out)
