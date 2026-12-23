"""Build a markdown report for a run from stories, judgments and reads."""

from __future__ import annotations

import itertools
import re
from collections import Counter, defaultdict

from storybench.checks import run_checks
from storybench.metrics import bt
from storybench.runs import load_stories, read_jsonl, run_dir

# Phrases and names that LLM fiction overuses. Diagnostic only.
SLOP = [
    "a testament to", "tapestry", "the weight of", "let out a breath", "didn't know she was holding",
    "didn't know he was holding", "a mix of", "in that moment", "little did", "palpable",
    "shiver down", "eyes widened", "it was as if", "a sense of", "the air was thick", "whispered",
    "echoed", "unspoken", "hung in the air", "for the first time in", "something shifted",
    "couldn't help but", "barely above a whisper", "the scent of", "a symphony of", "dance of",
]
STOCK_NAMES = ["elara", "kael", "lyra", "elias", "silas", "thorne", "lily", "maya", "sarah",
               "eleanor", "marcus", "finn", "aria", "ezra", "clara", "jonah", "anya", "oliver"]


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _f(x, nd=2):
    return "–" if x is None else f"{x:.{nd}f}"


def _jaccard(a: str, b: str) -> float:
    wa = {w for w in re.findall(r"[a-z']+", a.lower()) if len(w) > 3}
    wb = {w for w in re.findall(r"[a-z']+", b.lower()) if len(w) > 3}
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def self_preference(valid: list[dict]) -> list[str]:
    """On cross-family pairs, how often each family's writers win, by judge family."""
    cross = [j for j in valid if j.get("family_a") and j["family_a"] != j["family_b"]]
    if not cross:
        return []
    fams = sorted({j["family_a"] for j in cross} | {j["family_b"] for j in cross})
    judge_fams = sorted({j["judge_family"] for j in cross})
    out = ["### Self-preference on cross-family pairs", "",
           "Win rate of each writer family, by the family of the judge.", "",
           "| Writer family | " + " | ".join(f"judged by {f}" for f in judge_fams) + " | all judges |",
           "|---|" + "---|" * (len(judge_fams) + 1)]
    for wf in fams:
        cells = []
        for jf in judge_fams + [None]:
            rel = [j for j in cross if wf in (j["family_a"], j["family_b"]) and (jf is None or j["judge_family"] == jf)]
            wins = sum(1 for j in rel if (j["family_a"] if j["verdict"] == "A" else j["family_b"]) == wf)
            cells.append(f"{wins / len(rel):.2f} (n={len(rel)})" if rel else "–")
        out.append(f"| {wf} | " + " | ".join(cells) + " |")
    out.append("")
    for jf in judge_fams:
        own = [j for j in cross if j["judge_family"] == jf and jf in (j["family_a"], j["family_b"])]
        other = [j for j in cross if j["judge_family"] != jf and jf in (j["family_a"], j["family_b"])]
        if own and other:
            r_own = sum(1 for j in own if (j["family_a"] if j["verdict"] == "A" else j["family_b"]) == jf) / len(own)
            r_oth = sum(1 for j in other if (j["family_a"] if j["verdict"] == "A" else j["family_b"]) == jf) / len(other)
            out.append(f"- **{jf} self-preference:** {jf} writers win {r_own:.2f} when {jf} judges, "
                       f"{r_oth:.2f} when other families judge (difference {r_own - r_oth:+.2f}).")
    return out + [""]


