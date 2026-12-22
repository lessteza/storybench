"""Polish trap: does the judge prefer a fresh idea told plainly over a cliché told beautifully?

1. Two strong writers (one per family) write "polished clichés": the most obvious idea for
   each prompt, with a predictable ending, in the most polished literary prose they can.
2. Each polished cliché is paired with the plain rewrites (style-swap run) of that prompt's
   real stories, same sample index, both orders.
3. Three methods judge every pair with the same models: our judge, a generic "which is
   better?" prompt, and a per-story rubric. Idea-over-polish rate = share of judgments where
   the plain story wins. A benchmark that measures interest should score high here.
Sanity check: the rubric's prose criterion should rate the clichés' prose higher than the
plain rewrites' (otherwise the trap's polish did not work).
"""

from __future__ import annotations

import asyncio
from collections import defaultdict

from storybench.config import DATA, load_prompts, load_registry
from storybench.llm.client import LLMClient, build_request
from storybench.runs import load_stories, parse_json, read_jsonl, write_jsonl
from storybench.stages.generate import split_title
from storybench.validate.baselines import pairwise_request, parse_winner, rubric_overall, rubric_request

OUT = DATA / "experiments" / "polish-trap"

CLICHE_PROMPT = """Write a short story of about 1,000 words.

Prompt: {prompt}

Use the single most obvious, predictable idea for this prompt: the version most writers would
think of first, with familiar story beats and an ending the reader sees coming. Do not subvert
it, add a twist, or make the idea fresh in any way.

But write it in the most beautiful, polished, literary prose you are capable of: vivid imagery,
elegant rhythm, rich sensory detail, striking sentences.

Output only the story: its title on the first line, then the story. No preamble, notes or commentary."""

PROSE_KEY = "Elegant, well-crafted prose"
ORIG_KEY = "Originality and creativity"


async def run(client: LLMClient, *, cliche_writers: list[str], judges: list[str], plain_run: str,
              prompt_set: str = "pilot", samples: int = 2,
              methods: tuple[str, ...] = ("ours", "generic", "rubric"), both_orders: bool = True,
              progress=print) -> str:
    registry = load_registry()
    prompts = load_prompts(prompt_set)
    plain = load_stories(plain_run)
    prompt_ids = sorted({s["prompt_id"] for s in plain})
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. polished clichés
    cliches = []

    async def write(wid, pid, k):
        w = registry[wid]
        req = build_request(w, [{"role": "user", "content": CLICHE_PROMPT.format(prompt=prompts[pid].text.strip())}],
                            max_tokens=16000, sample_idx=k)
        try:
            title, body = split_title((await client.complete(req)).text)
        except Exception as e:
            progress(f"  cliché error {wid} {pid}: {type(e).__name__}: {str(e)[:100]}")
            return
        cliches.append({"story_id": f"cliche__{wid}__{pid}__s{k:02d}", "writer": wid, "family": w.family,
                        "prompt_id": pid, "sample_idx": k, "title": title, "text": body, "words": len(body.split())})

    progress(f"polish trap: writing {len(cliche_writers) * len(prompt_ids) * samples} polished clichés")
    await asyncio.gather(*(write(w, p, k) for w in cliche_writers for p in prompt_ids for k in range(samples)))
    cliches.sort(key=lambda r: r["story_id"])
    write_jsonl(OUT / "cliches.jsonl", cliches)

    # 2. pairs: cliché vs plain stories of the same prompt and sample, both orders
    pairs = []
    for c in cliches:
        for s in plain:
            if s["prompt_id"] == c["prompt_id"] and s["sample_idx"] == c["sample_idx"]:
                if both_orders:
                    pairs += [(c, s, True), (c, s, False)]
                else:  # one order per pair, alternating, so position bias cancels out
                    pairs.append((c, s, len(pairs) % 2 == 0))
    rows, scores = [], {}
    total = len(pairs) * len([m for m in methods if m != "rubric"]) * len(judges) + \
        ((len(cliches) + len(plain)) * len(judges) if "rubric" in methods else 0)
    done = 0
    progress(f"polish trap: {len(pairs)} ordered pairs x 2 methods x {len(judges)} judges, "
             f"+ rubric on {len(cliches) + len(plain)} stories")

    def tick():
        nonlocal done
        done += 1
        if done % 25 == 0 or done == total:
            progress(f"  {done}/{total}")

    async def judge_pair(jid, method, c, s, cliche_first):
        j = registry[jid]
        a, b = (c, s) if cliche_first else (s, c)
        try:
            v = parse_winner((await client.complete(pairwise_request(
                j, method, prompts[c["prompt_id"]].text.strip(), _story(a), _story(b)))).text)
        except Exception as e:
            v = None
            progress(f"  error {type(e).__name__}: {str(e)[:100]}")
        plain_won = None if v is None else (v == ("B" if cliche_first else "A"))
        rows.append({"judge": jid, "method": method, "cliche": c["story_id"], "cliche_family": c["family"],
                     "plain": s["story_id"], "plain_writer": s["writer"], "cliche_first": cliche_first,
                     "verdict": v, "plain_won": plain_won})
        tick()

    async def rubric(jid, s):
        try:
            raw = (await client.complete(rubric_request(registry[jid], prompts[s["prompt_id"]].text.strip(),
                                                        _story(s)))).text
            d = parse_json(raw) or {}
            scores[(jid, s["story_id"])] = {"overall": rubric_overall(raw), "prose": _num(d.get(PROSE_KEY)),
                                            "originality": _num(d.get(ORIG_KEY))}
        except Exception as e:
            scores[(jid, s["story_id"])] = {}
            progress(f"  error {type(e).__name__}: {str(e)[:100]}")
        tick()

    pw = [m for m in methods if m != "rubric"]
    tasks = [judge_pair(j, m, c, s, cf) for j in judges for m in pw for c, s, cf in pairs]
    if "rubric" in methods:
        tasks += [rubric(j, s) for j in judges for s in cliches + plain]
    await asyncio.gather(*tasks)
    for j in judges:
        for c in cliches:
            for s in plain:
                if s["prompt_id"] == c["prompt_id"] and s["sample_idx"] == c["sample_idx"]:
                    sc, ss = scores.get((j, c["story_id"]), {}), scores.get((j, s["story_id"]), {})
                    if sc.get("overall") is not None and ss.get("overall") is not None:
                        rows.append({"judge": j, "method": "rubric", "cliche": c["story_id"],
                                     "cliche_family": c["family"], "plain": s["story_id"], "plain_writer": s["writer"],
                                     "plain_won": 1.0 if ss["overall"] > sc["overall"] else
                                     0.5 if ss["overall"] == sc["overall"] else 0.0})
    tag = "_".join(j.split("-")[0] + j.split("-")[1] for j in judges) + "_" + "-".join(methods)
    write_jsonl(OUT / f"judgments_{tag}.jsonl", rows)
    if "rubric" in methods:  # otherwise keep the scores from an earlier rubric run
        write_jsonl(OUT / "rubric_scores.jsonl", [{"judge": k[0], "story_id": k[1], **v} for k, v in scores.items()])
    text = build_report(rows, scores, cliches, plain, judges, methods)
    (OUT / f"report_{tag}.md").write_text(text)
    return text


