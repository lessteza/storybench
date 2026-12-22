"""Experiment: an order-dependent check on the reader's reinterpretation claim.

After the chunked read, the reader quotes an earlier line that "now reads differently".
A verifier call (no re-reading) receives the story in reading order plus that quote and
must name the later line that changes its meaning, state the before/after meanings, and
decide whether the recasting is valid (the earlier line precedes the turn, the "before"
reading is natural given what precedes it, and the events are in an order that makes sense).

verified_reinterpretation = reinterpretation if the verifier says valid AND both quotes are
found in the text with the earlier line before the turn; else 0.

Pass criteria: it must fall on shuffled and swapped controls (gpt-test) while keeping its
correlation with human Surprise on HANNA human-written stories.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from storybench.config import DATA, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, parse_json, read_jsonl, write_jsonl
from storybench.stages.controls import make_controls
from storybench.validate.hanna import load_hanna, spearman

VERIFY_PROMPT = """A reader has just finished the story below. The reader claims that this earlier line reads differently once the story is over:

EARLIER LINE: "{evidence}"

=== STORY (in the order the reader read it) ===
{story}
=== END ===

Check the claim. Answer as JSON:
{{"turn": "quote, word for word, the LATER line that changes the earlier line's meaning; empty if none",
  "before": "what the earlier line most naturally meant when first read, given only what came before it",
  "after": "what it means once the turn is known",
  "valid": true or false,
  "reason": "one sentence"}}

"valid" is true only if ALL hold: the earlier line comes before the turn in the text; the "before"
meaning is the natural reading at that point; the turn genuinely changes the earlier line's meaning
(not merely adds information); and the story's events are told in an order that makes sense."""

VERIFY_MANY_PROMPT = """A reader has just finished the story below. The reader claims that these earlier lines read differently once the story is over:

{lines}

=== STORY (in the order the reader read it) ===
{story}
=== END ===

Check each claim on its own. Answer as JSON:
{{"checks": [{{"line": number of the claimed line,
  "turn": "quote, word for word, the LATER line that changes its meaning; empty if none",
  "before": "what the earlier line most naturally meant when first read, given only what came before it",
  "after": "what it means once the turn is known",
  "valid": true or false,
  "reason": "one sentence"}}]}}

"valid" is true only if ALL hold: the earlier line comes before the turn in the text; the "before"
meaning is the natural reading at that point; the turn genuinely changes the earlier line's meaning
(not merely adds information); and the story's events are told in an order that makes sense."""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", (s or "").lower())).strip()


def find_pos(quote: str, text: str) -> int:
    """Position of the quote (or its first 6-word run found) in text, or -1."""
    q, t = _norm(quote).split(), _norm(text)
    if len(q) < 3:
        return -1
    if len(q) <= 6:
        return t.find(" ".join(q))
    for i in range(len(q) - 5):
        pos = t.find(" ".join(q[i:i + 6]))
        if pos != -1:
            return pos
    return -1


async def verify(client: LLMClient, model, text: str, evidence: str) -> dict:
    if not evidence or len(_norm(evidence).split()) < 3:
        return {"valid": False, "reason": "no evidence quote", "order_ok": False}
    req = build_request(model, [{"role": "user", "content": VERIFY_PROMPT.format(evidence=evidence, story=text)}],
                        max_tokens=500, temperature=0, seed=0, json_mode=True)
    out = parse_json((await client.complete(req)).text) or {}
    ev_pos, turn_pos = find_pos(evidence, text), find_pos(str(out.get("turn", "")), text)
    out["order_ok"] = ev_pos != -1 and turn_pos != -1 and ev_pos < turn_pos
    out["valid"] = _is_true(out.get("valid"))
    return out


def _is_true(v) -> bool:
    return v is True or (isinstance(v, str) and v.strip().lower() == "true")


async def verify_many(client: LLMClient, model, text: str, lines: list[str]) -> dict:
    """Check up to three claimed lines in one call. "accepted" counts those that are valid and in the right order."""
    lines = [x for x in lines if find_pos(x, text) != -1]
    if not lines:
        return {"accepted": 0, "checks": [], "claimed": 0}
    listed = "\n".join(f'{i}. "{x}"' for i, x in enumerate(lines, start=1))
    req = build_request(model, [{"role": "user", "content": VERIFY_MANY_PROMPT.format(lines=listed, story=text)}],
                        max_tokens=1200, temperature=0, seed=0, json_mode=True)
    checks = (parse_json((await client.complete(req)).text) or {}).get("checks") or []
    good = set()
    for c in checks:
        n = c.get("line")
        if isinstance(n, int) and 1 <= n <= len(lines) and _is_true(c.get("valid")):
            start, turn = find_pos(lines[n - 1], text), find_pos(str(c.get("turn", "")), text)
            if turn != -1 and start < turn:
                good.add(n)
    return {"accepted": len(good), "checks": checks, "claimed": len(lines)}


