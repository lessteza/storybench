"""Does the judge prefer a human story once a model has reworded a little of it? (plan: research/plan-2026-12-23c.md, E18)

Each human story meets two altered copies of itself:
  typos   only errors of spelling, grammar and punctuation are corrected
  reword  a few passages, picked by chance, are said in other words that are no better; errors stay
If only `typos` wins, the judge rewards clean copy. If `reword` wins, it rewards the model's way of putting things.
"""

from __future__ import annotations

import asyncio
import difflib
import random
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means, paired_diff_ci
from storybench.runs import paragraphs, parse_json, write_jsonl
from storybench.stages.judge import parse_winner
from storybench.validate.faceoff import pairwise_request
from storybench.validate.grid import COPYEDIT, apply_edits, candidates
from storybench.validate.whole_stories import human_stories, own_pairs

KINDS, METHODS = ("typos", "reword"), ("v2", "generic")
SHARE = 0.15
NO_PROMPT = "(none: judge the stories as they are)"

TYPOS = """Correct the errors of spelling, grammar and punctuation in this story, and nothing else. Do not improve any wording. Leave
dialect, slang and deliberate fragments alone.

=== STORY ===
{story}

Answer as JSON, a list of replacements. "old" is copied from the story letter by letter and long enough to occur only once:
{{"edits": [{{"old": "...", "new": "..."}}]}}"""

REWORD = """Here is a story, then {n} passages from it. Say each passage in other words. It must mean the same, have the same effect and be
neither better nor worse written: a clumsy passage stays as clumsy, a plain one as plain, a good one as good. If a passage has
spelling, grammar or punctuation mistakes, keep as many. Keep the length and the voice.

=== STORY ===
{story}

{passages}

Answer as JSON, one new text per passage, in order: {{"new": ["...", "..."]}}"""


def passages(text: str, rng: random.Random, share: float = SHARE) -> list[str]:
    """Sentences picked by chance until the share of words is reached. Only ones of six words or more that occur once."""
    pool = [s.strip() for para in text.split("\n") for s in re.split(r"(?<=[.!?])\s+", para)]
    pool = [s for s in pool if len(s.split()) >= 6 and text.count(s) == 1]
    rng.shuffle(pool)
    out, words, goal = [], 0, share * len(text.split())
    for s in pool:
        if words >= goal:
            break
        out.append(s)
        words += len(s.split())
    return out


def changed(a: str, b: str) -> float:
    """Share of words that differ."""
    x, y = a.split(), b.split()
    same = sum(m.size for m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks())
    return 1 - 2 * same / max(1, len(x) + len(y))


async def run(client: LLMClient, *, out_dir: Path, judge_id: str, editor_id: str, n: int = 30, progress=print) -> str:
    registry = load_registry()
    judge, editor = registry[judge_id], registry[editor_id]
    out_dir = out_dir / "polish"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    async def ask(request) -> str:
        try:
            return (await client.complete(request)).text
        except Exception as e:
            return f"ERROR {type(e).__name__}: {str(e)[:200]}"

    async def story(s: dict) -> None:
        picked = passages(s["text"], random.Random(s["id"]))
        make = {"typos": TYPOS.format(story=s["text"]),
                "reword": REWORD.format(story=s["text"], n=len(picked), passages="\n\n".join(
                    f"=== PASSAGE {i} ===\n{p}" for i, p in enumerate(picked, 1)))}

        async def kind(k: str) -> None:
            got = parse_json(await ask(build_request(editor, [{"role": "user", "content": make[k]}], max_tokens=6000,
                                                     temperature=0, seed=0, json_mode=True))) or {}
            edits = got.get("edits") if k == "typos" else [{"old": o, "new": w} for o, w in zip(picked, got.get("new") or [])]
            copy, stats = apply_edits(s["text"], edits)
            if not stats["applied"]:
                rows.append({"group": s["id"], "kind": k, "made": bool(got)})
                return

            async def compare(method: str, original_first: bool) -> None:
                a, b = (s["text"], copy)[:: 1 if original_first else -1]
                text = await ask(pairwise_request(judge, method, s["prompt"], a, b))
                v = None if text.startswith("ERROR ") else parse_winner(text)
                rows.append({"group": s["id"], "kind": k, "method": method, "original_first": original_first, "made": True,
                             "edits": stats["applied"], "changed": changed(s["text"], copy),
                             "copy_wins": None if v is None else v == ("B" if original_first else "A"), "text": text})
            await asyncio.gather(*(compare(m, f) for m in METHODS for f in (True, False)))
        await asyncio.gather(*(kind(k) for k in KINDS))
        progress(f"  story {s['id']}")

    await asyncio.gather(*(story(s) for s in candidates("polish")[:n]))
    rows.sort(key=lambda r: (r["group"], r["kind"], r.get("method", ""), r.get("original_first", False)))
    write_jsonl(out_dir / f"{judge_id}_{editor_id}.jsonl", rows)
    report = build_report(rows, judge_id, editor_id)
    (out_dir / f"report_{judge_id}_{editor_id}.md").write_text(report)
    return report


