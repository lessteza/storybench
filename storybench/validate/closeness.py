"""Can a model tell which of two stories is closer to a third? Originality would rest on that question.

A writer is original when, for the same prompt, other writers' stories are rarely closer to it than to each other. Before
that is measured, the question itself is tested on triplets with a known answer (plan: research/plan-2026-12-23.md):

  people     43 triplets of model stories, each labelled by two people (Thennal and Hatzel, 2026)
  retold     an AI story, a person's retelling of it, and another AI story: same plot against same prose (TwiceTold)
  retold_by  a person's story, the AI story it retells, and another story by the same person
  broken     a story against its own shuffled copy, both compared with another writer's story: does damage look original?
  gpt5       triplets GPT-5 already answered: do two model families agree?

Two dumb rules are scored next to the judge: pick the candidate that shares more words, or is closer in length.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, paired_diff_ci
from storybench.runs import paragraphs, read_jsonl, write_jsonl
from storybench.stages.judge import parse_winner

SAME = DATA / "external" / "samestories"
TWICETOLD = DATA / "external" / "twicetold"
MIN_ANSWERED = 0.95

QUESTION = """Below are a reference story and two other stories, A and B. Decide which of the two tells a story closer to
the reference.

Compare what happens and why: the situation, what the characters want, the turns, the ending and the idea behind it.
Do not go by the writing: tone, vocabulary, sentence style, length, names and small details do not count.

=== REFERENCE ===
{ref}

=== STORY A ===
{a}

=== STORY B ===
{b}

In two or three sentences, say what each shares with the reference. Then, on the final line, write exactly "WINNER: A" or
"WINNER: B" for the closer one."""


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", s.lower()))


def overlap(x: str, y: str) -> float:
    a, b = _words(x), _words(y)
    return len(a & b) / max(1, len(a | b))


def _item(suite: str, group, ref: str, right: str, wrong: str, right_first: bool, **extra) -> dict:
    a, b = (right, wrong) if right_first else (wrong, right)
    return {"suite": suite, "group": group, "ref": ref, "a": a, "b": b, "answer": "A" if right_first else "B", **extra}


def _model(story: dict) -> str | None:
    """The writing model, or None for a person's story (whose text is not in the release)."""
    return None if story["model"] in (None, "None") else story["model"].split("/")[-1]


def people(root: Path = SAME) -> list[dict]:
    """Every all-model triplet in both orders. `answer` is the first rater's choice, `other` the second's."""
    first, second = (json.loads((root / f"annotation_{k}.json").read_text()) for k in ("india", "nigeria"))
    items, prompts = [], {}
    for k, (x, y) in enumerate(zip(first, second)):
        if x["input"] != y["input"]:
            raise ValueError(f"the two annotation files differ at {k}")
        t = x["input"]
        if not all(_model(t[s]) for s in ("ref", "story_a", "story_b")):
            continue
        one, two = (r["output"]["evaluation"]["choice"] for r in (x, y))
        a, b = t["story_a"]["story"], t["story_b"]["story"]
        prompt_id = prompts.setdefault(t["ref"]["wp"], len(prompts))
        for swap in (False, True):
            flip = {"A": "B", "B": "A"} if swap else {"A": "A", "B": "B"}
            items.append({"suite": "people", "group": k, "prompt_id": prompt_id, "ref": t["ref"]["story"], "a": b if swap else a,
                          "b": a if swap else b, "answer": flip[one], "other": flip[two]})
    return items


def retold(root: Path = TWICETOLD) -> list[dict]:
    """The wrong candidate is the most similar story in words, so shared vocabulary does not give the answer away."""
    import pyarrow.parquet as pq
    human = {r["story"]: r for r in pq.read_table(root / "human_rewrite.parquet").to_pylist()}
    ai = {r["story"]: r for r in pq.read_table(root / "ai_original.parquet").to_pylist()}
    items = []
    for n, k in enumerate(sorted(ai)):
        ref = ai[k]["text"]
        rival = max((j for j in ai if j != k), key=lambda j: overlap(ref, ai[j]["text"]))
        items.append(_item("retold", k, ref, human[k]["text"], ai[rival]["text"], n % 2 == 0))
    refs = [k for k in sorted(human) if any(human[j]["writer"] == human[k]["writer"] for j in human if j != k)]
    for n, k in enumerate(refs):
        ref = human[k]["text"]
        mine = [j for j in human if j != k and human[j]["writer"] == human[k]["writer"]]
        rival = max(mine, key=lambda j: overlap(ref, human[j]["text"]))
        items.append(_item("retold_by", k, ref, ai[k]["text"], human[rival]["text"], n % 2 == 0))
    return items


