"""The factor grid: does a measure see the one thing it is about, and only that? (plan: research/plan-2026-12-23c.md)

One model edits a human story so that a single factor gets weaker, and makes a control edit of the same size that weakens
none. Another model answers one question per factor. Every comparison is weakened version against control, so both sides were
edited and traces of editing give nothing away.

  screen  which stories contain the factors at all
  edit    write the versions
  judge   weakened against control, same story
  across  weakened story X against control story Y, and the reverse, so the stories' own quality cancels out
  people  each question on 100 pairs of human stories where readers upvoted one
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, paired_diff_ci
from storybench.runs import paragraphs, parse_json, read_jsonl, write_jsonl
from storybench.stages.judge import judge_request, parse_winner
from storybench.validate.litbench import fresh_pairs

# factor: (what it is, how to weaken it, the measure's question)
FACTORS = {
    "goal": ("someone in the story wants something, and failing would cost them",
             "Remove or blur what the character wants, why it matters and what failing would cost. The same events still happen.",
             "In which story is it clearer what someone wants, and what it would cost them to fail?"),
    "inner": ("we get what a character thinks or feels, from the inside",
              "Replace thoughts, feelings and bodily sensations with plain outward facts. What happens and what is wanted stay.",
              "Which story lets you share more of what a character thinks or feels, from the inside?"),
    "humor": ("lines that are meant to be funny",
              "Turn each joke, comic image or funny reply into a plain, serious statement with the same content.",
              "Which story is funnier, going by lines that are meant to be funny and work?"),
    "threat": ("something bad could happen to someone, and it is not settled whether it will",
               "Make it clear early that nobody will come to harm, or make the possible harm trivial. What people want stays.",
               "In which story does it feel more likely that something bad could still happen, without it being settled?"),
    "voice": ("characters who can be told apart by how they talk",
              "Make all characters speak in the same neutral way. What they say stays the same.",
              "In which story could you tell the speakers apart more easily by how they talk, without their names?"),
    "image": ("lines that let you see, hear, smell or touch the scene",
              "Replace things one can see, hear, smell or touch with a summary of the same facts.",
              "Which story has more lines that you can see, hear, smell or touch in your mind?"),
    "hint": ("something early that turns out to matter later",
             "Remove or replace the early signs of what comes later. The later event itself stays as it is.",
             "In which story does more of what comes early turn out to matter later?"),
    "odd": ("an event that breaks how such situations normally go",
            "Replace what breaks the normal course of such a situation with what usually happens there.",
            "In which story does more happen that breaks how such situations normally go?"),
    "meaning": ("a meaning beyond the events that the reader has to work out",
                "State the point of the story outright, in the narrator's voice, where it was left for the reader to see.",
                "Which story means something beyond its events and leaves more of that for the reader to work out?"),
}
PILOT = ("goal", "inner", "humor", "threat")
PARTS = ("screen", "edit", "judge", "across", "people")
PEOPLE_PAIRS = 100  # the same fresh pairs as the test of Pull
CONTROL, ORIGINAL, HUMAN, GENERAL = "control", "original", "human", "ordinary judge"
POOLS = {"pilot": (0, 80), "main": (80, 187), "polish": (187, 10**6)}  # candidate stories, no overlap
N_STORIES = 14
PRESENT, AT_LEAST = 2, 3  # a factor counts as present from "clearly"; a story needs this many of the factors asked for
MIN_ANSWERED = 0.95

SCREEN = """Read this story and say how strongly each of these is present.

{factors}

=== STORY ===
{story}

For each: 0 = absent, 1 = a trace, 2 = clearly present, 3 = central to the story. Be strict: most stories do not have most of these.
Answer as JSON, with these names: {{"{names}": number}}"""

EDIT = """Below is a story. Make a version in which exactly one thing is weaker, and everything else is as before.

WHAT TO WEAKEN: {what}.
HOW: {how}

KEEP AS STRONG AS THEY ARE:
{keep}

{rules}

=== STORY ===
{story}

Answer as JSON: {{"edits": [{{"old": "...", "new": "..."}}]}}"""

CONTROL_EDIT = """Below is a story. Reword some passages so that nothing about the story gets stronger or weaker.

KEEP AS STRONG AS THEY ARE:
{keep}

Reword {passages} passages from different parts of the story, about {words} words in all. Say the same thing with the same effect in other
words of equal quality.

{rules}

=== STORY ===
{story}