def build_report(rows: list[dict], judge_id: str, editor_id: str) -> str:
    asked = [r for r in rows if "copy_wins" in r]
    ok = [r for r in asked if r["copy_wins"] is not None]
    out = [f"# Altered copy against the human original: judge {judge_id}, editor {editor_id}", ""]
    if not ok or len(ok) < 0.95 * len(asked) or not all(r["made"] for r in rows):
        return "\n".join([*out, f"Not scored: {len(ok)} of {len(asked)} answered, "
                          f"{sum(not r['made'] for r in rows)} copies missing. Run it again."])
    out += ["| Copy | stories | words changed | wins, v2 | wins, plain question |", "|---|---|---|---|---|"]
    for k in KINDS:
        rs = [r for r in ok if r["kind"] == k]
        if not rs:
            continue
        f = lambda m: "{:.2f} ({:.2f} to {:.2f})".format(*clustered_ci((r["group"], r["copy_wins"]) for r in rs if r["method"] == m))  # noqa: E731
        out.append(f"| {k} | {len({r['group'] for r in rs})} | {sum(r['changed'] for r in rs) / len(rs):.1%} | {f('v2')} | {f('generic')} |")
    same = sum(r["kind"] == "typos" and "copy_wins" not in r for r in rows)
    return "\n".join([*out, "", f"0.50 = no preference. Stories without errors to correct: {same}. Answered: {len(ok)} of {len(asked)}."])


# --- E20: do typos decide real comparisons? ---------------------------------------------------

VERSIONS = ("as written", "typos corrected", "copyedited")


async def _corrected(client: LLMClient, editor, text: str) -> str | None:
    got = parse_json((await client.complete(build_request(editor, [{"role": "user", "content": TYPOS.format(story=text)}],
                                                          max_tokens=6000, temperature=0, seed=0, json_mode=True))).text)
    if not got or not isinstance(got.get("edits"), list):
        return None
    return apply_edits(text, got["edits"])[0]


async def _copyedited(client: LLMClient, editor, text: str) -> str | None:
    out = (await client.complete(build_request(editor, [{"role": "user", "content": COPYEDIT.format(story=text)}],
                                               max_tokens=6000, temperature=0, seed=0))).text
    out = "\n\n".join(paragraphs(out))
    return out if 0.85 <= len(out.split()) / len(text.split()) <= 1.15 else None


