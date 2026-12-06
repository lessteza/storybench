"""Stage: pairwise judging. Stories for the same prompt from different writers, both orders.

Judgments where the judge shares a family with either writer are not requested
(self-preference); the skipped count is recorded.
"""

from __future__ import annotations

import asyncio
import itertools
import re
from collections import defaultdict

from storybench.config import Manifest, load_prompts, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, run_dir, write_jsonl

JUDGE_TEMPLATE = """You are an experienced fiction editor judging two short stories written for the same prompt.

Prompt: {prompt}

=== STORY A ===
{a}

=== STORY B ===
{b}

Answer each question in one short line, naming A or B:
1. Which story surprised you more in a way that felt earned rather than random?
2. Which has more specific, concrete detail (rather than generic description)?
3. Which ending is more earned by what came before?
4. Which has the more distinctive voice?
5. Which leaves more meaningfully unsaid (subtext)?
Ignore length and polish; judge interest and originality.
Then, on the final line, write exactly "WINNER: A" or "WINNER: B"."""

_WINNER = re.compile(r"WINNER\s*[:\-]?\s*\**\s*([AB])\b", re.IGNORECASE)


def parse_winner(text: str) -> str | None:
    found = _WINNER.findall(text)
    return found[-1].upper() if found else None


def plan_pairs(stories: list[dict]) -> list[tuple[dict, dict]]:
    """Matched pairs: same prompt and sample index, different writers, both orders."""
    index = {(s["prompt_id"], s["writer"], s["sample_idx"]): s for s in stories}
    pairs = []
    prompts = sorted({s["prompt_id"] for s in stories})
    writers = sorted({s["writer"] for s in stories})
    samples = sorted({s["sample_idx"] for s in stories})
    for p in prompts:
        for w1, w2 in itertools.combinations(writers, 2):
            for k in samples:
                a, b = index.get((p, w1, k)), index.get((p, w2, k))
                if a and b:
                    pairs += [(a, b), (b, a)]
    return pairs


async def run_judging(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    registry = load_registry()
    prompts = load_prompts(manifest.prompt_set)
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    pairs = plan_pairs(stories)
    rows: list[dict] = []
    skipped: dict[str, int] = defaultdict(int)

    async def run_judge(judge_id: str) -> None:
        judge = registry[judge_id]
        if manifest.family_rule == "exclude_within":
            todo = [(a, b) for a, b in pairs if not (a["family"] == b["family"] == judge.family)]
        else:
            todo = [(a, b) for a, b in pairs if judge.family not in (a["family"], b["family"])]
        skipped[judge_id] = len(pairs) - len(todo)
        progress(f"judge {judge_id}: {len(todo)} comparisons ({skipped[judge_id]} skipped, same family)")
        done = 0

        async def one(a: dict, b: dict) -> None:
            nonlocal done
            text = JUDGE_TEMPLATE.format(prompt=prompts[a["prompt_id"]].text.strip(),
                                         a=_story(a), b=_story(b))
            req = build_request(judge, [{"role": "user", "content": text}], max_tokens=400,
                                temperature=0, seed=0)
            try:
                c = await client.complete(req)
                verdict, out = parse_winner(c.text), c.text
            except Exception as e:
                verdict, out = None, f"ERROR {type(e).__name__}: {e}"
            winner = {"A": a, "B": b}.get(verdict or "")
            rows.append({
                "judge": judge_id, "judge_family": judge.family, "prompt_id": a["prompt_id"],
                "story_a": a["story_id"], "story_b": b["story_id"],
                "writer_a": a["writer"], "writer_b": b["writer"],
                "family_a": a["family"], "family_b": b["family"],
                "verdict": verdict, "winner_writer": winner["writer"] if winner else None,
                "words_a": a["words"], "words_b": b["words"], "rationale": out,
            })
            done += 1
            if done % 10 == 0 or done == len(todo):
                progress(f"  {done}/{len(todo)}")

        await asyncio.gather(*(one(a, b) for a, b in todo))

    if any(registry[j].backend == "ollama" for j in manifest.judges):
        for judge_id in manifest.judges:  # one at a time: keeps a single local model loaded
            await run_judge(judge_id)
    else:
        await asyncio.gather(*(run_judge(j) for j in manifest.judges))

    rows.sort(key=lambda r: (r["judge"], r["story_a"], r["story_b"]))
    write_jsonl(run_dir(manifest.run_id) / "judgments.jsonl", rows)
    return rows


def _story(s: dict) -> str:
    return f"{s['title']}\n\n{s['text']}".strip()
