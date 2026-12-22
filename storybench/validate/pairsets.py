"""Pair tests with a known answer: which of two stories should the judge pick?

wpb:       WritingPreferenceBench fiction (Apache-2.0). Both stories are model-written and people chose one.
           In the full fiction subset the longer story wins 81% of pairs, so only pairs of similar length are used,
           and the report prints the score of always picking the longer story.
plotholes: FlawedFictions counterfactual split (MIT). Two copies of one story with the same later acts; in one, an
           earlier fact contradicts them. The intact copy is the right answer.

Internal validation only: story texts and raw judgments stay in data/ (not in git).
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, paired_diff_ci
from storybench.runs import write_jsonl
from storybench.validate.baselines import pairwise_request, parse_winner

EXTERNAL = DATA / "external"
MAX_LENGTH_RATIO = 1.25

# WritingPreferenceBench labels its categories in Chinese, also for the English prompts. These are the story ones.
FICTION_TAGS = frozenset(
    "日常故事 童话-寓言 游戏小说 玄幻小说 情感故事 奇幻-魔幻故事 历史故事 仙侠小说 体育小说 科幻故事 "
    "武侠小说 军事小说 古装小说 悬疑-推理故事 小说-故事".split())

DIRECT_TEMPLATE = """Below are two versions of the same story. They are almost identical, but one of them contains a
continuity error: something in it contradicts something else in the same version. The other version is consistent.

=== STORY A ===
{a}

=== STORY B ===
{b}