def load_triplets(root: Path = SAME) -> list[dict]:
    """GPT-5's judgments on stories by four labs. The first line of the file describes the run."""
    out = []
    for r in read_jsonl(root / "gpt5_closed.jsonl")[1:]:
        verdict = r["evaluation"].get("overall_similarity") if isinstance(r["evaluation"], dict) else None
        verdict = str(verdict or "").strip().upper()[:1]
        if verdict in ("A", "B"):
            out.append({"prompt": r["ref"]["wp"], "verdict": verdict, "writers": [_model(r[k]) for k in ("ref", "story_a", "story_b")],
                        "texts": [r[k]["story"] for k in ("ref", "story_a", "story_b")]})
    return out


def broken(triplets: list[dict], seed: int = 0) -> list[dict]:
    """One per prompt: another writer's story, then one story intact and shuffled."""
    pool: dict[str, dict[str, str]] = defaultdict(dict)
    for t in triplets:
        for w, text in zip(t["writers"], t["texts"]):
            if w:
                pool[t["prompt"]].setdefault(w, text)
    rng, items = random.Random(seed), []
    for n, p in enumerate(sorted(pool)):
        long_enough = sorted(w for w, text in pool[p].items() if len(paragraphs(text)) >= 5)
        if not long_enough:
            continue
        w = rng.choice(long_enough)
        ref = pool[p][rng.choice(sorted(x for x in pool[p] if x != w))]
        paras = paragraphs(pool[p][w])
        mixed = paras[:]
        while mixed == paras:
            rng.shuffle(mixed)
        items.append(_item("broken", p, ref, "\n\n".join(paras), "\n\n".join(mixed), n % 2 == 0))
    return items


def gpt5(triplets: list[dict], n: int = 100, seed: int = 0) -> list[dict]:
    """Triplets of three different models, spread over prompts, in the order GPT-5 saw them."""
    rng = random.Random(seed)
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    for t in triplets:
        if all(t["writers"]) and len(set(t["writers"])) == 3:
            by_prompt[t["prompt"]].append(t)
    for v in by_prompt.values():
        rng.shuffle(v)
    out: list[dict] = []
    while len(out) < n and any(by_prompt.values()):
        for p in sorted(by_prompt):
            if by_prompt[p] and len(out) < n:
                t = by_prompt[p].pop()
                out.append({"suite": "gpt5", "group": p, "ref": t["texts"][0], "a": t["texts"][1], "b": t["texts"][2],
                            "answer": t["verdict"]})
    return out


def build_items() -> list[dict]:
    triplets = load_triplets()
    return people() + retold() + broken(triplets) + gpt5(triplets)


def request(judge, item: dict) -> dict:
    text = re.sub(r"\{(ref|a|b)\}", lambda m: item[m[1]], QUESTION)
    return build_request(judge, [{"role": "user", "content": text}], max_tokens=500, temperature=0, seed=0)


def rules(item: dict) -> dict[str, float]:
    """Credit of each dumb rule on one item (a tie is half)."""
    def credit(x: float, y: float) -> float:
        return 0.5 if x == y else float(("A" if x > y else "B") == item["answer"])
    n = len(item["ref"].split())
    return {"words": credit(overlap(item["ref"], item["a"]), overlap(item["ref"], item["b"])),
            "length": credit(-abs(len(item["a"].split()) - n), -abs(len(item["b"].split()) - n))}


