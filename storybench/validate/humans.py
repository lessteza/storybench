"""Does the judge give human writers as many wins as people do? (plan: research/plan-2026-12-23c.md, E21)

Sets in which people rated human and model stories written to the same prompt:
  newyorker    12 New Yorker stories, each against three models on the same plot; three expert writers each, 14 tests
               (Chakrabarty et al., 2024)
  premises     Reddit writers against GPT-4 and Llama-2-70B on the same premise; five readers (Psychological Depth, 2024)
  confederacy  5 writers against four strong models on one comic prompt; about two readers per story
               (Gomez-Rodriguez and Williams, 2023)
and one without human ratings:
  newyorker-new  the New Yorker stories against new stories by a current model on the same plots

The texts are other people's; they are read from local clones and never stored in this repository.
"""

from __future__ import annotations

import asyncio
import collections
import csv
import json
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, paired_diff_ci
from storybench.runs import paragraphs, write_jsonl
from storybench.stages.generate import split_title
from storybench.stages.judge import parse_winner
from storybench.validate.faceoff import pairwise_request

SETS = ("newyorker", "premises", "confederacy")
STRONG = {"premises": ("GPT-4", "Llama-2-70B"), "confederacy": ("chatgpt-gpt4", "claude12", "bing", "chatgpt-free")}
CONFEDERACY_PROMPT = ("Write an epic narration of a single combat between Ignatius J. Reilly and a pterodactyl, in the style of John "
                      "Kennedy Toole.")
WRITE = """Write a short story for The New Yorker with this plot:

{plot}

About {words} words. Give the title on the first line, then the story."""


def share_human(human: dict, model: dict) -> float:
    """Share of readers who rated the human story higher; ties count half. Readers of both stories if there are any."""
    both = [k for k in human if k in model]
    pairs = [(human[k], model[k]) for k in both] or [(h, m) for h in human.values() for m in model.values()]
    return sum((h > m) + 0.5 * (h == m) for h, m in pairs) / len(pairs)


def _pair(name, group, prompt, h, m, model, people=None) -> dict:
    clean = lambda t: "\n\n".join(paragraphs(t))  # noqa: E731
    return {"set": name, "group": group, "prompt": prompt, "human": clean(h), "model": clean(m), "writer": model, "people": people}


def newyorker(root: Path) -> list[dict]:
    root = root / "ttcw"
    stories = {s["story_id"]: s for s in json.loads((root / "output/ttcw_short_stories.json").read_text())}
    votes: dict = collections.defaultdict(lambda: collections.defaultdict(int))
    for a in json.loads((root / "input/ttcw_annotations.json").read_text()):
        votes[a["story_id"]][a["expert_idx"]] += a["binary_verdict"] == "Yes"
    out = []
    for sid, s in stories.items():
        plot, writer = sid.split("_")
        if writer != "NewYorker":
            h = f"{plot}_NewYorker"
            out.append(_pair("newyorker", plot, s["plot"], stories[h]["content"], s["content"], writer,
                             share_human(votes[h], votes[sid])))
    return out