def build(run_id: str, prompts: dict | None = None) -> str:
    d = run_dir(run_id)
    all_stories = load_stories(run_id, ok_only=False)
    stories = [s for s in all_stories if s["status"] == "ok"]
    judgments = read_jsonl(d / "judgments.jsonl")
    reads = read_jsonl(d / "reads.jsonl")
    writers = sorted({s["writer"] for s in all_stories})
    out = [f"# Run report: {run_id}", ""]
    out.append(f"{len(stories)} usable stories of {len(all_stories)} "
               f"({dict(Counter(s['status'] for s in all_stories))}).")
    out.append("")

    # --- A. pairwise -------------------------------------------------------------
    if judgments:
        out += ["## A. Head-to-head quality (Bradley-Terry)", ""]
        valid = [j for j in judgments if j["winner_writer"]]
        outcomes_by_prompt = defaultdict(list)
        for j in valid:
            loser = j["writer_b"] if j["winner_writer"] == j["writer_a"] else j["writer_a"]
            outcomes_by_prompt[j["prompt_id"]].append((j["winner_writer"], loser))
        all_out = [o for v in outcomes_by_prompt.values() for o in v]
        scores = bt.fit(all_out)
        boot = bt.hierarchical(valid)
        ci = boot["ci"]
        per_judge = {}
        for judge in sorted({j["judge"] for j in valid}):
            per_judge[judge] = bt.fit([(j["winner_writer"],
                                        j["writer_b"] if j["winner_writer"] == j["writer_a"] else j["writer_a"])
                                       for j in valid if j["judge"] == judge])
        judges = sorted(per_judge)
        out.append("| Writer | BT score | 90% CI | rank (90%) | Win rate | " + " | ".join(f"{j} only" for j in judges) + " |")
        out.append("|---|---|---|---|---|" + "---|" * len(judges))
        for w in sorted(scores, key=scores.get, reverse=True):
            games = [o for o in all_out if w in o]
            wr = sum(1 for o in games if o[0] == w) / len(games) if games else None
            lo, hi = ci.get(w, (None, None))
            r1, r2 = boot["rank"].get(w, ("–", "–"))
            out.append(f"| {w} | {_f(scores[w])} | [{_f(lo)}, {_f(hi)}] | {r1 if r1 == r2 else f'{r1}–{r2}'} | {_f(wr)} | "
                       + " | ".join(_f(per_judge[j].get(w)) for j in judges) + " |")
        out.append("")
        order = sorted(scores, key=scores.get, reverse=True)
        unclear = [f"{a} vs {b} ({boot['beats'].get((a, b), 0):.2f})" for a, b in zip(order, order[1:])
                   if boot["beats"].get((a, b), 0) < 0.95]
        out += ["Intervals and ranks resample prompts, samples and judges. "
                + ("Neighbours not separated (share of resamples in which the first is ahead, below 0.95): "
                   + "; ".join(unclear) + "." if unclear else "All neighbouring writers are separated."), ""]
        n_err = sum(1 for j in judgments if not j["verdict"] and str(j.get("rationale") or "").startswith("ERROR"))
        n_parse = sum(1 for j in judgments if not j["verdict"]) - n_err
        a_rate = _mean([1.0 if j["verdict"] == "A" else 0.0 for j in valid])
        # order consistency: same pair, same judge, both orders -> same winner?
        by_pair = defaultdict(list)
        for j in valid:
            by_pair[(j["judge"], frozenset((j["story_a"], j["story_b"])))].append(j["winner_writer"])
        both = [v for v in by_pair.values() if len(v) == 2]
        consistency = _mean([1.0 if v[0] == v[1] else 0.0 for v in both])
        # cross-judge agreement on the same ordered comparison
        keyed = defaultdict(dict)
        for j in valid:
            keyed[(j["story_a"], j["story_b"])][j["judge"]] = j["winner_writer"]
        agree = [len(set(v.values())) == 1 for v in keyed.values() if len(v) >= 2]
        length_win = _mean([1.0 if (j["words_a"] > j["words_b"]) == (j["verdict"] == "A") else 0.0
                            for j in valid if j["words_a"] != j["words_b"]])
        out += [
            f"- Judge prompt: {', '.join(sorted({j.get('judge_prompt', 'v1') for j in judgments}))}.",
            f"- Judgments: {len(judgments)} ({n_parse} unparseable, {n_err} call errors).",
            f"- Position bias: story A won {_f(a_rate)} of the time (0.50 = none).",
            f"- Order consistency (same winner in both orders): {_f(consistency)}.",
            f"- Judge agreement (on comparisons both judges made): {_f(_mean([1.0 if a else 0.0 for a in agree]))} over {len(agree)}.",
            f"- Longer story won: {_f(length_win)} of the time.",
            "",
        ]
        out += self_preference(valid)

    # --- B. reader process --------------------------------------------------------
    if reads:
        ok_reads = [r for r in reads if "error" not in r]
        out += ["## B. Reader process", ""]
        cols = ["accepted_lines", "verified_reinterpretation", "surprise", "reinterpretation", "earned_surprise",
                "coherence", "engagement", "mean_stakes"]
        cols = [c for c in cols if any(r.get(c) is not None for r in ok_reads)]
        for reader in sorted({r["reader"] for r in ok_reads}):
            rr = [r for r in ok_reads if r["reader"] == reader]
            real = [r for r in rr if not r.get("control")]
            out += [f"### Reader: {reader}", "", "| Writer | " + " | ".join(cols) + " |",
                    "|---|" + "---|" * len(cols)]
            for w in writers:
                rs = [r for r in real if r["writer"] == w]
                if rs:
                    out.append(f"| {w} | " + " | ".join(
                        _f(_mean([float(r[c]) if r.get(c) is not None else None for r in rs])) for c in cols) + " |")
            out += ["", "Negative controls (should score lower than the real stories they came from):", "",
                    "| Control | n | metric | real | control | drop |", "|---|---|---|---|---|---|"]
            base = {r["story_id"]: r for r in real}
            for kind in ("shuffle", "swap"):
                ctl = [r for r in rr if r.get("control") == kind]
                for c in [x for x in ("accepted_lines", "verified_reinterpretation", "coherence", "reinterpretation", "engagement") if x in cols]:
                    pairs = []
                    for r in ctl:
                        b = base.get(r["story_id"].split("__ctl-")[0])
                        if b and b.get(c) is not None and r.get(c) is not None:
                            pairs.append((float(b[c]), float(r[c])))
                    if pairs:
                        rv, cv = _mean([p[0] for p in pairs]), _mean([p[1] for p in pairs])
                        out.append(f"| {kind} | {len(pairs)} | {c} | {_f(rv)} | {_f(cv)} | {_f(rv - cv)} |")
            out.append("")
        n_err = len(reads) - len(ok_reads)
        out += [f"- Reads: {len(reads)} ({n_err} errors).", ""]

    from storybench.stages.continuity import report as continuity_report
    out += continuity_report(read_jsonl(d / "continuity.jsonl"))

    from storybench.stages.originality import report as originality_report, sound_stories
    out += originality_report(read_jsonl(d / "originality.jsonl"), sound_stories(run_id))

    from storybench.stages.transform import compare_report
    out += compare_report(run_id)

    from storybench.stages.novelty import report as novelty_report
    out += novelty_report(run_id).splitlines()

    # --- constraints --------------------------------------------------------------
    if prompts:
        results = defaultdict(list)
        for s in stories:
            if s["prompt_id"] in prompts:
                for c in run_checks(prompts[s["prompt_id"]], s["title"], s["text"]):
                    results[(s["writer"], c["check"])].append(c["ok"])
        if results:
            kinds = sorted({k for _, k in results})
            out += ["## Constraints kept (machine-checked)", "", "| Writer | " + " | ".join(kinds) + " |",
                    "|---|" + "---|" * len(kinds)]
            for w in writers:
                out.append(f"| {w} | " + " | ".join(
                    f"{sum(v)}/{len(v)}" if (v := results.get((w, k))) else "–" for k in kinds) + " |")
            out.append("")

    # --- D/E. variety and diagnostics -------------------------------------------
    out += ["## F. Variety and diagnostics", ""]
    out.append("| Writer | words (mean) | slop per 1k words | stock names | within-prompt overlap | top names |")
    out.append("|---|---|---|---|---|---|")
    for w in writers:
        ws = [s for s in stories if s["writer"] == w]
        text = " ".join(s["text"].lower() for s in ws)
        n_words = max(1, len(text.split()))
        slop = sum(text.count(p) for p in SLOP) / n_words * 1000
        names = Counter(n for n in STOCK_NAMES for _ in re.finditer(rf"\b{n}\b", text))
        caps = Counter(m for s in ws for m in set(re.findall(r"(?<![.!?\"]\s)(?<!^)\b([A-Z][a-z]{2,})\b", s["text"])))
        by_prompt = defaultdict(list)
        for s in ws:
            by_prompt[s["prompt_id"]].append(s["text"])
        overlaps = [_jaccard(a, b) for v in by_prompt.values() for a, b in itertools.combinations(v, 2)]
        top = ", ".join(n for n, _ in caps.most_common(4))
        out.append(f"| {w} | {_f(_mean([s['words'] for s in ws]), 0)} | {_f(slop)} | "
                   f"{sum(names.values())} | {_f(_mean(overlaps))} | {top} |")
    out.append("")
    return "\n".join(out)