async def run(judge_id: str, client: LLMClient, *, out_dir: Path, dry_run: bool = False, progress=print) -> str:
    judge, items = load_registry()[judge_id], build_items()
    new = sum(not client.is_cached(request(judge, i)) for i in items)
    progress(f"closeness: {len(items)} questions, {new} need a new call to {judge_id}")
    if dry_run:
        return build_report([{**_light(i), "verdict": None} for i in items], judge_id, rules_only=True)
    rows: list[dict] = []

    async def one(item: dict) -> None:
        row = _light(item)
        try:
            text = (await client.complete(request(judge, item))).text
            row |= {"verdict": parse_winner(text), "rationale": text}
        except Exception as e:
            row |= {"verdict": None, "error": f"{type(e).__name__}: {e}"}
        rows.append(row)
        if len(rows) % 40 == 0 or len(rows) == len(items):
            progress(f"  {len(rows)}/{len(items)}")

    await asyncio.gather(*(one(i) for i in items))
    rows.sort(key=lambda r: (r["suite"], str(r["group"]), r["answer"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"closeness_{judge_id}.jsonl", rows)
    text = build_report(rows, judge_id)
    (out_dir / f"closeness_report_{judge_id}.md").write_text(text)
    return text


def _light(item: dict) -> dict:
    """What a result row keeps: no story text."""
    return {**{k: v for k, v in item.items() if k not in ("ref", "a", "b")}, "rules": rules(item)}


NAMES = {"people": "People's choice, where both raters agree", "people_all": "People's choice, each rater",
         "retold": "Same plot over same prose (AI reference)", "retold_by": "Same plot over same author (human reference)",
         "broken": "Intact copy closer than shuffled copy", "gpt5": "Same answer as GPT-5"}


def build_report(rows: list[dict], judge_id: str, rules_only: bool = False) -> str:
    done = [r for r in rows if r["verdict"]]
    if not rules_only and len(done) < MIN_ANSWERED * len(rows):
        errors = sorted({r["error"][:160] for r in rows if r.get("error")})
        return f"# UNFINISHED: {len(done)} of {len(rows)} questions answered, no scores shown\n\n" + "\n".join(errors)
    used = rows if rules_only else done
    out = [f"# Which story is closer? {judge_id}", "", "Share of right answers, with 90% intervals over triplets or prompts; "
           "0.50 is guessing.", "", "| Test | Judge | Shared-words rule | Nearest-length rule | Questions |", "|---|---|---|---|---|"]
    for suite, name in NAMES.items():
        mine = [r for r in used if r["suite"] == suite.split("_all")[0]]
        if suite == "people":
            mine = [r for r in mine if r["answer"] == r["other"]]
        if not mine:
            continue

        def cell(credit) -> str:
            m, lo, hi = clustered_ci((r["group"], credit(r)) for r in mine)
            return f"{m:.2f} ({lo:.2f}-{hi:.2f})"

        def judged(r: dict) -> float:
            targets = [r["answer"], r["other"]] if suite == "people_all" else [r["answer"]]
            return sum(r["verdict"] == t for t in targets) / len(targets)
        ruled = "–" if suite == "people_all" else None
        out.append(f"| {name} | {'not run' if rules_only else cell(judged)} | {ruled or cell(lambda r: r['rules']['words'])} | "
                   f"{ruled or cell(lambda r: r['rules']['length'])} | {len(mine)} |")
    both = group_means((r["group"], r["answer"] == r["other"]) for r in used if r["suite"] == "people")
    out += ["", f"- The two people agree with each other on {sum(both.values()) / len(both):.2f} of the {len(both)} triplets."]
    if not rules_only:
        agreed = [r for r in done if r["suite"] == "people" and r["answer"] == r["other"]]
        plots = [r for r in done if r["suite"].startswith("retold")]
        for name, rs in (("people's choices", agreed), ("the two same-plot tests", plots)):
            if rs:  # a story used as reference in both same-plot tests is one group
                d, lo, hi, _ = paired_diff_ci(*(group_means((r["group"], f(r)) for r in rs) for f in (
                    lambda r: float(r["verdict"] == r["answer"]), lambda r: r["rules"]["words"])))
                out.append(f"- Judge minus the shared-words rule on {name}: {d:+.2f} ({lo:+.2f} to {hi:+.2f}).")
        orders = defaultdict(list)
        for r in done:
            if r["suite"] == "people":
                orders[r["group"]].append(r["verdict"] == r["answer"])
        pairs = [v for v in orders.values() if len(v) == 2]
        out.append(f"- Same story picked in both orders: {sum(a == b for a, b in pairs) / max(1, len(pairs)):.2f}.")
        out.append(f"- Story A picked: {sum(r['verdict'] == 'A' for r in done) / len(done):.2f}.")
    return "\n".join(out) + "\n"


def sameness(triplets: list[dict]) -> list[tuple[str, tuple, tuple]]:
    """Per writer: how often its story is the closer one to a third writer's, and to its own other story."""
    others, own = defaultdict(list), defaultdict(list)
    for t in triplets:
        ref, a, b = t["writers"]
        if a == b:
            continue
        for w, side in ((a, "A"), (b, "B")):
            if ref not in (a, b):
                others[w].append((t["prompt"], t["verdict"] == side))
            elif w == ref:
                own[w].append((t["prompt"], t["verdict"] == side))
    return sorted(((w or "human", clustered_ci(others[w]), clustered_ci(own[w])) for w in others), key=lambda r: r[1][0])


def sameness_report(triplets: list[dict]) -> str:
    out = ["| Writer | Closer to another writer's story | Closer to its own other story |", "|---|---|---|"]
    return "\n".join(out + [f"| {w} | {a[0]:.2f} ({a[1]:.2f}-{a[2]:.2f}) | {b[0]:.2f} ({b[1]:.2f}-{b[2]:.2f}) |"
                            for w, a, b in sameness(triplets)])