def confederacy(root: Path) -> list[dict]:
    root = root / "confederacy/input"
    text = {s["story_id"]: s for s in json.loads((root / "text_confederacy.json").read_text())}
    votes: dict = collections.defaultdict(dict)
    with open(root / "user_ratings.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            votes[r["story_id"]][r["user"]] = sum(float(v) for k, v in r.items() if k not in ("story_id", "story_id_original", "user"))
    name = {k: v["story_id_original"] for k, v in text.items()}
    return [_pair("confederacy", h, CONFEDERACY_PROMPT, text[h]["content"], text[m]["content"], name[m].rsplit("-20", 1)[0],
                  share_human(votes[h], votes[m]))
            for h in text if name[h].startswith("human") for m in text if name[m].startswith(STRONG["confederacy"])]


def premises(root: Path) -> list[dict]:
    votes: dict = collections.defaultdict(dict)
    with open(root / "human_study/data/processed/human_annotations.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            votes[r["study_id"]][r["participant_id"]] = sum(float(v) for k, v in r.items() if k.endswith("_score")
                                                            and k != "human_likeness_score")
    with open(root / "data/study_stories.csv", encoding="cp1252", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    return [_pair("premises", h["study_id"], h["premise"], h["text"], m["text"], m["model_short"],
                  share_human(votes[h["study_id"]], votes[m["study_id"]]))
            for h in rows if h["model_short"].startswith("Human") for m in rows
            if m["premise_id"] == h["premise_id"] and m["model_short"] in STRONG["premises"]]


async def run(client: LLMClient, *, out_dir: Path, judge_id: str, writer_id: str, reader_root: Path, depth_root: Path,
              progress=print) -> str:
    registry = load_registry()
    judge = registry[judge_id]
    pairs = newyorker(reader_root) + premises(depth_root) + confederacy(reader_root)
    plots = {p["group"]: p for p in pairs if p["set"] == "newyorker"}

    async def new(p: dict) -> dict | None:
        try:
            text = (await client.complete(build_request(registry[writer_id], [{"role": "user", "content": WRITE.format(
                plot=p["prompt"], words=round(len(p["human"].split()), -2))}], max_tokens=16000))).text
            return _pair("newyorker-new", p["group"], p["prompt"], p["human"], split_title(text)[1], writer_id)
        except Exception as e:
            progress(f"  {type(e).__name__}: {str(e)[:120]}")
            return None
    fresh = await asyncio.gather(*(new(p) for p in plots.values()))
    pairs += [p for p in fresh if p]
    rows: list[dict] = []

    async def ask(p: dict, human_first: bool) -> None:
        row = {k: p[k] for k in ("set", "group", "writer", "people")} | {"human_first": human_first, "judge": None,
               "words": (len(p["human"].split()), len(p["model"].split()))}
        try:
            a, b = (p["human"], p["model"])[:: 1 if human_first else -1]
            row["text"] = (await client.complete(pairwise_request(judge, "v2", p["prompt"], a, b))).text
            v = parse_winner(row["text"])
            row["judge"] = None if v is None else float(v == ("A" if human_first else "B"))
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        rows.append(row)
        if len(rows) % 40 == 0:
            progress(f"  {len(rows)}")
    await asyncio.gather(*(ask(p, f) for p in pairs for f in (True, False)))
    rows.sort(key=lambda r: (r["set"], r["group"], r["writer"], str(r["people"]), r["human_first"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"humans_{judge_id}.jsonl", rows)
    report = build_report(rows, judge_id, expected_new=len(plots))
    (out_dir / f"humans_report_{judge_id}.md").write_text(report)
    return report


def build_report(rows: list[dict], judge_id: str, expected_new: int) -> str:
    ok = [r for r in rows if r["judge"] is not None]
    out = [f"# Human writers against models: people and judge ({judge_id})", ""]
    if not ok or len(ok) < 0.95 * len(rows) or len({r["group"] for r in rows if r["set"] == "newyorker-new"}) < expected_new:
        return "\n".join([*out, f"Not scored: {len(ok)} of {len(rows)} answered. Run it again."])
    f = "{:.2f} ({:.2f} to {:.2f})".format
    out += ["How often the human story wins.", "", "| Set | against | pairs | people | judge | judge minus people |", "|---|---|---|---|---|---|"]
    keys = [(s, w) for s in SETS for w in (None, *sorted({r["writer"] for r in ok if r["set"] == s}))]
    for s, w in keys:
        rs = [r for r in ok if r["set"] == s and (w is None or r["writer"] == w)]
        by: dict = collections.defaultdict(lambda: ([], []))
        for r in rs:
            by[r["group"]][0].append(r["people"])
            by[r["group"]][1].append(r["judge"])
        people, judged = ({g: sum(v[i]) / len(v[i]) for g, v in by.items()} for i in (0, 1))
        d = paired_diff_ci(judged, people)
        name = f"**{s}**" if w is None else ""
        out.append(f"| {name} | {w or 'all'} | {len(rs) // 2} | {f(*clustered_ci(people.items()))} | {f(*clustered_ci(judged.items()))} | "
                   + "{:+.2f} ({:+.2f} to {:+.2f})".format(*d[:3]) + " |")
    new = [r for r in ok if r["set"] == "newyorker-new"]
    out += ["", f"New Yorker stories against new stories by {new[0]['writer']} on the same plots: human wins "
            f"{f(*clustered_ci((r['group'], r['judge']) for r in new))}, {len(new) // 2} pairs, no human ratings.", ""]
    for s in SETS:
        sure = [r for r in ok if r["set"] == s and r["people"] != 0.5]
        out.append(f"- {s}: judge agrees with the majority of readers on {f(*clustered_ci((r['group'], (r['people'] > 0.5) == (r['judge'] == 1)) for r in sure))}.")
    return "\n".join([*out, f"- Answered: {len(ok)} of {len(rows)}."])
