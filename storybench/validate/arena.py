"""Votes people gave on Arena between two stories by recent models. (plan: research/plan-2026-12-24.md, E33)

Data: lmarena-ai/arena-human-preference-140k, the seven parquet files as data/external/arena140k/p0..p6.parquet; for E35 also arena-human-preference-100k as
data/external/arena100k/votes.parquet and leaderboard-dataset as data/external/arena-board/*.parquet. Texts are never stored in the repository.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
from pathlib import Path

import numpy as np

from storybench.config import load_registry
from storybench.llm.client import LLMClient
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.runs import read_jsonl, write_jsonl
from storybench.stages.judge import parse_winner
from storybench.validate import meaning, planted
from storybench.validate.baselines import rubric_overall, rubric_request
from storybench.validate.faceoff import pairwise_request
from storybench.validate.grid import FACTORS, _answered, _ask, _f

ASKS = re.compile(r"\b(write|tell|create|generate|compose|continue|give|make|craft|draft)\b[^.\n]{0,80}\b(story|stories|flash fiction|short fiction|"
                  r"fairy ?tale|fable|vignette|scene|chapter|tale|narrative|fanfic\w*|fan fiction)\b", re.I)
EXPLICIT = re.compile(r"\b(sex\w*|nsfw|erotic\w*|nude|naked|porn\w*|smut|fetish\w*|breast\w*|incest|rape\w*|cum|horny|seduc\w*|lewd|bdsm|futa|hentai)\b", re.I)
OTHER = re.compile(r"\b(storyboard|story board|user stor|script|screenplay|prompt for|outline|poem|song|lyrics|essay|summary|summari[sz]e|email|blog|article|"
                   r"rewrite|edit|improve|translate|review|analy[sz]e|dialogue only|five|three|ideas?|synopsis|plot)\b", re.I)
PARTS = ("humor", "goal", "payoff", "arc")
MEASURES = ("judge", *PARTS)
OTHERS = ("simple", "rubric")  # the two usual judge designs, E34
words = lambda t: len(t.split())  # noqa: E731


def usable(prompt: str, a: str, b: str) -> bool:
    return bool(ASKS.search(prompt[:600])) and words(prompt) <= 400 and all(200 <= words(t) <= 2000 for t in (a, b)) \
        and not EXPLICIT.search(prompt + a + b) and not OTHER.search(prompt)


def _file(path: Path) -> list[dict]:
    import pyarrow.parquet as pq
    text = lambda m: "\n".join(c.get("text") or "" for c in m["content"] if c)  # noqa: E731
    out = []
    for batch in pq.ParquetFile(path).iter_batches(500, columns=["id", "model_a", "model_b", "winner", "conversation_a", "conversation_b", "category_tag", "language"]):
        for r in batch.to_pylist():
            tag = ((r["category_tag"] or {}).get("creative_writing_v0.1") or {}).get("creative_writing")
            a, b = r["conversation_a"], r["conversation_b"]
            if tag and r["language"] == "en" and r["winner"] in ("model_a", "model_b") and len(a) == len(b) == 2:
                prompt, x, y = text(a[0]), text(a[1]), text(b[1])
                if usable(prompt, x, y):
                    first = r["winner"] == "model_a"
                    out.append({"id": r["id"], "prompt": prompt, "good": x if first else y, "bad": y if first else x,
                                "good_model": r["model_a" if first else "model_b"], "bad_model": r["model_b" if first else "model_a"]})
    return out


def _file_2024(path: Path) -> list[dict]:
    import pyarrow.parquet as pq
    out = []
    for batch in pq.ParquetFile(path).iter_batches(4000, columns=["question_id", "model_a", "model_b", "winner", "conversation_a", "conversation_b", "language"]):
        for r in batch.to_pylist():
            a, b = r["conversation_a"], r["conversation_b"]
            if r["language"] == "English" and r["winner"] in ("model_a", "model_b") and len(a) == len(b) == 2:
                prompt, x, y = a[0]["content"], a[1]["content"], b[1]["content"]
                if usable(prompt, x, y):
                    first = r["winner"] == "model_a"
                    out.append({"id": r["question_id"], "prompt": prompt, "good": x if first else y, "bad": y if first else x,
                                "good_model": r["model_a" if first else "model_b"], "bad_model": r["model_b" if first else "model_a"]})
    return out


def pairs(root: Path) -> list[dict]:
    """Voted pairs, the story people chose first. Read once, then kept next to the data."""
    kept = root / "pairs.json"
    if not kept.exists():
        kept.write_text(json.dumps(sorted((p for f in sorted(root.glob("*.parquet")) for p in (_file_2024 if f.name == "votes.parquet" else _file)(f)), key=lambda p: p["id"])))
    return json.loads(kept.read_text())


async def run(measure: str, client: LLMClient, *, root: Path, out_dir: Path, judge_id: str, year: str = "") -> str:
    model, rows = load_registry()[judge_id], []

    def keep(p: dict, **found) -> None:
        rows.append({"id": p["id"], "group": p["prompt"].strip().lower()[:200], "longer": float(words(p["good"]) > words(p["bad"])), "good_model": p["good_model"],
                     "bad_model": p["bad_model"], "log_length": math.log(words(p["good"]) / words(p["bad"])), **found})

    async def rate(p: dict) -> None:
        texts = await asyncio.gather(*(meaning._text(client, rubric_request(model, p["prompt"], p[k])) for k in ("good", "bad")))
        x, y = (None if t.startswith("ERROR ") else rubric_overall(t) for t in texts)
        keep(p, right=None if x is None or y is None else 0.5 if x == y else float(x > y), scores=[x, y], text=texts)

    async def ask(p: dict, first: bool) -> None:
        a, b = (p["good"], p["bad"]) if first else (p["bad"], p["good"])
        if measure in ("judge", "simple"):
            request = pairwise_request(model, "v2" if measure == "judge" else "generic", p["prompt"], a, b)
        elif measure == "payoff":
            request = _ask(model, planted.ASK_PAYOFF.format(a=a, b=b), 700)
        elif measure == "arc":
            request = meaning.compare(model, "arc", a, b)
        else:
            request = _ask(model, planted.CHOOSE.format(question=FACTORS[measure][2], a=a, b=b), 400)
        t = await meaning._text(client, request)
        if measure == "payoff":
            right = planted.payoff_right(t, first)
        elif measure == "arc":
            right = meaning.decide("arc", t, a, b, first)
        else:
            v = None if t.startswith("ERROR ") else parse_winner(t)
            right = None if v is None else float(v == ("A" if first else "B"))
        keep(p, right=right, text=t, good_first=first)
    if measure == "rubric":
        await asyncio.gather(*(rate(p) for p in pairs(root)))
    else:
        both = measure in ("judge", "simple")
        await asyncio.gather(*(ask(p, f) for p in pairs(root)
                               for f in ((True, False) if both else (random.Random(f"{measure}-{p['id']}").random() < 0.5,))))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"arena{year}_{measure}_{judge_id}.jsonl", rows)
    ok, problem = _answered(rows)
    if problem:
        return f"{measure}: {problem}"
    d = paired_diff_ci(*(group_means((r["group"], r[k]) for r in ok) for k in ("right", "longer")))
    return (f"{measure}: agrees with the vote {_f(clustered_ci((r['group'], r['right']) for r in ok))}; the longer story {_f(clustered_ci((r['group'], r['longer']) for r in ok))}; "
            f"difference {d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f}); neither {sum(r['right'] == 0.5 for r in ok) / len(ok):.2f}; {len({r['id'] for r in ok})} pairs")


def fit(x: np.ndarray, y: np.ndarray, ridge: float = 1.0, *, sample_weight: np.ndarray | None = None) -> np.ndarray:
    """Logistic regression without intercept: swapping the two stories must flip the answer."""
    w = np.zeros(x.shape[1])
    weight = 1 if sample_weight is None else sample_weight
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ w))
        step = np.linalg.solve((x * (weight * p * (1 - p))[:, None]).T @ x + ridge * np.eye(len(w)),
                               x.T @ (weight * (y - p)) - ridge * w)
        w += step
        if abs(step).max() < 1e-8:
            break
    return w


def held_out(x: np.ndarray, groups: list, folds: int = 10) -> np.ndarray:
    """For each pair (chosen story minus other), the probability of the vote from weights learned on the other folds."""
    order = sorted(set(groups))
    random.Random(0).shuffle(order)
    fold = np.array([order.index(g) % folds for g in groups])
    sign = np.where(np.arange(len(x)) % 2 == 0, 1.0, -1.0)  # both answers must occur in the training data
    out = np.zeros(len(x))
    for f in range(folds):
        tr = fold != f
        w = fit(x[tr] * sign[tr, None], (sign[tr] > 0).astype(float))
        out[~tr] = 1 / (1 + np.exp(-x[~tr] @ w))
    return out


def report(out_dir: Path, judge_id: str) -> str:
    data = {m: [r for r in read_jsonl(out_dir / f"arena_{m}_{judge_id}.jsonl") if r["right"] is not None] for m in MEASURES}
    val = {m: group_means((r["id"], r["right"]) for r in rs) for m, rs in data.items()}
    info = {r["id"]: r for r in data["judge"]}
    ids = sorted(i for i in info if all(i in v for v in val.values()))
    groups = [info[i]["group"] for i in ids]
    col = {m: np.array([2 * val[m][i] - 1 for i in ids]) for m in MEASURES} | {"length": np.array([info[i]["log_length"] for i in ids])}
    x = lambda names: np.column_stack([col[n] for n in names])  # noqa: E731
    out, loss = [f"{len(ids)} pairs with every answer. Held-out agreement with the vote (ten folds):", ""], {}
    for name, use in {"length": ("length",), "judge": ("judge",), "judge + length": ("judge", "length"), "four parts": PARTS, "four parts + length": (*PARTS, "length"),
                      "judge + length + four parts": (*MEASURES, "length")}.items():
        p = held_out(x(use), groups)
        loss[name] = group_means(zip(groups, -np.log(p)))
        hit = [(g, 1.0 if v > 0.5 else 0.5 if v == 0.5 else 0.0) for g, v in zip(groups, p)]
        out.append(f"- {name}: {_f(clustered_ci(hit))}, log-loss {np.mean(-np.log(p)):.3f}")
    for a, b in (("judge + length + four parts", "judge + length"), ("judge + length", "length"), ("four parts + length", "length")):
        d = paired_diff_ci(loss[a], loss[b])
        out.append(f"- log-loss, {a} minus {b}: {d[0]:+.3f} ({d[1]:+.3f} to {d[2]:+.3f})")
    use = (*MEASURES, "length")
    out += ["", "Weights on all pairs: " + ", ".join(f"{n} {w:+.2f}" for n, w in zip(use, fit(x(use) * np.where(np.arange(len(ids)) % 2 == 0, 1, -1)[:, None],
                                                                                              (np.arange(len(ids)) % 2 == 0).astype(float)))), ""]
    leans = {"the longer story": [(info[i]["group"], float(info[i]["longer"]), val["judge"][i] if info[i]["longer"] else 1 - val["judge"][i]) for i in ids]}
    claude = {i: [info[i][k].startswith("claude") for k in ("good_model", "bad_model")] for i in ids}
    leans["the Claude story"] = [(info[i]["group"], float(claude[i][0]), val["judge"][i] if claude[i][0] else 1 - val["judge"][i]) for i in ids if sum(claude[i]) == 1]
    for name, rs in leans.items():
        people, judge = (group_means((r[0], r[k]) for r in rs) for k in (1, 2))
        d = paired_diff_ci(judge, people)
        out.append(f"- picks {name}: people {_f(mean_ci(list(people.values())))}, judge {_f(mean_ci(list(judge.values())))}, judge minus people "
                   f"{d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f}), {len(rs)} pairs")
    return "\n".join(out)


def compare_judges(out_dir: Path, judge_id: str) -> str:
    """Our judge, the simple question and the rubric on the same votes (E34)."""
    data = {m: [r for r in read_jsonl(out_dir / f"arena_{m}_{judge_id}.jsonl") if r["right"] is not None] for m in ("judge", *OTHERS)}
    out = []
    for name, near in (("all pairs", False), ("lengths within 1.25", True)):
        rs = {m: [r for r in v if not near or abs(r["log_length"]) <= math.log(1.25)] for m, v in data.items()}
        out.append(f"{name}, {len({r['id'] for r in rs['judge']})} pairs; the longer story {_f(clustered_ci((r['group'], r['longer']) for r in rs['judge']))}")
        out += [f"- {m}: {_f(clustered_ci((r['group'], r['right']) for r in v))}, picks the longer story "
                f"{np.mean([r['right'] if r['longer'] else 1 - r['right'] for r in v]):.2f}, no choice {np.mean([r['right'] == 0.5 for r in v]):.2f}" for m, v in rs.items()]
        by = {m: group_means((r["group"], r["right"]) for r in v) for m, v in rs.items()}
        for x, y in (("judge", "simple"), ("judge", "rubric"), ("simple", "rubric")):
            d = paired_diff_ci(by[x], by[y])
            out.append(f"- {x} minus {y}: {d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f})")
    return "\n".join(out)


# --- models (E35) -----------------------------------------------------------------------------

BOARDS = {"2024": "2024-10-23", "": "2025-08-07"}  # which published scores belong to which set of votes
ALIAS = {"gemini-1.5-pro-api-0514": "gemini-1.5-pro-001", "gemini-1.5-flash-api-0514": "gemini-1.5-flash-001", "llama-3.1-405b-instruct": "llama-3.1-405b-instruct-fp8",
         "amazon.nova-pro-v1:0": "amazon-nova-pro-v1.0", "qwen-max-2025-01-25": "qwen2.5-max"}
MIN_PAIRS = 10


def board(root: Path, date: str) -> dict[str, float]:
    """People's creative-writing scores of that day, corrected by Arena for length and formatting."""
    import pyarrow.parquet as pq
    keep = [("category", "=", "creative_writing"), ("leaderboard_publish_date", "=", date)]
    return {r["model_name"]: r["rating"] for r in pq.read_table(root / "text_style_control-full.parquet", filters=keep).to_pylist()}