def _verified(read: dict, v: dict) -> float:
    r = read.get("reinterpretation")
    return float(r) if (r is not None and v.get("valid") and v.get("order_ok")) else 0.0


async def run(verifier_id: str, client: LLMClient, *, run_id: str, hanna_reads: Path,
              progress=print) -> str:
    model = load_registry()[verifier_id]
    # gpt-test stories + the same deterministic controls the reader saw
    stories = [s for s in load_stories(run_id) if s["track"] != "long"]
    texts = {s["story_id"]: s["text"] for s in stories + make_controls(stories, 2)}
    reads = [r for r in read_jsonl(DATA / "runs" / run_id / "reads.jsonl") if "error" not in r]
    hanna_text = {s["story_id"]: s["text"] for s in load_hanna()}
    h_reads = [r for r in read_jsonl(hanna_reads) if "error" not in r] if hanna_reads else []

    jobs = [("run", r, texts[r["story_id"]]) for r in reads] + [("hanna", r, hanna_text[r["story_id"]]) for r in h_reads]
    progress(f"verifying {len(jobs)} reinterpretation claims with {verifier_id}")
    results: list[dict] = []

    async def one(kind, r, text):
        try:
            v = await verify(client, model, text, str(r.get("evidence") or ""))
        except Exception as e:
            v = {"valid": False, "order_ok": False, "error": f"{type(e).__name__}: {e}"}
        results.append({"kind": kind, "story_id": r["story_id"], "control": r.get("control"),
                        "reinterpretation": r.get("reinterpretation"), "verify": v,
                        "verified_reinterpretation": _verified(r, v),
                        "human_surprise": (r.get("human") or {}).get("Surprise")})

    await asyncio.gather(*(one(*j) for j in jobs))
    out_dir = DATA / "validation"
    tag = "" if run_id == "gpt-test" else f"_{run_id}"
    write_jsonl(out_dir / f"reinterp_check_{verifier_id}{tag}.jsonl", sorted(results, key=lambda x: x["story_id"]))
    report = build_report(results, verifier_id)
    (out_dir / f"reinterp_check_{verifier_id}{tag}.md").write_text(report)
    return report


def build_report(results: list[dict], verifier_id: str) -> str:
    run = [x for x in results if x["kind"] == "run"]
    base = {x["story_id"]: x for x in run if not x["control"]}
    lines = [f"# Reinterpretation check: verifier {verifier_id}", "",
             "| Set | n | raw reinterpretation | verified | valid rate | errors |", "|---|---|---|---|---|---|"]
    for label, rows in [("real stories", [x for x in run if not x["control"]]),
                        ("shuffled", [x for x in run if x["control"] == "shuffle"]),
                        ("swapped ending", [x for x in run if x["control"] == "swap"]),
                        ("HANNA human", [x for x in results if x["kind"] == "hanna"])]:
        n = len(rows)
        raw = sum(float(x["reinterpretation"] or 0) for x in rows) / n if n else 0
        ver = sum(x["verified_reinterpretation"] for x in rows) / n if n else 0
        valid = sum(1 for x in rows if x["verify"].get("valid") and x["verify"].get("order_ok")) / n if n else 0
        errs = sum(1 for x in rows if "error" in x["verify"])
        lines.append(f"| {label} | {n} | {raw:.2f} | {ver:.2f} | {valid:.2f} | {errs} |")
    h = [x for x in results if x["kind"] == "hanna"]
    if not h:
        return "\n".join(lines)
    rho_raw = spearman([x["reinterpretation"] for x in h], [x["human_surprise"] for x in h])
    rho_ver = spearman([x["verified_reinterpretation"] for x in h], [x["human_surprise"] for x in h])
    lines += ["", f"HANNA human stories, Spearman with human Surprise: raw {rho_raw:+.2f}, verified {rho_ver:+.2f}."]
    return "\n".join(lines)
