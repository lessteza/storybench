"""Two ways to measure interest without asking a model how it feels (plan: research/plan-2026-12-23b.md, E13 and E14).

Pull: shown the first halves of two stories, which one would a reader rather finish?
Payoff: a model writes the endings it expects. Did it see the real one coming, and does the real one beat an expected one?

Each has a part with known answers, which runs first, and a part against people:
  pull known    a first half against its own shuffled copy (30 LitBench stories)
  pull people   100 LitBench pairs, plus the ordinary judge on the full stories
  payoff known  an ending taken from another story against an expected one (30 openings)
  payoff people 90 endings rated by four people each (Bissell, Paulin and Piper, 2025)
"""

from __future__ import annotations

import asyncio
import random
import re
from pathlib import Path

from storybench.config import load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.metrics.stats import clustered_ci, group_means
from storybench.runs import paragraphs, parse_json, write_jsonl
from storybench.stages.judge import judge_request, parse_winner
from storybench.stages.read import chunk
from storybench.validate.endings import load_endings, rho
from storybench.validate.litbench import fresh_pairs, load_pairs

PULL_PAIRS = range(0, 100)  # of fresh_pairs(): prompts no earlier test has used
PULL_KNOWN_FROM = 450
N_KNOWN, N_ENDINGS = 30, 6
MIN_ANSWERED = 0.95
PARTS = ("pull-known", "pull-people", "payoff-known", "payoff-people")

PULL = """Below are the first halves of two stories written for the same prompt. Both break off at the halfway point. You can
finish only one of them. Which one?

Go by what is still open. A question pulls a reader on when something in the text raises it, when it matters to someone in
the story, when the answer is not already plain, and when it feels as if the rest of the story could answer it. Confusion is
not a question: if you simply cannot tell what is going on, there is nothing to read on for. Do not go by polish, length, or
how much you agree with the story.

=== PROMPT ===
{prompt}

=== STORY A, FIRST HALF ===
{a}

=== STORY B, FIRST HALF ===
{b}

For each story, name in one sentence the question that would make you read on and quote the line that raises it, or say that
there is none. Then finish with one line: WINNER: A or WINNER: B"""

EXPECT = """Here is a story without its ending.

{opening}

Write the {n} endings you think are most likely, from most to least likely. They must differ in what happens, not only in
wording. Each should be a real ending in the style of the story, about {words} words long.

Answer as JSON: {{"endings": ["...", "..."]}}"""

MATCH = """Here is a story without its ending, the ending it really has, and {n} endings a reader guessed beforehand.

=== STORY ===
{opening}

=== REAL ENDING ===
{ending}

{guesses}

Which guesses saw the real ending coming? A guess counts if its decisive event or revelation is the same as in the real
ending. A shared mood, theme or minor detail does not count.

Answer as JSON: {{"same": [numbers of the guesses that count, or empty]}}"""

PAYOFF = """Here is a story without its ending, and two possible endings.

=== STORY ===
{opening}

=== ENDING A ===
{a}

=== ENDING B ===
{b}

Which ending pays off this story better? A good payoff follows from what the story set up, and gives the reader something
they did not already have: an answer, a turn, or a new way to see what came before. An ending that does not fit the story
fails, however striking. An ending that only does the obvious is weak, however well written. Ignore length and polish.

Explain in two or three sentences, then finish with one line: WINNER: A or WINNER: B"""


def _ask(model, text: str, max_tokens: int = 500, json_mode: bool = False) -> dict:
    return build_request(model, [{"role": "user", "content": text}], max_tokens=max_tokens, temperature=0, seed=0,
                         json_mode=json_mode)


# Schank's "absolute interests" (1979): topics that interest almost anyone. A measure of craft must do better than counting them.
DANGER = re.compile(r"\b(kill|murder|dead|death|die[sd]?|dying|blood|gun|knife|sword|bomb|war|attack|fight|scream|danger|fear|"
                    r"terror|horror|monster|demon|corpse|weapon|shot|shoot|stab|wound|torture|prison|escape|enemy|money|power|"
                    r"sex|naked|kiss|love)(?:s|ed|ing|er|ers|ous)?\b", re.I)


def danger(text: str) -> float:
    """Words about danger, death, sex, money or power, per hundred."""
    return 100 * len(DANGER.findall(text)) / max(1, len(text.split()))


def half(text: str) -> str:
    return chunk(text, 2)[0]


def broken_halves(n: int = N_KNOWN, seed: int = 0) -> list[dict]:
    """First halves with at least six paragraphs, each with a copy whose paragraphs are out of order."""
    rng, out = random.Random(seed), []
    for i, p in enumerate(load_pairs(PULL_KNOWN_FROM + 400)[PULL_KNOWN_FROM:], start=PULL_KNOWN_FROM):
        good = half(p["chosen_story"])
        paras = paragraphs(good)
        if len(paras) < 6 or len(set(paras)) < 6:
            continue
        mixed = paras[:]
        while mixed == paras:
            rng.shuffle(mixed)
        out.append({"id": i, "prompt": p["prompt"], "good": "\n\n".join(paras), "bad": "\n\n".join(mixed)})
        if len(out) == n:
            break
    return out


