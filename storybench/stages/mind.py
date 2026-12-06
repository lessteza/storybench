"""Stage: belief-tracking reader ("mind reader").

Instead of asking a reader model how surprised it was, it writes down what it believes at each
break, and the interest signals are computed from how those beliefs change:

- predictions: 3-4 possible next developments with probabilities (including "something else").
  A grader later says which one (if any) actually happened in the next part.
  surprise = -log2(probability the reader gave to what happened), in bits.
- suspense: uncertainty over outcomes that matter = entropy of the predictions x concern / 5
  (after Ely, Frankel & Kamenica, "Suspense and Surprise", 2015).
- curiosity: questions opened, answered later, and how many stay open until the final part.
- theory of mind: what each character wants, believes and does not know (dramatic irony), and
  how often the reader had to revise a character's motives or knowledge.
- postdictability (Kintsch): after the end, each surprise must be explained by a word-for-word
  quote from an earlier part. A surprise with a verified setup is "earned".
- interest = mean surprise x share of surprises that are earned: unexpected, then inevitable.
"""

from __future__ import annotations

import asyncio
import math

from storybench.config import DATA, Manifest, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, parse_json, read_jsonl, run_dir, write_jsonl
from storybench.stages.controls import make_controls
from storybench.stages.read import chunk, verify_evidence

N_PARTS = 5

SYSTEM = ("You are an attentive reader of fiction. You read a story in parts and record honestly "
          "what you believe, expect and wonder at each break. Always answer with one JSON object.")

STEP_PROMPT = """Here is part {i} of {n} of a story.

{chunk}

Before reading on, record your state of mind as JSON:
{{"predictions": [{{"what": "one specific thing that could happen next", "p": probability 0-100}}, ...
     3 or 4 options that together with "something else" sum to 100; include {{"what": "something else", "p": ...}}],
  "concern": 1-5 (how much you care how things turn out),
  "concern_for": "who or what you are worried for",
  "characters": [{{"name": "...", "wants": "...", "believes": "what they think is true",
                  "unaware_of": "something you know that they don't, or empty"}}],
  "new_questions": ["questions this part made you want answered (new ones only)"],
  "answered": ["earlier questions this part answered, copied exactly"],
  "revised": "an earlier belief about a character's motive, knowledge or nature this part made you change, or empty"}}"""

FINAL_PROMPT = """Here is the final part ({i} of {n}).

{chunk}

The story has ended. Answer as JSON:
{{"answered": ["earlier questions the ending answered, copied exactly"],
  "revised": "an earlier belief about a character that the ending made you change, or empty",
  "surprises": [{{"what": "a development you did not expect when it happened",
                 "setup": "quote, word for word, one sentence from an EARLIER part that in hindsight set it up; empty string if nothing did"}}],
  "engagement": 1-5 (how much you enjoyed reading it)}}"""

GRADE_PROMPT = """A reader read the story below in parts. At each break they listed predictions for what would
happen next. For each break, decide which prediction (if any) actually happened in the NEXT part.
Count a prediction as happened if its core event clearly occurs, even if details differ.

=== STORY ===
{story}
=== END ===

Predictions at each break:
{preds}

Answer as JSON: {{"matches": [{{"break": <number>, "option": <option number that happened, or 0 if none>}}, ...]}}"""


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _norm_preds(preds) -> list[tuple[str, float]]:
    """(what, probability 0-1) with 'something else' kept; renormalised to sum to 1."""
    out = []
    for p in preds or []:
        if isinstance(p, dict) and (v := _num(p.get("p"))) is not None and v >= 0:
            out.append((str(p.get("what", "")), v))
    total = sum(v for _, v in out)
    return [(w, v / total) for w, v in out] if total > 0 else []


def _entropy(ps: list[float]) -> float:
    return -sum(p * math.log2(p) for p in ps if p > 0)


