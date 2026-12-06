"""Negative controls: broken versions of real stories that good metrics must score low.

shuffle: paragraphs in random order (destroys causal order and setup/payoff).
swap:    the last third of the story replaced by the last third of another writer's story
         for the same prompt (an ending that was never set up).
"""

from __future__ import annotations

import random
from collections import defaultdict

from storybench.runs import paragraphs


def make_controls(stories: list[dict], per_prompt: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    for s in stories:
        if len(paragraphs(s["text"])) >= 4:
            by_prompt[s["prompt_id"]].append(s)
    controls = []
    for prompt_id in sorted(by_prompt):
        pool = sorted(by_prompt[prompt_id], key=lambda s: s["story_id"])
        for base in rng.sample(pool, min(per_prompt, len(pool))):
            paras = paragraphs(base["text"])
            shuffled = paras[:]
            while shuffled == paras:
                rng.shuffle(shuffled)
            controls.append(_control(base, "shuffle", "\n\n".join(shuffled)))
            donors = [s for s in pool if s["writer"] != base["writer"]]
            if donors:
                donor = paragraphs(rng.choice(donors)["text"])
                cut, dcut = len(paras) * 2 // 3, len(donor) * 2 // 3
                controls.append(_control(base, "swap", "\n\n".join(paras[:cut] + donor[dcut:])))
    return controls


def _control(base: dict, kind: str, text: str) -> dict:
    return {**base, "story_id": f"{base['story_id']}__ctl-{kind}", "control": kind,
            "text": text, "words": len(text.split())}