def openings(n: int | None = None) -> list[dict]:
    """Per opening: its text, the usual ending length and its rated endings."""
    by: dict[int, dict] = {}
    for e in load_endings():
        o = by.setdefault(e["prompt_id"], {"id": e["prompt_id"], "opening": "\n\n".join(e["parts"][:-1]), "endings": []})
        o["endings"].append({**e, "ending": e["parts"][-1]})
    out = [by[k] for k in sorted(by)][:n]
    for o in out:
        sizes = sorted(len(e["ending"].split()) for e in o["endings"])
        o["words"] = max(20, round(sizes[len(sizes) // 2], -1))
        o["human"] = next(e["ending"] for e in o["endings"] if e["writer"] == "human")
    return out


def matched(text: str, n: int) -> float | None:
    """Share of the guesses that saw the ending coming."""
    d = parse_json(text)
    same = d.get("same") if isinstance(d, dict) else None
    if not isinstance(same, list):
        return None
    return len({int(m[0]) for x in same if (m := re.search(r"\d+", str(x))) and 1 <= int(m[0]) <= n}) / n


def count_calls(part: str) -> int:
    return {"pull-known": 2 * N_KNOWN, "pull-people": 4 * len(PULL_PAIRS), "payoff-known": 3 * N_KNOWN,
            "payoff-people": 270}[part]


async def run(part: str, model_id: str, client: LLMClient, *, out_dir: Path, n: int | None = None, progress=print) -> str:
    if part not in PARTS:
        raise ValueError(f"unknown part {part!r}; choose from {', '.join(PARTS)}")
    model = load_registry()[model_id]
    rows: list[dict] = []
    done = 0

    async def pair(kind: str, group, request, right: str, **extra) -> None:
        nonlocal done
        row = {"kind": kind, "group": group, "answer": right, **extra}
        try:
            text = (await client.complete(request)).text
            v = parse_winner(text)
            row |= {"verdict": v, "right": None if v is None else v == right, "text": text}
        except Exception as e:
            row |= {"verdict": None, "right": None, "error": f"{type(e).__name__}: {e}"}
        rows.append(row)
        done += 1
        if done % 40 == 0:
            progress(f"  {done}")

    def both(kind: str, group, make, **extra) -> list:
        """make(first_is_target) builds the request; the target sits in A, then in B."""
        return [pair(kind, group, make(first), "A" if first else "B", **extra) for first in (True, False)]

    if part == "pull-known":
        jobs = []
        for s in broken_halves()[:n]:
            jobs += both("pull", s["id"], lambda f, s=s: _ask(model, PULL.format(
                prompt=s["prompt"], a=s["good"] if f else s["bad"], b=s["bad"] if f else s["good"])))
        await asyncio.gather(*jobs)
    elif part == "pull-people":
        jobs = []
        for i, p in list(enumerate(fresh_pairs()))[PULL_PAIRS.start:PULL_PAIRS.stop][:n]:
            prompt = p["prompt"].replace("[WP]", "").strip()
            up, down = p["chosen_story"], p["rejected_story"]
            longer = len(half(up).split()) > len(half(down).split())
            topic = (danger(half(up)) > danger(half(down))) + 0.5 * (danger(half(up)) == danger(half(down)))
            jobs += both("pull", i, lambda f, u=up, d=down, q=prompt: _ask(model, PULL.format(
                prompt=q, a=half(u if f else d), b=half(d if f else u))), longer=longer, topic=topic)
            jobs += both("judge", i, lambda f, u=up, d=down, q=prompt: judge_request(
                model, "v2", q, u if f else d, d if f else u))
        await asyncio.gather(*jobs)
    else:
        stems = openings()
        chosen = stems[:n]

        async def one(k: int, o: dict) -> None:
            try:
                got = parse_json((await client.complete(_ask(model, EXPECT.format(
                    opening=o["opening"], n=N_ENDINGS, words=o["words"]), 9000, True))).text)
                guesses = [str(g).strip() for g in (got or {}).get("endings", []) if str(g).strip()]
            except Exception as e:
                guesses, got = [], f"{type(e).__name__}: {e}"
            if len(guesses) < 2:
                rows.append({"kind": "expect", "group": o["id"], "right": None, "verdict": None, "error": str(got)[:200]})
                return
            # each order meets a different guess: the first, then the second
            make = lambda e: lambda f: _ask(model, PAYOFF.format(  # noqa: E731
                opening=o["opening"], a=e if f else guesses[1], b=guesses[0] if f else e))
            if part == "payoff-known":
                await asyncio.gather(*both("payoff", o["id"], make(stems[(k + 7) % len(stems)]["human"])))
                return

            async def match(e: dict) -> None:
                row = {"kind": "expected", "group": o["id"], "story_id": e["story_id"]}
                listed = "\n\n".join(f"=== GUESS {i} ===\n{g}" for i, g in enumerate(guesses, 1))
                try:
                    text = (await client.complete(_ask(model, MATCH.format(
                        opening=o["opening"], ending=e["ending"], guesses=listed, n=len(guesses)), 200, True))).text
                    row["share"] = matched(text, len(guesses))
                except Exception as err:
                    row |= {"share": None, "error": f"{type(err).__name__}: {err}"}
                row["verdict"] = None if row["share"] is None else "ok"
                rows.append(row)
            await asyncio.gather(*(match(e) for e in o["endings"]), *(
                j for e in o["endings"] for j in both("payoff", o["id"], make(e["ending"]), story_id=e["story_id"],
                                                      writer=e["writer"])))
        await asyncio.gather(*(one(k, o) for k, o in enumerate(chosen)))

    rows.sort(key=lambda r: (r["kind"], str(r["group"]), str(r.get("story_id")), str(r.get("answer"))))
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / f"interest_{part}_{model_id}.jsonl", rows)
    report = build_report(part, rows, model_id)
    (out_dir / f"interest_report_{part}_{model_id}.md").write_text(report)
    return report


def _f(t) -> str:
    return f"{t[0]:.2f} ({t[1]:.2f} to {t[2]:.2f})"


def build_report(part: str, rows: list[dict], model_id: str) -> str:
    out = [f"# {part}: {model_id}", ""]
    ok = [r for r in rows if r.get("verdict")]
    if len(ok) < MIN_ANSWERED * len(rows) or not ok:
        return "\n".join([*out, f"Not scored: only {len(ok)} of {len(rows)} questions were answered. Run the same command "
                          "again; finished calls are saved."])
    share = lambda kind, rs=ok: _f(clustered_ci((r["group"], r["right"]) for r in rs if r["kind"] == kind))  # noqa: E731
    if part == "pull-known":
        out += [f"- The intact half is the one to finish: {share('pull')}. Pass: 0.90."]
    elif part == "payoff-known":
        out += [f"- The foreign ending loses to an expected one: "
                f"{_f(clustered_ci((r['group'], not r['right']) for r in ok))}. Pass: 0.90."]
    elif part == "pull-people":
        judge = group_means((r["group"], r["right"]) for r in ok if r["kind"] == "judge")
        missed = [r for r in ok if r["kind"] == "pull" and judge.get(r["group"], 1) < 0.5]
        longer = {r["group"]: r["longer"] for r in ok if r["kind"] == "pull"}
        topic = {r["group"]: r["topic"] for r in ok if r["kind"] == "pull"}
        out += [f"- Pull picks the upvoted story: {share('pull')}. Pass: 0.60, above 0.50 and above the longer half.",
                f"- The longer half: {_f(clustered_ci(longer.items()))}.",
                f"- The half with more danger, death, sex, money or power: {_f(clustered_ci(topic.items()))}.",
                f"- The ordinary judge, full stories: {share('judge')}."]
        if missed:
            out += [f"- Pull on the {len({r['group'] for r in missed})} pairs the judge got wrong: {share('pull', missed)}."]
    else:
        seen = {r["story_id"]: r["share"] for r in ok if r["kind"] == "expected"}
        won = group_means((r["story_id"], r["right"]) for r in ok if r["kind"] == "payoff")
        rated = []
        for e in load_endings():
            if e["story_id"] in seen and e["story_id"] in won:
                rs = e["raters"]
                rated.append({**e, "expected": seen[e["story_id"]], "won": won[e["story_id"]], "n": len(rs),
                              "good": won[e["story_id"]] * (1 - seen[e["story_id"]])})
        out += ["| Measure | People's rating | Rank correlation within openings (90%) |", "|---|---|---|"]
        for a, b, name, target in (("expected", "predictable", "Expected", "predictable"),
                                   ("won", "afterwards", "Beats an expected ending", "makes sense afterwards"),
                                   ("good", "earned", "Both together", "earned surprise"),
                                   ("good", "vote", "Both together", "preferred ending")):
            out.append(f"| {name} | {target} | {_f(rho(rated, a, b)[:3])} |")
        human = [r for r in ok if r["kind"] == "payoff" and r["writer"] == "human"]
        out += ["", "Pass: the first two rows at 0.30 or more, intervals above zero.",
                f"- Human endings lose to an expected one: {_f(clustered_ci((r['group'], not r['right']) for r in human))}."]
    return "\n".join([*out, f"- Answered: {len(ok)} of {len(rows)}."])