Answer as JSON: {{"edits": [{{"old": "...", "new": "..."}}]}}"""

COPYEDIT = """Copyedit this story the way a careful editor would. Correct every error and smooth every clumsy sentence, in the author's
voice. Keep every event, detail, joke, feeling and line of dialogue, the paragraphs, and the length within five percent. Answer
with the story only.

{story}"""

RULES = """RULES
- Give a list of replacements. "old" is copied from the story letter by letter, long enough to occur only once, and stays inside one
  paragraph. Passages do not overlap.
- "new" is about as long as "old", in the same voice, and as well written.
- Change as little as you can, and at most a quarter of the story.
- The result must read as a finished story, with no gaps, contradictions or comments."""

ASK = """Compare two stories on one thing only.

{question}

Everything else is beside the point: which story is better, longer, more polished or more to your taste.

=== STORY A ===
{a}

=== STORY B ===
{b}

Quote the one or two lines of each story that matter most for this question, or say that there are none. If they are close, still
choose. Finish with one line: WINNER: A or WINNER: B"""


def _ask(model, text: str, max_tokens: int, json_mode: bool = False, attempt: int = 0) -> dict:
    return build_request(model, [{"role": "user", "content": text}], max_tokens=max_tokens, temperature=0, seed=0,
                         json_mode=json_mode, attempt=attempt)


def candidates(pool: str = "pilot") -> list[dict]:
    """Upvoted human stories of 300-650 words; the first 100 fresh prompts are left for the test of Pull."""
    out = []
    for i, p in enumerate(fresh_pairs()):
        if i >= 100 and 300 <= len(p["chosen_story"].split()) <= 650:
            out.append({"id": i, "prompt": p["prompt"].replace("[WP]", "").strip(),
                        "text": "\n\n".join(paragraphs(p["chosen_story"]))})
    return out[slice(*POOLS[pool])]


def choose(screened: list[dict], factors: tuple[str, ...], n: int) -> list[int]:
    """Stories with most of the factors, added one by one so that the rarest factor so far gains most."""
    has = {r["id"]: present(r["scores"], factors) for r in screened if r.get("scores")}
    pool = [i for i in sorted(has) if len(has[i]) >= min(AT_LEAST, len(factors))]
    out: list[int] = []
    while pool and len(out) < n:
        count = {f: sum(f in has[i] for i in out) for f in factors}
        best = max(pool, key=lambda i: sum(1 / (1 + count[f]) for f in has[i]))
        pool.remove(best)
        out.append(best)
    return out


def present(scores: dict, factors: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f for f in factors if scores[f] >= PRESENT)


def apply_edits(text: str, edits) -> tuple[str, dict]:
    """The edited story, and how much changed. An edit counts only if its passage occurs exactly once."""
    done = asked = words = 0
    new = text
    for e in edits if isinstance(edits, list) else []:
        old, sub = (str(e.get(k) or "").strip() for k in ("old", "new")) if isinstance(e, dict) else ("", "")
        asked += 1
        if not old or old == sub or text.count(old) != 1 or new.count(old) != 1:
            continue
        new = new.replace(old, sub)
        done += 1
        words += len(old.split())
    n = max(1, len(text.split()))
    return re.sub(r"\n{3,}", "\n\n", new).strip(), {"applied": done, "asked": asked, "changed": words / n,
                                                    "length": len(new.split()) / n}


def usable(stats: dict) -> bool:
    return stats["applied"] >= 1 and stats["applied"] >= 0.8 * stats["asked"] and 0.75 <= stats["length"] <= 1.25


def plan_judge(versions: dict, factors: tuple[str, ...]) -> list[dict]:
    """Every question on every weakened version against its control, plus control against original."""
    jobs = []
    for sid, v in versions.items():
        for q in (*factors, GENERAL):
            for edit in factors:
                if edit in v and CONTROL in v:
                    jobs.append({"group": sid, "question": q, "edit": edit, "keep": v[CONTROL], "weak": v[edit]})
            if CONTROL in v:
                jobs.append({"group": sid, "question": q, "edit": CONTROL, "keep": v[ORIGINAL], "weak": v[CONTROL]})
            if HUMAN in v:
                jobs.append({"group": sid, "question": q, "edit": HUMAN, "keep": v[HUMAN], "weak": v[ORIGINAL]})
    return jobs


def plan_across(versions: dict, factors: tuple[str, ...], questions: tuple[str, ...] | None = None) -> list[dict]:
    """Stories in a ring; each neighbouring pair is asked twice, with the weakened version on either side."""
    jobs = []
    for edit in factors:
        ids = [i for i, v in versions.items() if edit in v]
        for k, x in enumerate(ids if len(ids) > 2 else []):
            y = ids[(k + 1) % len(ids)]
            for q in questions or (edit,):
                for weak, keep in ((x, y), (y, x)):
                    jobs.append({"group": f"{x}-{y}", "question": q, "edit": edit, "keep": versions[keep][CONTROL],
                                 "weak": versions[weak][edit]})
    return jobs


def load_versions(out_dir: Path, factors: tuple[str, ...]) -> dict:
    out: dict = {}
    for r in read_jsonl(out_dir / "versions.jsonl"):
        if r["edit"] in (ORIGINAL, HUMAN) or r["ok"]:
            out.setdefault(r["id"], {})[r["edit"]] = r["text"]
    return {k: v for k, v in out.items() if CONTROL in v and any(f in v for f in factors)}


def _tag(factors) -> str:
    return "pilot" if tuple(factors) == PILOT else "-".join(factors)


async def run(part: str, client: LLMClient, *, out_dir: Path, judge_id: str, editor_id: str,
              factors: tuple[str, ...] = PILOT, n: int = N_STORIES, pool: str = "pilot", progress=print) -> str:
    registry = load_registry()
    judge, editor = registry[judge_id], registry[editor_id]
    out_dir = out_dir / "grid" / ("" if pool == "pilot" else pool) / _tag(factors)
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0

    def tick():
        nonlocal done
        done += 1
        if done % 40 == 0:
            progress(f"  {done}")

    async def text_of(request) -> str:
        try:
            return (await client.complete(request)).text
        except Exception as e:
            return f"ERROR {type(e).__name__}: {str(e)[:200]}"
        finally:
            tick()

    if part == "screen":
        async def one(s: dict) -> dict:
            got = parse_json(await text_of(_ask(judge, SCREEN.format(
                factors="\n".join(f"- {k}: {v[0]}" for k, v in FACTORS.items()), story=s["text"],
                names='": number, "'.join(FACTORS)), 300, True))) or {}
            try:
                return {"id": s["id"], "scores": {k: int(got[k]) for k in FACTORS}}
            except (KeyError, TypeError, ValueError):
                return {"id": s["id"], "scores": None}
        rows = await asyncio.gather(*(one(s) for s in candidates(pool)))
        write_jsonl(out_dir.parent / "screen.jsonl", rows)
        return screen_report(rows, factors, n)

    if part == "edit":
        stories = {s["id"]: s for s in candidates(pool)}
        screened = {r["id"]: r["scores"] for r in read_jsonl(out_dir.parent / "screen.jsonl")}
        chosen = choose([{"id": i, "scores": s} for i, s in screened.items() if i in stories], factors, n)
        rows = []

        async def edit(s: dict, name: str, prompt: str) -> dict:
            for attempt in range(3):
                got = parse_json(await text_of(_ask(editor, prompt, 6000, True, attempt)))
                text, stats = apply_edits(s["text"], (got or {}).get("edits"))
                if usable(stats):
                    break
            row = {"id": s["id"], "edit": name, "ok": usable(stats), **stats, "text": text}
            rows.append(row)
            return row

        async def story(s: dict) -> None:
            if pool != "pilot":  # work from a copyedited text, so that every version is equally the editor's
                clean = "\n\n".join(paragraphs(await text_of(_ask(editor, COPYEDIT.format(story=s["text"]), 6000))))
                if clean.startswith("ERROR ") or not 0.85 <= len(clean.split()) / len(s["text"].split()) <= 1.15:
                    return
                rows.append({"id": s["id"], "edit": HUMAN, "ok": True, "text": s["text"]})
                s = {**s, "text": clean}
            rows.append({"id": s["id"], "edit": ORIGINAL, "ok": True, "text": s["text"]})
            here = present(screened[s["id"]], factors)
            keep = lambda skip=None: "\n".join(f"- {FACTORS[f][0]}" for f in here if f != skip)  # noqa: E731
            got = await asyncio.gather(*(edit(s, f, EDIT.format(
                what=FACTORS[f][0], how=FACTORS[f][1], keep=keep(f), rules=RULES, story=s["text"])) for f in here))
            size = sorted(r["changed"] for r in got)[len(got) // 2]
            passages = sorted(r["applied"] for r in got)[len(got) // 2]
            await edit(s, CONTROL, CONTROL_EDIT.format(
                keep=keep(), passages=max(2, passages), words=max(20, round(size * len(s["text"].split()), -1)), rules=RULES,
                story=s["text"]))
        await asyncio.gather(*(story(stories[i]) for i in chosen))
        rows.sort(key=lambda r: (r["id"], r["edit"]))
        write_jsonl(out_dir / "versions.jsonl", rows)
        return edit_report(rows, factors)

    if part == "people":
        rows = []

        async def choice(i: int, p: dict, q: str, up_first: bool) -> None:
            a, b = (p["chosen_story"], p["rejected_story"])[:: 1 if up_first else -1]
            text = await text_of(_ask(judge, ASK.format(question=FACTORS[q][2], a=a, b=b), 500))
            v = None if text.startswith("ERROR ") else parse_winner(text)
            rows.append({"group": i, "question": q, "keep_first": up_first,
                         "right": None if v is None else v == ("A" if up_first else "B"),
                         "longer": len(p["chosen_story"].split()) > len(p["rejected_story"].split()), "text": text})
        await asyncio.gather(*(choice(i, p, q, first) for i, p in enumerate(fresh_pairs()[:PEOPLE_PAIRS]) for q in factors
                               for first in (True, False)))
        rows.sort(key=lambda r: (r["group"], r["question"], r["keep_first"]))
        write_jsonl(out_dir / f"people_{judge_id}.jsonl", rows)
        report = people_report(rows, factors, judge_id)
        (out_dir / f"people_report_{judge_id}.md").write_text(report)
        return report

    versions = load_versions(out_dir, factors)
    prompts = {s["id"]: s["prompt"] for s in candidates(pool)}
    jobs = plan_judge(versions, factors) if part == "judge" else plan_across(versions, factors)
    rows = []

    async def ask(job: dict, keep_first: bool) -> None:
        a, b = (job["keep"], job["weak"]) if keep_first else (job["weak"], job["keep"])
        request = (judge_request(judge, "v2", prompts[job["group"]], a, b) if job["question"] == GENERAL else
                   _ask(judge, ASK.format(question=FACTORS[job["question"]][2], a=a, b=b), 500))
        text = await text_of(request)
        v = None if text.startswith("ERROR ") else parse_winner(text)
        rows.append({"group": job["group"], "question": job["question"], "edit": job["edit"], "keep_first": keep_first,
                     "right": None if v is None else v == ("A" if keep_first else "B"), "text": text})
    await asyncio.gather(*(ask(j, first) for j in jobs for first in (True, False)))
    rows.sort(key=lambda r: (str(r["group"]), r["question"], r["edit"], r["keep_first"]))
    write_jsonl(out_dir / f"{part}_{judge_id}.jsonl", rows)
    report = judge_report(rows, factors, judge_id) if part == "judge" else across_report(rows, factors, judge_id)
    (out_dir / f"{part}_report_{judge_id}.md").write_text(report)
    return report


def people_report(rows: list[dict], factors, judge_id: str) -> str:
    ok, problem = _answered(rows)
    head = [f"# Factor questions on people's choices: {judge_id}", ""]
    if problem:
        return "\n".join([*head, problem])
    of = {q: group_means((r["group"], r["right"]) for r in ok if r["question"] == q) for q in factors}
    longer = {r["group"]: r["longer"] for r in ok}
    out = [*head, "How often the story that has more of the factor is the one readers upvoted.", "",
           "| Factor | agrees with people | same answer in both orders |", "|---|---|---|"]
    out += [f"| {q} | {_f(clustered_ci(of[q].items()))} | {sum(v in (0, 1) for v in of[q].values()) / len(of[q]):.2f} |" for q in factors]
    out += [f"| (the longer story) | {_f(clustered_ci(longer.items()))} | |", "",
            "How often two factors pick the same story (1.00 = one measure under two names, 0.50 = unrelated):", "",
            "| | " + " | ".join(factors) + " |", "|---" * (len(factors) + 1) + "|"]
    for a in factors:
        same = []
        for b in factors:
            both = [g for g in of[a] if of[a][g] in (0, 1) and of[b].get(g) in (0, 1)]
            same.append("" if a == b else f"{sum(of[a][g] == of[b][g] for g in both) / max(1, len(both)):.2f}")
        out.append(f"| {a} | " + " | ".join(same) + " |")
    return "\n".join([*out, "", f"Answered: {len(ok)} of {len(rows)}."])


def screen_report(rows: list[dict], factors, n: int) -> str:
    ok = [r["scores"] for r in rows if r["scores"]]
    out = [f"Screened {len(ok)} of {len(rows)} stories.", "", "| Factor | absent | trace | clear | central |", "|---|---|---|---|---|"]
    out += [f"| {f} | " + " | ".join(str(sum(s[f] == k for s in ok)) for k in range(4)) + " |" for f in FACTORS]
    ids = choose(rows, factors, n)
    count = {f: sum(r["id"] in ids and r["scores"][f] >= PRESENT for r in rows) for f in factors}
    return "\n".join([*out, "", f"Chosen: {len(ids)} stories. Clearly present in: " + ", ".join(f"{f} {c}" for f, c in count.items())])


def edit_report(rows: list[dict], factors) -> str:
    out = ["| Edit | usable | passages | words changed | length |", "|---|---|---|---|---|"]
    for f in (*factors, CONTROL):
        rs = [r for r in rows if r["edit"] == f]
        mean = lambda k: sum(r[k] for r in rs) / max(1, len(rs))  # noqa: E731
        out.append(f"| {f} | {sum(r['ok'] for r in rs)} of {len(rs)} | {mean('applied'):.1f} | {mean('changed'):.0%} | {mean('length'):.2f} |")
    return "\n".join(out)


def _f(t) -> str:
    return f"{t[0]:.2f} ({t[1]:.2f} to {t[2]:.2f})"


def _answered(rows: list[dict]) -> tuple[list[dict], str | None]:
    ok = [r for r in rows if r["right"] is not None]
    if not ok or len(ok) < MIN_ANSWERED * len(rows):
        return ok, f"Not scored: only {len(ok)} of {len(rows)} questions were answered. Run the same command again."
    return ok, None


def judge_report(rows: list[dict], factors, judge_id: str) -> str:
    ok, problem = _answered(rows)
    head = [f"# Factor grid, same story: {judge_id}", ""]
    if problem:
        return "\n".join([*head, problem])
    cell = lambda q, e: [(r["group"], r["right"]) for r in ok if r["question"] == q and r["edit"] == e]  # noqa: E731
    out = [*head, "How often the version that was *not* weakened wins. Columns: what was weakened. Last column: original over control.", "",
           "| Question | " + " | ".join(factors) + " | control |", "|---" * (len(factors) + 2) + "|"]
    for q in (*factors, GENERAL):
        out.append(f"| {q} | " + " | ".join(
            (f"**{_f(clustered_ci(cell(q, e)))}**" if q == e else f"{clustered_ci(cell(q, e))[0]:.2f}") for e in factors)
            + f" | {_f(clustered_ci(cell(q, CONTROL)))} |")
    if any(r["edit"] == HUMAN for r in ok):
        out += ["", "The human text over its copyedited version: " + ", ".join(
            f"{q} {_f(clustered_ci(cell(q, HUMAN)))}" for q in (*factors, GENERAL)) + "."]
    out += ["", "| Question | own edit (stories) | control 0.40-0.60 | own minus the average other edit | own minus the most confusable | passes |",
            "|---|---|---|---|---|---|"]
    for q in factors:
        own, ctrl = clustered_ci(cell(q, q)), clustered_ci(cell(q, CONTROL))
        others = [e for e in factors if e != q]
        mine = group_means(cell(q, q))
        avg = paired_diff_ci(mine, group_means(x for e in others for x in cell(q, e)))
        worst = max(others, key=lambda e: clustered_ci(cell(q, e))[0])
        gap = paired_diff_ci(mine, group_means(cell(q, worst)))
        good = own[0] >= 0.75 and 0.4 <= ctrl[0] <= 0.6 and gap[1] > 0
        out.append(f"| {q} | {own[0]:.2f} ({len(mine)}) | {ctrl[0]:.2f} | {_f(avg)} | {worst}: {_f(gap)} | {'yes' if good else 'no'} |")
    return "\n".join([*out, "", f"Stories: {len({r['group'] for r in ok})}. Answered: {len(ok)} of {len(rows)}."])


def across_report(rows: list[dict], factors, judge_id: str) -> str:
    ok, problem = _answered(rows)
    head = [f"# Factor grid, different stories: {judge_id}", ""]
    if problem:
        return "\n".join([*head, problem])
    out = [*head, "How often the story that was not weakened wins. 0.50 = the edit makes no difference.", "", "| Factor | wins |", "|---|---|"]
    out += [f"| {f} | {_f(clustered_ci((r['group'], r['right']) for r in ok if r['edit'] == f))} |" for f in factors]
    return "\n".join([*out, "", f"Answered: {len(ok)} of {len(rows)}."])
