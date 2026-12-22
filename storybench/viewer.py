"""Two self-contained HTML pages for a run, both opened straight from disk.

- viewer: browse the stories with their win rates, reader scores and constraint checks.
- vote:   a blind A/B page for people. Writers are hidden, sides are random, and votes are saved
          in the browser and downloaded as a file for `storybench human-report`.
Both contain full story text, so they stay under data/ (not in git).
"""

from __future__ import annotations

import html
import itertools
import json
import random
from collections import defaultdict
from pathlib import Path

from storybench.checks import run_checks
from storybench.config import DATA, load_prompts
from storybench.metrics.stats import clustered_ci
from storybench.runs import load_stories, read_jsonl, run_dir

CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#191919;--dim:#666;--line:#ddd;--card:#f6f6f4;--accent:#257de0}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--fg:#efefef;--dim:#9c9c9c;--line:#3a3a3a;--card:#232323;--accent:#338ced}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px 120px}h1{font-size:1.4rem;margin:0 0 4px}h2{font-size:1.1rem;margin:32px 0 8px}
.dim{color:var(--dim)}.story{font-family:Georgia,serif;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere}
details{border:1px solid var(--line);border-radius:8px;margin:8px 0;padding:10px 14px}summary{cursor:pointer}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:24px}@media(max-width:800px){.pair{grid-template-columns:1fr}}
.pair>section{background:var(--card);border-radius:8px;padding:16px 20px}
fieldset{border:0;padding:0;margin:14px 0}legend{padding:0;margin-bottom:6px}
label{display:inline-block;border:1px solid var(--line);border-radius:6px;padding:8px 14px;margin:0 8px 8px 0;cursor:pointer}
label:has(:checked){border-color:var(--accent);outline:1px solid var(--accent)}
button{font:inherit;padding:10px 18px;border-radius:6px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
button.main{background:var(--accent);border-color:var(--accent);color:#fff}button:disabled{opacity:.45;cursor:default}
"""


def _page(title: str, body: str) -> str:
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f"<style>{CSS}</style></head><body><main>{body}</main></body></html>")


# --- browse -----------------------------------------------------------------------------

def build_viewer(run_id: str, prompt_set: str) -> Path:
    from storybench.stages.novelty import story_value
    prompts, stories = load_prompts(prompt_set), load_stories(run_id, ok_only=False)
    value = story_value(run_id)
    reads: dict[str, list[dict]] = defaultdict(list)
    for r in read_jsonl(run_dir(run_id) / "reads.jsonl"):
        reads[r["story_id"]].append(r)
    e = html.escape
    body = [f"<h1>{e(run_id)}</h1><p class=dim>{len(stories)} stories. Sorted by win rate within each prompt.</p>"]
    for pid in sorted({s["prompt_id"] for s in stories}):
        body.append(f"<h2>{e(pid)}</h2><p>{e(prompts[pid].text) if pid in prompts else ''}</p>")
        for s in sorted((s for s in stories if s["prompt_id"] == pid), key=lambda s: -value.get(s["story_id"], -1)):
            facts = [f"{s['words']} words"]
            if s["status"] != "ok":
                facts.append(s["status"])
            if s["story_id"] in value:
                facts.append(f"win rate {value[s['story_id']]:.2f}")
            for r in reads[s["story_id"]]:
                if r.get("accepted_lines") is not None:
                    facts.append(f"{r['accepted_lines']:.0f} earlier lines changed meaning ({r['reader']})")
                if r.get("verified_reinterpretation") is not None:
                    facts.append(f"reinterpretation {r['verified_reinterpretation']:.0f} ({r['reader']})")
            if pid in prompts:
                facts += [f"{c['check']}: {'pass' if c['ok'] else 'FAIL'}, {c['detail']}"
                          for c in run_checks(prompts[pid], s["title"], s["text"])]
            body.append(f"<details><summary><b>{e(s['title'] or '(untitled)')}</b> · {e(s['writer'])} "
                        f"<span class=dim>· {e(' · '.join(facts))}</span></summary>"
                        f"<div class=story>{e(s['text'])}</div></details>")
    path = run_dir(run_id) / "viewer.html"
    path.write_text(_page(f"story-bench: {run_id}", "".join(body)))
    return path


# --- blind human votes --------------------------------------------------------------------

QUESTIONS = [("better", "Which is the better story?"), ("surprise", "Which surprised you more, in a way that made sense?"),
             ("idea", "Which has the fresher idea?")]


def pick_pairs(stories: list[dict], n: int, seed: int = 0) -> list[tuple[dict, dict]]:
    """n same-prompt pairs by different writers, spread evenly over writer pairs, sides random."""
    rng = random.Random(seed)
    buckets: dict[tuple[str, str], list] = defaultdict(list)
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    for s in sorted(stories, key=lambda s: s["story_id"]):
        by_prompt[s["prompt_id"]].append(s)
    for pool in by_prompt.values():
        for a, b in itertools.combinations(pool, 2):
            if a["writer"] != b["writer"] and a["sample_idx"] == b["sample_idx"]:
                buckets[tuple(sorted((a["writer"], b["writer"])))].append((a, b) if rng.random() < 0.5 else (b, a))
    for v in buckets.values():
        rng.shuffle(v)
    out: list = []
    while len(out) < n and any(buckets.values()):
        for k in sorted(buckets):
            if buckets[k] and len(out) < n:
                out.append(buckets[k].pop())
    rng.shuffle(out)
    return out


VOTE_JS = """
const D=JSON.parse(document.getElementById('data').textContent),K='storybench-'+D.kit;
let st=JSON.parse(localStorage.getItem(K)||'{"rater":"","votes":{}}'),i=0;
const $=id=>document.getElementById(id),save=()=>localStorage.setItem(K,JSON.stringify(st));
const done=p=>{const v=st.votes[p.id];return v&&D.questions.every(q=>v[q[0]])};
i=Math.max(0,D.pairs.findIndex(p=>!done(p)));$('rater').value=st.rater;
$('rater').oninput=e=>{st.rater=e.target.value;save()};
function show(){const p=D.pairs[i];$('prompt').textContent=p.prompt;
 for(const s of ['a','b']){$(s+'t').textContent=p[s].title;$(s+'x').textContent=p[s].text}
 $('qs').replaceChildren(...D.questions.map(([k,t])=>{const f=document.createElement('fieldset'),l=document.createElement('legend');
  l.textContent=t;f.append(l);for(const o of [['A','Story A'],['tie','No difference'],['B','Story B']]){const b=document.createElement('label'),r=document.createElement('input');
  r.type='radio';r.name=k;r.value=o[0];r.checked=(st.votes[p.id]||{})[k]===o[0];
  r.onchange=()=>{(st.votes[p.id]??={})[k]=o[0];save();stat()};b.append(r,' '+o[1]);f.append(b)}return f}));
 stat()}
function stat(){const n=D.pairs.filter(done).length;$('n').textContent=`Pair ${i+1} of ${D.pairs.length} · ${n} finished`;
 $('prev').disabled=i===0;$('next').disabled=i===D.pairs.length-1;$('save').disabled=!n}
$('prev').onclick=()=>{i--;show();scrollTo(0,0)};$('next').onclick=()=>{i++;show();scrollTo(0,0)};
$('save').onclick=()=>{const votes=Object.fromEntries(D.pairs.filter(done).map(p=>[p.id,st.votes[p.id]]));
 const u=URL.createObjectURL(new Blob([JSON.stringify({kit:D.kit,rater:st.rater||'anonymous',votes},null,1)],{type:'application/json'}));
 const a=document.createElement('a');a.href=u;a.download=`votes-${(st.rater||'anonymous').replace(/\\W+/g,'-')}.json`;a.click();URL.revokeObjectURL(u)};
show();
"""


def build_vote_page(run_id: str, prompt_set: str, n: int, seed: int = 0) -> tuple[Path, int]:
    """Write vote.html (safe to send to raters) and vote_key.json (who wrote what; keep it)."""
    prompts = load_prompts(prompt_set)
    pairs = pick_pairs([s for s in load_stories(run_id) if s["track"] != "long"], n, seed)
    if not pairs:
        raise ValueError(f"run {run_id} has no two writers on the same prompt")
    kit = f"{run_id}-{seed}-{len(pairs)}"
    data = {"kit": kit, "questions": QUESTIONS, "pairs": [
        {"id": f"p{k:03d}", "prompt": prompts[a["prompt_id"]].text.strip(),
         "a": {"title": a["title"], "text": a["text"]}, "b": {"title": b["title"], "text": b["text"]}}
        for k, (a, b) in enumerate(pairs)]}
    key = {"kit": kit, "pairs": {f"p{k:03d}": {
        "prompt_id": a["prompt_id"], "story_a": a["story_id"], "story_b": b["story_id"],
        "writer_a": a["writer"], "writer_b": b["writer"]} for k, (a, b) in enumerate(pairs)}}
    d = run_dir(run_id)
    _write_votes(d, data, key)
    return d / "vote.html", len(pairs)


def _write_votes(d: Path, data: dict, key: dict) -> None:
    d.mkdir(parents=True, exist_ok=True)
    body = ("<h1>Which story is better?</h1><p class=dim>Read both, then answer. Go with your own taste; there are no right "
            "answers. Your votes are saved in this browser. When you finish or want to stop, download them and send the file "
            "back.</p><p>Your name or initials: <input id=rater></p><p class=dim id=n></p>"
            "<p><b>Prompt:</b> <span id=prompt></span></p><div class=pair><section><p class=dim>Story A</p><h2 id=at></h2>"
            "<div class=story id=ax></div></section><section><p class=dim>Story B</p><h2 id=bt></h2><div class=story id=bx>"
            "</div></section></div><form id=qs></form><button id=prev>Back</button> <button id=next class=main>Next pair"
            "</button> <button id=save>Download votes</button>"
            # "<" is escaped so that story text can never close the script element
            f'<script type="application/json" id=data>{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>'
            f"<script>{VOTE_JS}</script>")
    (d / "vote.html").write_text(_page("Which story is better?", body))
    (d / "vote_key.json").write_text(json.dumps(key, indent=1))


# --- do readers mind plot holes? -------------------------------------------------------------

HOLES = DATA / "votes" / "plotholes"


def build_hole_page(n: int = 12, seed: int = 0, d: Path = HOLES, pairs: list[dict] | None = None) -> tuple[Path, int]:
    """Vote page of the n shortest plot-hole pairs. Raters are not told what is wrong; the key stays behind."""
    if pairs is None:
        from storybench.validate.pairsets import load_plotholes
        pairs = load_plotholes()
    chosen = sorted(range(len(pairs)), key=lambda k: len(pairs[k]["right"].split()))[:n]
    rng = random.Random(seed)
    sides = [k % 2 == 0 for k in range(len(chosen))]  # the sound copy is on each side equally often
    rng.shuffle(chosen)
    rng.shuffle(sides)
    kit = f"plotholes-{seed}-{len(chosen)}"
    data: dict = {"kit": kit, "questions": QUESTIONS[:1], "pairs": []}
    key: dict = {"kit": kit, "pairs": {}}
    for i, (k, sound_first) in enumerate(zip(chosen, sides)):
        a, b = (pairs[k]["right"], pairs[k]["wrong"]) if sound_first else (pairs[k]["wrong"], pairs[k]["right"])
        data["pairs"].append({"id": f"p{i:03d}", "prompt": "Two versions of one tale. They differ in small ways.",
                              "a": {"title": "", "text": a}, "b": {"title": "", "text": b}})
        key["pairs"][f"p{i:03d}"] = {"pair": k, "sound": "A" if sound_first else "B", "hole": pairs[k]["note"]}
    _write_votes(d, data, key)
    return d / "vote.html", len(chosen)


def _load_votes(key: dict, vote_files: list[Path]) -> dict[str, dict[str, dict]]:
    votes: dict[str, dict[str, dict]] = {}
    for f in vote_files:
        v = json.loads(Path(f).read_text())
        if v.get("kit") != key["kit"]:
            raise ValueError(f"{f} belongs to kit {v.get('kit')!r}, not {key['kit']!r}")
        if v["rater"] in votes:
            raise ValueError(f"two files from rater {v['rater']!r}; give each rater a distinct name")
        votes[v["rater"]] = v["votes"]
    return votes


def _rater_agreement(votes: dict[str, dict[str, dict]]) -> str | None:
    inter = [(pid, float(a[pid]["better"] == b[pid]["better"])) for a, b in itertools.combinations(votes.values(), 2)
             for pid in a if pid in b and "tie" not in (a[pid]["better"], b[pid]["better"])]
    if not inter:
        return None
    m, lo, hi = clustered_ci(inter)
    return f"- Raters agree with each other: {m:.2f} ({lo:.2f}-{hi:.2f}). This is the ceiling for any judge."


def hole_report(vote_files: list[Path], d: Path = HOLES, judged: list[dict] = ()) -> str:
    """How often people pick the sound copy, next to each judge on the same pairs. A tie is half."""
    key = json.loads((d / "vote_key.json").read_text())
    votes = _load_votes(key, vote_files)
    items = [(pid, 0.5 if v[pid]["better"] == "tie" else float(v[pid]["better"] == k["sound"]))
             for v in votes.values() for pid, k in key["pairs"].items() if pid in v]
    m, lo, hi = clustered_ci(items)
    out = ["# Do readers mind plot holes?", "", f"{len(votes)} raters, {len(items)} votes on {len(key['pairs'])} pairs.", "",
           "| Who | Picks the copy without the plot hole |", "|---|---|", f"| People | {m:.2f} ({lo:.2f}-{hi:.2f}) |"]
    used = {k["pair"] for pid, k in key["pairs"].items() if any(pid in v for v in votes.values())}
    for method in sorted({r["method"] for r in judged}):
        m, lo, hi = clustered_ci((r["pair"], r["correct"]) for r in judged
                                 if r["method"] == method and r["pair"] in used and r["correct"] is not None)
        out.append(f"| Judge, {method} | {m:.2f} ({lo:.2f}-{hi:.2f}) |")
    return "\n".join(out + ["", *filter(None, [_rater_agreement(votes)])]) + "\n"


def human_report(run_id: str, vote_files: list[Path]) -> str:
    """Win rates by human vote, agreement between raters, and agreement with each LLM judge."""
    d = run_dir(run_id)
    key = json.loads((d / "vote_key.json").read_text())
    votes = _load_votes(key, vote_files)
    pts = {"A": 1.0, "tie": 0.5, "B": 0.0}
    out = [f"# Human votes: {run_id}", "", f"{len(votes)} raters, {sum(map(len, votes.values()))} pair votes.", "",
           "| Writer | " + " | ".join(q for q, _ in QUESTIONS) + " |", "|---|" + "---|" * len(QUESTIONS)]
    writers = sorted({k[s] for k in key["pairs"].values() for s in ("writer_a", "writer_b")})
    for w in writers:
        cells = []
        for q, _ in QUESTIONS:
            items = [(k["prompt_id"], pts[v[pid][q]] if k["writer_a"] == w else 1 - pts[v[pid][q]])
                     for v in votes.values() for pid, k in key["pairs"].items()
                     if pid in v and w in (k["writer_a"], k["writer_b"])]
            m, lo, hi = clustered_ci(items)
            cells.append(f"{m:.2f} ({lo:.2f}-{hi:.2f})" if items else "–")
        out.append(f"| {w} | " + " | ".join(cells) + " |")
    out += ["", "Win rates count a tie as half; 90% intervals resample prompts.", ""]
    out += filter(None, [_rater_agreement(votes)])
    verdicts: dict[str, dict[frozenset, list[str]]] = defaultdict(lambda: defaultdict(list))
    for j in read_jsonl(d / "judgments.jsonl"):
        if j.get("verdict"):
            verdicts[j["judge"]][frozenset((j["story_a"], j["story_b"]))].append(j["story_a" if j["verdict"] == "A" else "story_b"])
    for judge in sorted(verdicts):
        items = [(pid, float(picked == k["story_a" if v[pid]["better"] == "A" else "story_b"]))
                 for v in votes.values() for pid, k in key["pairs"].items() if pid in v and v[pid]["better"] != "tie"
                 for picked in verdicts[judge].get(frozenset((k["story_a"], k["story_b"])), [])]
        if items:
            m, lo, hi = clustered_ci(items)
            out.append(f"- {judge} agrees with people: {m:.2f} ({lo:.2f}-{hi:.2f}).")
    return "\n".join(out) + "\n"