async def read_mind(client: LLMClient, reader, grader, story: dict) -> dict:
    parts = chunk(story["text"], N_PARTS)
    messages = [{"role": "system", "content": SYSTEM}]
    steps = []
    for i, part in enumerate(parts, start=1):
        tmpl = FINAL_PROMPT if i == len(parts) else STEP_PROMPT
        messages.append({"role": "user", "content": tmpl.format(i=i, n=len(parts), chunk=part)})
        c = await client.complete(build_request(reader, messages, max_tokens=900, temperature=0, seed=0,
                                                json_mode=True))
        messages.append({"role": "assistant", "content": c.text})
        steps.append(parse_json(c.text) or {})
    mids, final = steps[:-1], steps[-1]

    # grade predictions against what actually happened
    preds = [_norm_preds(s.get("predictions")) for s in mids]
    listing = "\n".join(f"Break {b} (after part {b}):\n" + "\n".join(
        f"  option {k}: {w}" for k, (w, _) in enumerate(ps, start=1)) for b, ps in enumerate(preds, start=1) if ps)
    marked = "\n\n".join(f"[PART {k}]\n{p}" for k, p in enumerate(parts, start=1))
    matches = {}
    if listing:
        g = await client.complete(build_request(grader, [{"role": "user", "content": GRADE_PROMPT.format(
            story=marked, preds=listing)}], max_tokens=400, temperature=0, seed=0, json_mode=True))
        for m in (parse_json(g.text) or {}).get("matches") or []:
            if isinstance(m, dict) and _num(m.get("break")) is not None:
                matches[int(_num(m["break"]))] = int(_num(m.get("option")) or 0)

    surprises_bits = []
    for b, ps in enumerate(preds, start=1):
        if not ps or b not in matches:
            continue
        k = matches[b]
        else_p = next((p for w, p in ps if "something else" in w.lower()), 0.0)
        p = ps[k - 1][1] if 1 <= k <= len(ps) and "something else" not in ps[k - 1][0].lower() else else_p
        surprises_bits.append(-math.log2(max(p, 0.02)))  # floor: 2% (5.6 bits)

    concern = [_num(s.get("concern")) for s in mids]
    suspense = [(_entropy([p for _, p in ps]) * (c or 0) / 5) for ps, c in zip(preds, concern) if ps]

    raised = sum(len(s.get("new_questions") or []) for s in mids)
    answered_mid = sum(len(s.get("answered") or []) for s in mids)
    answered_end = len(final.get("answered") or [])
    revisions = sum(1 for s in steps if str(s.get("revised") or "").strip())
    irony = [sum(1 for ch in (s.get("characters") or []) if isinstance(ch, dict)
                 and str(ch.get("unaware_of") or "").strip()) for s in mids]

    earlier = "\n".join(parts[:-1])
    surprises = [s for s in (final.get("surprises") or []) if isinstance(s, dict) and str(s.get("what", "")).strip()]
    earned = [s for s in surprises if verify_evidence(str(s.get("setup") or ""), earlier)]
    mean_bits = sum(surprises_bits) / len(surprises_bits) if surprises_bits else None
    earned_share = len(earned) / len(surprises) if surprises else 0.0
    return {
        "story_id": story["story_id"], "writer": story.get("writer"), "prompt_id": story.get("prompt_id"),
        "control": story.get("control"), "parts": len(parts),
        "surprise_bits": mean_bits,
        "surprise_max": max(surprises_bits) if surprises_bits else None,
        "suspense": sum(suspense) / len(suspense) if suspense else None,
        "concern": _mean(concern),
        "questions_raised": raised,
        "questions_closed": (answered_mid + answered_end) / raised if raised else None,
        "questions_held_to_end": answered_end / raised if raised else None,
        "tom_revisions": revisions,
        "dramatic_irony": _mean(irony),
        "n_surprises": len(surprises), "n_earned": len(earned), "earned_share": earned_share,
        "interest": (mean_bits or 0) * earned_share,
        "engagement": _num(final.get("engagement")),
        "matches": matches, "steps": steps,
    }


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


METRICS = ["interest", "surprise_bits", "earned_share", "n_earned", "suspense", "questions_raised",
           "questions_closed", "questions_held_to_end", "tom_revisions", "dramatic_irony", "engagement"]


