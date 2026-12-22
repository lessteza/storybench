"""Stage: chunked reader. A reader model reads each story in parts and, at each break,
records a prediction, its confidence, a stakes rating and its open questions. After the
ending it rates surprise, reinterpretation, coherence and engagement, and must quote an
earlier line that now reads differently. The quote is checked against the text: an
unverifiable quote does not count as reinterpretation.

Runs on real stories and on negative controls (shuffled, swapped endings).
"""

from __future__ import annotations

import asyncio
import re

from storybench.config import Manifest, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, paragraphs, parse_json, run_dir, write_jsonl
from storybench.stages.controls import make_controls

N_CHUNKS = 3

SYSTEM = ("You are a thoughtful, attentive reader of fiction. You read a story in parts and "
          "report honestly what you expect and wonder. Always answer with a single JSON object.")

CHUNK_PROMPT = """Here is part {i} of {n} of a story{title}.

{chunk}

Before reading on, answer as JSON:
{{"prediction": "one sentence: what you think happens next",
  "confidence": 0-100 (how sure you are of that prediction),
  "stakes": 1-5 (how much you care what happens),
  "questions": ["up to 3 questions you want answered"]}}"""

FINAL_PROMPT = """Here is the final part ({i} of {n}).

{chunk}

The story has ended. Answer as JSON:
{{"surprise": 1-5 (how far the story departed from your predictions),
  "reinterpretation": 1-5 (how much the ending makes earlier parts read differently, in a way that makes sense),
  "evidence": "quote, word for word, one sentence from an EARLIER part that now reads differently; empty string if none",
  "coherence": 1-5 (how well the whole story hangs together),
  "engagement": 1-5 (how much you enjoyed reading it),
  "questions_answered": 0-100 (percent of your earlier questions the story answered)}}"""

# Version 2 of the last question: up to three lines, with a stricter description of what counts.
FINAL_PROMPT_V2 = """Here is the final part ({i} of {n}).

{chunk}

The story has ended. Look back for earlier lines whose meaning has CHANGED: on first reading they plainly meant one
thing, and now that you know the ending they mean something else. A line that was only confirmed, explained or
continued does not count. Most stories have few or none; an empty list is a good answer.

Answer as JSON:
{{"surprise": 1-5 (how far the story departed from your predictions),
  "reinterpretation": 1-5 (how much the ending makes earlier parts read differently, in a way that makes sense),
  "changed_lines": ["up to 3 sentences quoted word for word from EARLIER parts, strongest first"],
  "coherence": 1-5 (how well the whole story hangs together),
  "engagement": 1-5 (how much you enjoyed reading it),
  "questions_answered": 0-100 (percent of your earlier questions the story answered)}}"""

FINAL_PROMPTS = {"v1": FINAL_PROMPT, "v2": FINAL_PROMPT_V2}


def chunk(text: str, n: int = N_CHUNKS) -> list[str]:
    """Split into n parts at paragraph breaks, balancing word counts."""
    paras = paragraphs(text)
    if len(paras) < n:  # fall back to sentences
        paras = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    total = sum(len(p.split()) for p in paras)
    parts, current, acc = [], [], 0
    for p in paras:
        current.append(p)
        acc += len(p.split())
        if len(parts) < n - 1 and acc >= total * (len(parts) + 1) / n:
            parts.append("\n\n".join(current))
            current = []
    if current:
        parts.append("\n\n".join(current))
    return parts


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", s.lower())).strip()


def verify_evidence(evidence: str, earlier: str) -> bool:
    """True if the quote (or a 6-word run of it) appears in the earlier parts."""
    ev, src = _norm(evidence or ""), _norm(earlier)
    words = ev.split()
    if len(words) < 3:
        return False
    if len(words) <= 6:
        return ev in src
    return any(" ".join(words[i:i + 6]) in src for i in range(len(words) - 5))


def _num(d: dict | None, key: str) -> float | None:
    try:
        return float(d[key]) if d and d.get(key) is not None else None
    except (TypeError, ValueError):
        return None