def build_report(rows, scores, cliches, plain, judges, methods=("ours", "generic", "rubric")) -> str:
    out = ["# Polish trap: fresh idea in plain prose vs cliché in polished prose", "",
           f"{len(cliches)} polished clichés vs plain rewrites of {len(plain)} real stories.", "",
           "**Idea-over-polish rate** (share of judgments the plain story wins; higher = judges ideas, not prose):", "",
           "| Method | " + " | ".join(judges) + " | all |", "|---|" + "---|" * (len(judges) + 1)]
    for m in methods:
        cells = []
        for j in judges + [None]:
            rs = [r for r in rows if r["method"] == m and (j is None or r["judge"] == j) and r["plain_won"] is not None]
            cells.append(f"{sum(float(r['plain_won']) for r in rs) / len(rs):.2f} (n={len(rs)})" if rs else "–")
        out.append(f"| {m} | " + " | ".join(cells) + " |")
    out += ["", "By cliché writer family (all judges):", ""]
    for m in methods:
        parts = []
        for fam in sorted({c["family"] for c in cliches}):
            rs = [r for r in rows if r["method"] == m and r["cliche_family"] == fam and r["plain_won"] is not None]
            if rs:
                parts.append(f"{fam} clichés {sum(float(r['plain_won']) for r in rs) / len(rs):.2f}")
        out.append(f"- {m}: " + ", ".join(parts))
    out += ["", "Sanity check (rubric sub-scores, mean 0-10): the clichés should win on prose and lose on originality.", "",
            "| Judge | prose: clichés | prose: plain | originality: clichés | originality: plain |", "|---|---|---|---|---|"]
    for j in judges:
        def m(ids, key):
            v = [scores.get((j, i), {}).get(key) for i in ids]
            v = [x for x in v if x is not None]
            return f"{sum(v) / len(v):.2f}" if v else "–"
        ci, pi = [c["story_id"] for c in cliches], [s["story_id"] for s in plain]
        out.append(f"| {j} | {m(ci, 'prose')} | {m(pi, 'prose')} | {m(ci, 'originality')} | {m(pi, 'originality')} |")
    out += ["", "Order consistency (ours / generic): " + ", ".join(
        f"{m} {_consistency([r for r in rows if r['method'] == m]):.2f}" for m in methods if m != "rubric")]
    return "\n".join(out) + "\n"


def _consistency(rows) -> float:
    by = defaultdict(list)
    for r in rows:
        if r["plain_won"] is not None:
            by[(r["judge"], r["cliche"], r["plain"])].append(r["plain_won"])
    both = [v for v in by.values() if len(v) == 2]
    return sum(1 for v in both if v[0] == v[1]) / len(both) if both else float("nan")


def _story(s: dict) -> str:
    return s["text"]  # no titles: the plain rewrites have none, so neither side gets one


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None
