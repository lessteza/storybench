"""E44: when the released judge's plot and style labels conflict, which does an encoder follow?"""

from __future__ import annotations

import re
from collections import defaultdict

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci
from storybench.runs import read_jsonl
from storybench.validate import closeness, passages, repetition


def choice(value) -> str | None:
    """Tolerance for 'A+', 'B (slightly)' and similar labels but not arbitrary text."""
    match = re.match(r"^([AB])(?=$|[\s+(-])", str(value).strip(), re.I)
    return match[1].upper() if match else None


def comparisons(records: list[dict]) -> tuple[int, list[dict]]:
    total, rows = 0, []
    for r in records:
        stories = [r[k] for k in ("ref", "story_a", "story_b")]
        ref, a, b = map(closeness._model, stories)
        if not (ref and a and b):
            continue
        total += 1
        if not isinstance(r["evaluation"], dict):
            continue
        plot, style = (choice(r["evaluation"].get(f"{key}_similarity")) for key in ("plot", "style"))
        if not (plot and style):
            continue
        p = r["ref"]["wp"]
        t, x, y = (s["story"] for s in stories)
        rows.append({"prompt": p, "ref": t, "a": x, "b": y, "writers": (ref, a, b), "answer": plot, "style": style})
    return total, rows


def labels(records: list[dict], vectors: dict[str, np.ndarray]) -> dict:
    total, samples = comparisons(records)
    same_writer, conflicts = defaultdict(list), defaultdict(list)
    for r in samples:
        ref, a, b = r["writers"]
        plot, style, p = r["answer"], r["style"], r["prompt"]
        if (ref == a) != (ref == b):
            own = "A" if ref == a else "B"
            for name, answer in (("plot", plot), ("style", style)):
                same_writer[name].append((p, float(answer == own)))
        if plot == style:
            continue
        t, x, y = r["ref"], r["a"], r["b"]
        margin = vectors[t] @ (vectors[x] - vectors[y])
        hit = float(.5 + .5 * np.sign(margin) * (1 if plot == "A" else -1))
        words = closeness.rules({"ref": t, "a": x, "b": y, "answer": plot})["words"]
        conflicts["all"].append((p, hit, words))
        if len({ref, a, b}) == 3:
            conflicts["three_writers"].append((p, hit, words))

    out = {"total": total, "usable": len(samples), "with_own_candidate": len(same_writer["plot"]),
           "own_choice": {k: clustered_ci(v) for k, v in same_writer.items()}}
    for kind in ("all", "three_writers"):
        rows = conflicts[kind]
        if not rows:
            raise ValueError(f"No plot/style disagreements for {kind}")
        out[kind] = {"items": len(rows), "prompts": len({p for p, _, _ in rows}),
                     "encoder": clustered_ci((p, m) for p, m, _ in rows),
                     "words": clustered_ci((p, w) for p, _, w in rows),
                     "lead": clustered_ci((p, m - w) for p, m, w in rows)}
    return out


def summaries() -> dict:
    rows = read_jsonl(DATA / "runs" / "cross-test" / "novelty.jsonl")
    if len(rows) != 72 or len({r["story_id"] for r in rows}) != len(rows):
        raise ValueError("Need the complete cross-test novelty file for --pilot")
    ids = sorted(rows[0]["abstracts"])
    if len(ids) != 2 or any(not r["abstracts"].get(k, {}).get("central_idea") for k in ids for r in rows):
        raise ValueError("Need both summaries for every pilot story")
    ideas = {(k, r["story_id"]): r["abstracts"][k]["central_idea"] for k in ids for r in rows}
    v = {t: passages.unit(m.mean(axis=0, dtype=float)) for t, m in passages.vectors(ideas.values())}
    # Align the two summaries by original story ID, never by alphabetical order of the summaries.
    aligned = [dict(r, text=r["story_id"]) for r in rows]
    (x, writers), (y, _) = [repetition.matrix(aligned, {s: v[t] for (k, s), t in ideas.items() if k == model})
                             for model in ids]
    return {ids[0]: repetition.summary(x, writers)["corrected"], ids[1]: repetition.summary(y, writers)["corrected"],
            "cross": repetition.summary(x, writers, other=y)["corrected"]}


def run(*, pilot: bool = False) -> dict:
    texts = (r["text"] for r in repetition.released())
    vectors = {t: passages.unit(v.mean(axis=0, dtype=float)) for t, v in passages.vectors(texts)}
    out = labels(read_jsonl(closeness.SAME / "gpt5_closed.jsonl")[1:], vectors)
    if out["total"] != 2112:
        raise ValueError("Unexpected number of all-model triplets")
    out["plot_test"] = (out["all"]["encoder"][1] > .5 and out["all"]["lead"][1] > 0
                        and out["three_writers"]["encoder"][0] > .5)
    if pilot:
        out["ideas"] = summaries()
        out["positive_transfer"] = out["ideas"]["cross"][0] > 0
    return out