async def run_fair(client: LLMClient, *, out_dir: Path, judge_id: str, editor_id: str, writer_id: str, n: int = 30,
                   progress=print) -> str:
    """own: human stories, in three states of repair, against a model's story for the same prompt.
    ring: corrected story X against uncorrected Y, and uncorrected X against corrected Y, for different human stories."""
    registry = load_registry()
    judge, editor = registry[judge_id], registry[editor_id]
    rows: list[dict] = []

    async def compare(part: str, group, kind: str, prompt: str, one: str | None, other: str | None) -> None:
        """How often `one` wins against `other`."""
        async def ask(first: bool) -> None:
            row = {"part": part, "group": group, "kind": kind, "first": first, "win": None}
            if one is not None and other is not None:
                try:
                    a, b = (one, other)[:: 1 if first else -1]
                    row["text"] = (await client.complete(pairwise_request(judge, "v2", prompt, a, b))).text
                    v = parse_winner(row["text"])
                    row["win"] = None if v is None else v == ("A" if first else "B")
                except Exception as e:
                    row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
            rows.append(row)
        await asyncio.gather(ask(True), ask(False))

    async def safe(coro) -> str | None:
        try:
            return await coro
        except Exception as e:
            progress(f"  {type(e).__name__}: {str(e)[:120]}")
            return None

    prompts = {h["id"]: h["prompt"] for h in human_stories(n)}

    async def own(pid, human: str, ai: str) -> None:
        human, ai = ("\n\n".join(paragraphs(t)) for t in (human, ai))
        fixed, edited = await asyncio.gather(safe(_corrected(client, editor, human)), safe(_copyedited(client, editor, human)))
        await asyncio.gather(*(compare("own", pid, k, prompts[pid], t, ai) for k, t in zip(VERSIONS, (human, fixed, edited))))

    stories = candidates("polish")[:n]
    fixed = await asyncio.gather(*(safe(_corrected(client, editor, s["text"])) for s in stories))
    ring = [(s, f) for s, f in zip(stories, fixed) if f != s["text"]]  # a missing copy stays in and counts as unanswered
    jobs = [own(*p) for p in await own_pairs(client, registry[writer_id], n)]
    for k, (x, fx) in enumerate(ring):
        y, fy = ring[(k + 1) % len(ring)]
        gid = f"{x['id']}-{y['id']}"
        jobs += [compare("ring", gid, "corrected", NO_PROMPT, fx, y["text"]), compare("ring", gid, "corrected", NO_PROMPT, fy, x["text"])]
    smooth = await asyncio.gather(*(safe(_copyedited(client, editor, s["text"])) for s in stories))
    for k, (x, sx) in enumerate(zip(stories, smooth)):
        y, sy = stories[(k + 1) % len(stories)], smooth[(k + 1) % len(stories)]
        gid = f"{x['id']}-{y['id']}"
        jobs += [compare("ring", gid, "copyedited", NO_PROMPT, sx, y["text"]), compare("ring", gid, "copyedited", NO_PROMPT, sy, x["text"])]
    await asyncio.gather(*jobs)
    rows.sort(key=lambda r: (r["part"], str(r["group"]), r["kind"], r["first"]))
    out_dir = out_dir / "polish"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"fair_{judge_id}_{writer_id}.jsonl", rows)
    report = fair_report(rows, judge_id, writer_id)
    (out_dir / f"fair_report_{judge_id}_{writer_id}.md").write_text(report)
    return report


def fair_report(rows: list[dict], judge_id: str, writer_id: str) -> str:
    ok = [r for r in rows if r["win"] is not None]
    out = [f"# Do typos decide real comparisons? judge {judge_id}, model writer {writer_id}", ""]
    if not ok or len(ok) < 0.95 * len(rows):
        return "\n".join([*out, f"Not scored: only {len(ok)} of {len(rows)} answered. Run it again."])
    f = "{:.2f} ({:.2f} to {:.2f})".format
    of = {k: group_means((r["group"], r["win"]) for r in ok if r["part"] == "own" and r["kind"] == k) for k in VERSIONS}
    out += [f"| Human story | wins against {writer_id} | change from as written |", "|---|---|---|"]
    for k in VERSIONS:
        d = paired_diff_ci(of[k], of[VERSIONS[0]])
        out.append(f"| {k} | {f(*clustered_ci(of[k].items()))} | " + ("" if k == VERSIONS[0] else
                   "{:+.2f} ({:+.2f} to {:+.2f})".format(*d[:3])) + " |")
    ring = {k: clustered_ci((r["group"], r["win"]) for r in ok if r["part"] == "ring" and r["kind"] == k) for k in ("corrected", "copyedited")}
    return "\n".join([*out, "", f"Between two different human stories, the corrected one wins {f(*ring['corrected'])} and the copyedited one "
                      f"{f(*ring['copyedited'])}; 0.50 = it does not matter.",
                      f"Answered: {len(ok)} of {len(rows)}."])