Find the contradiction, quote the two parts that conflict, then on the final line write exactly
"WINNER: A" or "WINNER: B" for the version WITHOUT the contradiction."""


def words(s: str) -> list[str]:
    return re.findall(r"\w+", s.lower())


def length_ratio(a: str, b: str) -> float:
    x, y = len(a.split()), len(b.split())
    return max(x, y) / max(1, min(x, y))


def load_wpb(root: Path = EXTERNAL / "wpb") -> list[dict]:
    pairs = []
    for f in sorted(root.glob("WP_bench_english-*.json")):
        for r in json.loads(f.read_text()):
            good, bad = r["chosen"]["response"], r["rejected"]["response"]
            if r["tag"] in FICTION_TAGS and min(len(good.split()), len(bad.split())) >= 150 \
                    and length_ratio(good, bad) <= MAX_LENGTH_RATIO:
                pairs.append({"group": r["prompt_id"], "prompt": r["prompt"], "right": good, "wrong": bad,
                              "note": f"{r['chosen']['model']} > {r['rejected']['model']}"})
    return pairs


def _clean(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html.replace("</p>", "\n\n")).replace("[Illustration]", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*-{3,}\s*$", "", re.sub(r"\s*\n\s*\n\s*", "\n\n", text)).strip()


def match_plotholes(rows: list[dict], *, min_overlap: float = 0.7, limit: int = 50) -> list[dict]:
    """Pair each flawed story with its consistent twin; the dataset does not link them."""
    flawed = [r for r in rows if r["cont_error"] == 1.0]
    intact = [_clean(r["story"]) for r in rows if r["cont_error"] == 0.0]

    def grams(s: str) -> set:
        w = words(s)
        return set(zip(w, w[1:], w[2:]))

    twins = [grams(s) for s in intact]
    pairs, used, heads = [], set(), []
    for i, r in enumerate(flawed):
        text = _clean(r["story"])
        g = grams(text)
        overlap, j = max((len(g & t) / max(1, len(g | t)), j) for j, t in enumerate(twins))
        # one pair per story: skip a twin, or a flawed copy of the same story, that is already in
        if overlap < min_overlap or j in used or length_ratio(text, intact[j]) > 1.15 or text == intact[j] \
                or any(len(g & h) / max(1, len(g | h)) > 0.3 for h in heads):
            continue
        used.add(j)
        heads.append(g)
        pairs.append({"group": i, "prompt": "(none: judge the stories as they are)", "right": intact[j],
                      "wrong": text, "note": r["cont_error_expl"]})
        if len(pairs) == limit:
            break
    return pairs


def load_plotholes(root: Path = EXTERNAL / "flawed-fictions") -> list[dict]:
    import pyarrow.parquet as pq
    return match_plotholes(pq.read_table(root / "cf_negs.parquet").to_pylist())


def load_plothole_heads() -> list[dict]:
    """Control for plotholes: the same pairs cut off before the shared ending that creates the contradiction.

    Only the wording can decide these. Pairs whose contradicting line is not wholly in the shared part are dropped.
    """
    import pyarrow.parquet as pq
    flawed = [r for r in pq.read_table(EXTERNAL / "flawed-fictions" / "cf_negs.parquet").to_pylist()
              if r["cont_error"] == 1.0]

    def sentences(s: str) -> list[str]:
        return re.split(r'(?<=[.!?"”])\s+', s)

    out = []
    for p in load_plotholes():
        a, b = sentences(p["right"]), sentences(p["wrong"])
        k = 0
        while k < min(len(a), len(b)) and words(a[-1 - k]) == words(b[-1 - k]):
            k += 1
        head_a, head_b, tail = " ".join(a[:len(a) - k]), " ".join(b[:len(b) - k]), " ".join(b[len(b) - k:])
        marked = flawed[p["group"]]["cont_error_lines"]
        errors = [" ".join(words(_clean(x))[:8]) for x in re.findall(r"<li>(.*?)</li>", marked, re.S) or [marked]]
        in_tail = any(e in " ".join(words(tail)) for e in errors)
        in_head = any(e in " ".join(words(head_b)) for e in errors)
        if in_tail and not in_head and len(words(head_a)) >= 40:
            out.append({**p, "right": head_a, "wrong": head_b})
    return out


SETS: dict[str, Callable[[], list[dict]]] = {"wpb": load_wpb, "plotholes": load_plotholes,
                                                "plothole-heads": load_plothole_heads}


def request(judge, method: str, prompt: str, a: str, b: str) -> dict:
    if method == "direct":
        return build_request(judge, [{"role": "user", "content": DIRECT_TEMPLATE.format(a=a, b=b)}],
                             max_tokens=700, temperature=0, seed=0)
    return pairwise_request(judge, method, prompt, a, b)


async def run(name: str, judge_id: str, client: LLMClient, *, methods: tuple[str, ...], out_dir: Path,
              n: int | None = None, progress=print) -> str:
    judge, pairs = load_registry()[judge_id], SETS[name]()[:n]
    total = len(pairs) * len(methods) * 2
    progress(f"{name}: {len(pairs)} pairs x {len(methods)} methods x 2 orders with {judge_id}")
    rows: list[dict] = []

    async def one(i: int, p: dict, method: str, right_first: bool) -> None:
        a, b = (p["right"], p["wrong"]) if right_first else (p["wrong"], p["right"])
        try:
            text = (await client.complete(request(judge, method, p["prompt"], a, b))).text
            v = parse_winner(text)
        except Exception as e:
            text, v = f"ERROR {type(e).__name__}: {e}", None
        rows.append({"pair": i, "group": p["group"], "method": method, "right_first": right_first, "verdict": v,
                     "correct": None if v is None else v == ("A" if right_first else "B"),
                     "words_right": len(p["right"].split()), "words_wrong": len(p["wrong"].split()),
                     "note": p["note"], "rationale": text})
        if len(rows) % 40 == 0 or len(rows) == total:
            progress(f"  {len(rows)}/{total}")

    await asyncio.gather(*(one(i, p, m, first) for m in methods for i, p in enumerate(pairs) for first in (True, False)))
    rows.sort(key=lambda r: (r["method"], r["pair"], not r["right_first"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{name}_{judge_id}_{'-'.join(methods)}"
    write_jsonl(out_dir / f"pairs_{tag}.jsonl", rows)
    text = build_report(rows, name, judge_id, methods)
    (out_dir / f"pairs_report_{tag}.md").write_text(text)
    return text


def _by_group(rows: list[dict]) -> list[tuple]:
    """One value per pair (mean of its two orders), labelled with the group it is resampled with."""
    per_pair = group_means((r["pair"], r["correct"]) for r in rows)
    group = {r["pair"]: r["group"] for r in rows}
    return [(group[p], v) for p, v in per_pair.items()]


def build_report(rows: list[dict], name: str, judge_id: str, methods: tuple[str, ...]) -> str:
    ok = [r for r in rows if r["correct"] is not None]
    lengths = {r["pair"]: (r["words_right"], r["words_wrong"]) for r in rows}
    longer = sum((a > b) + 0.5 * (a == b) for a, b in lengths.values()) / len(lengths)
    out = [f"# {name}: {judge_id}", "",
           f"{len(lengths)} pairs in {len({r['group'] for r in rows})} groups, both orders. "
           f"Always picking the longer story scores {longer:.3f}. {len(rows) - len(ok)} of {len(rows)} judgments failed.",
           "", "| Method | Accuracy (90% interval) | Same answer in both orders | Picks the longer story |",
           "|---|---|---|---|"]
    for m in methods:
        mine = [r for r in ok if r["method"] == m]
        mean, lo, hi = clustered_ci(_by_group(mine))
        both = [v for v in _orders(mine).values() if len(v) == 2]
        uneven = [r for r in mine if r["words_right"] != r["words_wrong"]]
        long_rate = sum(r["correct"] == (r["words_right"] > r["words_wrong"]) for r in uneven) / max(1, len(uneven))
        out.append(f"| {m} | {mean:.3f} ({lo:.3f}-{hi:.3f}) | "
                   f"{sum(v[0] == v[1] for v in both) / max(1, len(both)):.2f} | {long_rate:.2f} |")
    out.append("")
    for i, m in enumerate(methods):
        for other in methods[i + 1:]:
            a, b = (group_means(_by_group([r for r in ok if r["method"] == x])) for x in (m, other))
            d, lo, hi, k = paired_diff_ci(a, b)
            out.append(f"- {m} minus {other}: {d:+.3f} ({lo:+.3f} to {hi:+.3f}), {k} groups")
    return "\n".join(out)


def _orders(rows: list[dict]) -> dict[int, list[bool]]:
    out: dict[int, list[bool]] = {}
    for r in rows:
        out.setdefault(r["pair"], []).append(r["correct"])
    return out