async def read_story(client: LLMClient, reader, story: dict, version: str = "v1") -> dict:
    """story["parts"], if given, fixes where the breaks fall; otherwise the text is split evenly."""
    parts = story.get("parts") or chunk(story["text"])
    title = f' titled "{story["title"]}"' if story.get("title") else ""
    messages = [{"role": "system", "content": SYSTEM}]
    steps = []
    for i, part in enumerate(parts, start=1):
        final = i == len(parts)
        tmpl = FINAL_PROMPTS[version] if final else CHUNK_PROMPT
        messages.append({"role": "user", "content": tmpl.format(i=i, n=len(parts), chunk=part,
                                                               title=title if i == 1 else "")})
        req = build_request(reader, messages, max_tokens=400, temperature=0, seed=0, json_mode=True)
        c = await client.complete(req)
        messages.append({"role": "assistant", "content": c.text})
        steps.append(parse_json(c.text))
    final = steps[-1] or {}
    earlier = "\n".join(parts[:-1])
    verified = verify_evidence(str(final.get("evidence", "")), earlier)
    surprise, reinterp = _num(final, "surprise"), _num(final, "reinterpretation")
    stakes = [_num(s, "stakes") for s in steps[:-1]]
    conf = [_num(s, "confidence") for s in steps[:-1]]
    lines = final.get("changed_lines")
    return {
        "changed_lines": [str(x) for x in lines[:3] if x] if isinstance(lines, list) else [],
        "story_id": story["story_id"], "writer": story["writer"], "prompt_id": story["prompt_id"],
        "control": story.get("control"), "chunks": len(parts),
        "surprise": surprise, "reinterpretation": reinterp,
        "evidence": final.get("evidence"), "evidence_verified": verified,
        # earned surprise: surprise x reinterpretation, counted only with a verified quote
        "earned_surprise": (surprise * reinterp / 25) if (verified and surprise and reinterp) else 0.0,
        "coherence": _num(final, "coherence"), "engagement": _num(final, "engagement"),
        "questions_answered": _num(final, "questions_answered"),
        "mean_stakes": _mean(stakes), "mean_confidence": _mean(conf),
        "n_questions": sum(len(s.get("questions") or []) for s in steps[:-1] if s),
        "parse_failures": sum(1 for s in steps if s is None),
        "steps": steps,
    }


def _mean(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


async def run_reading(manifest: Manifest, client: LLMClient, *, progress=print) -> list[dict]:
    from storybench.validate.reinterp_check import verify, verify_many
    registry = load_registry()
    verifier = registry[manifest.verifier] if manifest.verifier else None
    stories = [s for s in load_stories(manifest.run_id) if s["track"] != "long"]
    items = stories + make_controls(stories, manifest.controls_per_prompt)
    rows: list[dict] = []
    for reader_id in manifest.readers:
        reader = registry[reader_id]
        progress(f"reader {reader_id}: {len(items)} stories ({len(items) - len(stories)} controls)")
        done = 0

        async def one(s: dict) -> None:
            nonlocal done
            try:
                row = await read_story(client, reader, s, manifest.reader_version)
                if verifier is not None and manifest.reader_version == "v2":
                    v = await verify_many(client, verifier, s["text"], row["changed_lines"])
                    row |= {"accepted_lines": float(v["accepted"]), "claimed_lines": v["claimed"], "verify": v["checks"]}
                elif verifier is not None:
                    v = await verify(client, verifier, s["text"], str(row.get("evidence") or ""))
                    ok = bool(v.get("valid") and v.get("order_ok"))
                    row["verify"] = {k: v.get(k) for k in ("turn", "before", "after", "valid", "order_ok", "reason")}
                    row["verified_reinterpretation"] = float(row["reinterpretation"]) if ok and row.get("reinterpretation") is not None else 0.0
            except Exception as e:
                row = {"story_id": s["story_id"], "writer": s["writer"], "prompt_id": s["prompt_id"],
                       "control": s.get("control"), "error": f"{type(e).__name__}: {e}"}
            rows.append({"reader": reader_id, "reader_version": manifest.reader_version, "reader_family": reader.family, **row})
            done += 1
            if done % 10 == 0 or done == len(items):
                progress(f"  {done}/{len(items)}")

        await asyncio.gather(*(one(s) for s in items))
    rows.sort(key=lambda r: (r["reader"], r["story_id"]))
    write_jsonl(run_dir(manifest.run_id) / "reads.jsonl", rows)
    return rows