async def run_mind(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    registry = load_registry()
    reader = registry[manifest.mind_reader]
    grader = registry[manifest.mind_grader or manifest.mind_reader]
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    items = stories + make_controls(stories, manifest.controls_per_prompt)
    return await _read_all(client, reader, grader, items, run_dir(manifest.run_id) / "mind.jsonl", progress)


async def _read_all(client, reader, grader, items, path, progress) -> list[dict]:
    progress(f"mind reader {reader.id} (grader {grader.id}): {len(items)} stories")
    rows, done = [], 0

    async def one(s):
        nonlocal done
        try:
            row = await read_mind(client, reader, grader, s)
        except Exception as e:
            row = {"story_id": s["story_id"], "writer": s.get("writer"), "control": s.get("control"),
                   "error": f"{type(e).__name__}: {e}"}
        rows.append({"reader": reader.id, **{k: v for k, v in s.items() if k in ("human", "system")}, **row})
        done += 1
        if done % 10 == 0 or done == len(items):
            progress(f"  {done}/{len(items)}")

    await asyncio.gather(*(one(s) for s in items))
    rows.sort(key=lambda r: r["story_id"])
    write_jsonl(path, rows)
    return rows


async def run_hanna(reader_id: str, grader_id: str, client: LLMClient, *, human: int = 96, progress=print) -> list[dict]:
    from storybench.validate.hanna import load_hanna, sample
    registry = load_registry()
    stories = [{"story_id": s["story_id"], "writer": s["system"], "prompt_id": s["prompt"][:40], "text": s["text"],
                "human": s["human"], "system": s["system"]} for s in sample(load_hanna(), 0, human)]
    path = DATA / "validation" / f"hanna_mind_{reader_id}.jsonl"
    return await _read_all(client, registry[reader_id], registry[grader_id], stories, path, progress)


def report(run_id: str | None = None, hanna_path=None) -> str:
    from storybench.stages.novelty import story_value
    from storybench.validate.hanna import CRITERIA, spearman
    out = []
    if run_id:
        rows = [r for r in read_jsonl(run_dir(run_id) / "mind.jsonl") if "error" not in r]
        if rows:
            real = [r for r in rows if not r.get("control")]
            out += ["## Mind reader (belief tracking)", "", "| Writer | " + " | ".join(METRICS) + " |",
                    "|---|" + "---|" * len(METRICS)]
            for w in sorted({r["writer"] for r in real}):
                rs = [r for r in real if r["writer"] == w]
                out.append(f"| {w} | " + " | ".join(_f(_mean([_num(r.get(m)) for r in rs])) for m in METRICS) + " |")
            base = {r["story_id"]: r for r in real}
            out += ["", "Negative controls (real → control):", "", "| Control | n | " + " | ".join(METRICS) + " |",
                    "|---|---|" + "---|" * len(METRICS)]
            for kind in ("shuffle", "swap"):
                ctl = [(base.get(r["story_id"].split("__ctl-")[0]), r) for r in rows if r.get("control") == kind]
                ctl = [(b, c) for b, c in ctl if b]
                if ctl:
                    out.append(f"| {kind} | {len(ctl)} | " + " | ".join(
                        f"{_f(_mean([_num(b.get(m)) for b, _ in ctl]))} → {_f(_mean([_num(c.get(m)) for _, c in ctl]))}"
                        for m in METRICS) + " |")
            value = story_value(run_id)
            out += ["", "Spearman with each story's own pairwise win rate (real stories):", ""]
            vs = [r for r in real if r["story_id"] in value]
            out.append(", ".join(f"{m} {_f(spearman([_num(r.get(m)) for r in vs], [value[r['story_id']] for r in vs]), sign=True)}"
                                 for m in METRICS))
            out += [f"", f"- Reads: {len(read_jsonl(run_dir(run_id) / 'mind.jsonl'))} ({len(read_jsonl(run_dir(run_id) / 'mind.jsonl')) - len(rows)} errors).", ""]
    if hanna_path and hanna_path.exists():
        rows = [r for r in read_jsonl(hanna_path) if "error" not in r]
        out += [f"## Mind reader vs HANNA human ratings (n={len(rows)} human-written stories)", "",
                "| Metric | " + " | ".join(CRITERIA) + " |", "|---|" + "---|" * len(CRITERIA)]
        for m in METRICS:
            xs = [_num(r.get(m)) for r in rows]
            out.append(f"| {m} | " + " | ".join(_f(spearman(xs, [r["human"][c] for r in rows]), sign=True)
                                                 for c in CRITERIA) + " |")
        out.append("")
    return "\n".join(out)


def _f(x, sign=False):
    return "–" if x is None else (f"{x:+.2f}" if sign else f"{x:.2f}")