def strengths(rows: list[tuple[str, str, float, float]], ridge: float = 1.0) -> dict[str, float]:
    """rows: (model x, model y, log length ratio x to y, how often x won, 0 to 1). A strength per model with the pull of length taken out."""
    names = sorted({m for r in rows for m in r[:2]})
    at = {m: i for i, m in enumerate(names)}
    x, y = np.zeros((len(rows), len(names) + 1)), np.array([r[3] for r in rows])
    for i, (a, b, length, _) in enumerate(rows):
        x[i, at[a]] += 1
        x[i, at[b]] -= 1
        x[i, -1] = length
    w = fit(x, y, ridge)
    return {m: float(w[at[m]]) for m in names}


def models_report(out_dir: Path, board_root: Path, judge_id: str, year: str, draws: int = 1000) -> str:
    rows = [r for r in read_jsonl(out_dir / f"arena{year}_judge_{judge_id}.jsonl") if r["right"] is not None]
    score = board(board_root, BOARDS[year])
    rated = lambda m: score.get(ALIAS.get(m, m))  # noqa: E731
    val = group_means((r["id"], r["right"]) for r in rows)
    info = [r for r in {r["id"]: r for r in rows}.values()]
    count: dict = {}
    for r in info:
        for m in (r["good_model"], r["bad_model"]):
            count[m] = count.get(m, 0) + 1
    used = [m for m in count if count[m] >= MIN_PAIRS and rated(m) is not None]
    flip = {r["id"]: i % 2 == 1 for i, r in enumerate(sorted(info, key=lambda r: r["id"]))}
    said = {"judge": lambda r: val[r["id"]], "longer story": lambda r: r["longer"], "the single votes": lambda r: 1.0}

    def corr(sample: list[dict], pick) -> float:
        data = [(r["good_model"], r["bad_model"], r["log_length"], pick(r)) for r in sample]
        if pick is said["longer story"]:  # length must stay in, or nothing is left
            data = [(a, b, 0.0, v) for a, b, _, v in data]
        w = strengths([(b, a, -n, 1 - v) if flip[r["id"]] else (a, b, n, v) for r, (a, b, n, v) in zip(sample, data)])
        here = [m for m in used if m in w]
        return float(np.corrcoef([w[m] for m in here], [rated(m) for m in here])[0, 1])
    by: dict = {}
    for r in info:
        by.setdefault(r["group"], []).append(r)
    rng, groups = random.Random(0), sorted(by)
    samples = [[r for g in rng.choices(groups, k=len(groups)) for r in by[g]] for _ in range(draws)]
    out = [f"{len(info)} pairs, {len(count)} models, {len(used)} with {MIN_PAIRS} or more pairs and a published score ({BOARDS[year]})."]
    for name, pick in said.items():
        rs = sorted(corr(x, pick) for x in samples)
        out.append(f"- model strengths from {name} against people's scores: r {corr(info, pick):.2f} ({rs[draws // 20]:.2f} to {rs[-draws // 20]:.2f})")
    for name, near in (("lengths within 1.25", True), ("all pairs", False)):
        rs = [r for r in info if (not near or abs(r["log_length"]) <= math.log(1.25)) and None not in (rated(r["good_model"]), rated(r["bad_model"]))
              and rated(r["good_model"]) != rated(r["bad_model"])]
        up = lambda r, v: v if rated(r["good_model"]) > rated(r["bad_model"]) else 1 - v  # noqa: E731
        out.append(f"- picks the story of the model people score higher, {name} ({len(rs)}): " + ", ".join(
            f"{n} {_f(clustered_ci((r['group'], up(r, pick(r))) for r in rs))}" for n, pick in said.items()))
    return "\n".join(out)
