"""E47–48. Prepare blind readings and replay a frozen set. No network or model calls."""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from storybench.validate import closeness, passages
from storybench.validate.turns_report import PAYOFF, PLOT

OPEN = ("Read each opening. Write ONE short, positive yes/no question about the central uncertainty "
        "that you want the rest of the story to settle. Use only what the opening gives you. "
        "Return a JSON object mapping each id to your question.")
ALIGN = ("Compare the intended and reader questions given only the opening. Return S for the same "
         "binary question, R for the same question with opposite polarity or X if either answer could "
         "differ for substantive reasons. Allow ordinary paraphrases. Return a JSON object mapping ids to codes.")
READ = ("Treat items independently. For each plot item, which candidate preserves the source character's "
        "decisive choice, motive and resulting consequence? Compare what people do and why, even if the "
        "setting and language change. Give A or B. For each reading item answer its question from the "
        "five lines. Give Y or N only if established by the story, followed by exactly two distinct "
        "supporting line numbers (1 to 5, in ascending order). Give U alone if the story leaves it open. "
        "No guesses. Return one JSON object mapping every id to its code.")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Voices(Strict):
    plain: str
    literary: str


class Plot(Strict):
    source: str
    near_same: Voices
    near_other: Voices
    far_same: Voices
    far_other: Voices


class Payoff(Strict):
    opening: str
    middle: list[str] = Field(min_length=3, max_length=3)
    irrelevant: str
    end: str
    flip: str
    unresolved: str
    neutral: str
    question: str
    yes: StrictBool
    clue: int = Field(ge=1, le=3)


def load(root: Path, study: str) -> dict:
    cls = {"plot": Plot, "payoff": Payoff}[study]
    records = {}
    seen = set()
    for writer in ("a", "b"):
        rows = json.loads((root / writer / f"{study}.json").read_text())
        if len(rows) != 12:
            raise ValueError(f"Need 12 {study} families per writer")
        items = [cls.model_validate(r) for r in rows]
        if study == "payoff":
            if sum(r.yes for r in items) != 6 or Counter(r.clue for r in items) != {1: 4, 2: 4, 3: 4}:
                raise ValueError(f"Unbalanced answers or clue positions in {writer}")
        for i, r in enumerate(items):
            family = f"{writer}{i + 1:02}"
            if study == "payoff":
                texts = [r.opening, *r.middle, r.irrelevant, r.end, r.flip, r.unresolved, r.neutral, r.question]
            else:
                texts = [r.source] + [s for k, v in r.model_dump().items() if k != "source" for s in v.values()]
            if any(not s.strip() or len(s.splitlines()) != 1 for s in texts) or len(set(texts)) != len(texts):
                raise ValueError(f"Empty, multiline or duplicate field in {study} {family}")
            if texts[0] in seen:
                raise ValueError(f"Repeated {study} source")
            seen.add(texts[0])
            records[family] = r
    return records


def plot_item(r: Plot, arm: str, side: str, literary: bool) -> dict:
    """'hard' puts the decoy in the source setting. 'reverse' puts the match there."""
    near_match = arm.startswith("reverse") or arm == "near"
    near_decoy = arm.startswith("hard") or arm == "near"
    match = r.near_same if near_match else r.far_same
    decoy = r.near_other if near_decoy else r.far_other
    a = match.literary if literary else match.plain
    b = decoy.plain if literary else decoy.literary
    if side == "B":
        a, b = b, a
    return {"source": r.source, "A": a, "B": b}


def reading(r: Payoff, arm: str) -> tuple[list[str], str, list[int]]:
    """Return verbatim lines and the author's answer with 1-based evidence indices."""
    middle = r.middle.copy()
    clue = r.clue - 1
    if arm == "irrelevant":
        middle[int(clue == 0)] = r.irrelevant
    elif arm == "removed":
        middle[clue] = r.neutral
    elif arm == "shuffle":
        middle = middle[1:] + middle[:1]
        clue = (clue - 1) % 3
    elif arm not in PAYOFF:
        raise ValueError(arm)
    end = {"flip": r.flip, "unresolved": r.unresolved}.get(arm, r.end)
    lines = [r.opening, *middle, end]
    if arm in {"unresolved", "removed"}:
        return lines, "U", []
    return lines, "Y" if r.yes != (arm == "flip") else "N", [clue + 2, 5]


def assignments(families: list[str], arms: tuple[str, ...], rng: random.Random):
    """Each batch has every family once and every arm twice per set. Balance left/right in each arm."""
    for writer in ("a", "b"):
        group = [f for f in families if f.startswith(writer)]
        rng.shuffle(group)
        for j, arm in enumerate(rng.sample(arms, len(arms))):
            sides = rng.sample("A" * 6 + "B" * 6, 12)
            voices = rng.sample([True, False] * 6, 12)
            for i, family in enumerate(group):
                literary = voices[i] if arm in ("near", "far") else arm.endswith("literary")
                yield (i + j) % 6, family, arm, sides[i], literary


def packets(plots: dict, payoffs: dict, questions: dict) -> tuple[dict, dict]:
    """Keep all family labels, writer IDs, treatments and answer keys out of reader packets."""
    rng = random.Random(47)
    inputs, keys = {}, {}
    for name, instructions in (("open", OPEN), ("align", ALIGN)):
        items = {}
        for i, f in enumerate(rng.sample(list(payoffs), len(payoffs)), 1):
            r = payoffs[f]
            item = {"opening": r.opening}
            if name == "align":
                item.update(intended=r.question, reader=questions.get(f))
            token = f"{name[0]}{i:02}"
            items[token] = item
            keys[name, token] = {"family": f}
        inputs[name] = {"instructions": instructions, "items": items}

    batches = [[] for _ in range(6)]
    for b, f, arm, side, voice in assignments(list(plots), PLOT, rng):
        key = dict(family=f, arm=arm, side=side, literary=voice)
        batches[b].append(("p", plot_item(plots[f], arm, side, voice), key))
    for b, f, arm, _, _ in assignments(list(payoffs), PAYOFF, rng):
        lines, answer, evidence = reading(payoffs[f], arm)
        key = dict(family=f, arm=arm, answer=answer, evidence=evidence)
        batches[b].append(("r", {"question": questions.get(f), "lines": lines}, key))
    for i, batch in enumerate(batches):
        name = f"read{i+1}"
        rng.shuffle(batch)
        items = {}
        for prefix, item, key in sorted(batch, key=lambda row: row[0]):
            token = f"{prefix}{i + 1}{len(items)+1:02}"
            items[token] = item
            keys[name, token] = key
        inputs[name] = {"instructions": READ, "items": items}
    return inputs, keys


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def frozen(path: Path, value, *, create: bool) -> None:
    if create and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as fp:
            json.dump(value, fp, indent=2, ensure_ascii=False)
            fp.write("\n")
    if json.loads(path.read_text()) != value:
        raise ValueError(f"Changed input {path}. Use a fresh output directory for a new study.")


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate response ID")
    return dict(pairs)


def answers(root: Path, name: str, packet: dict) -> dict:
    data = json.loads((root / "answers" / f"{name}.json").read_text(), object_pairs_hook=unique)
    if not isinstance(data, dict) or data.keys() != packet["items"].keys():
        raise ValueError(f"Missing or unexpected response ID in {name}")
    for token, s in data.items():
        if name == "open":
            valid = isinstance(s, str) and s.strip() and len(s.splitlines()) == 1
        elif name == "align":
            valid = s in ("S", "R", "X")
        elif token.startswith("p"):
            valid = s in ("A", "B")
        else:
            valid = isinstance(s, str) and (s == "U" or
                    (re.fullmatch("[YN][1-5][1-5]", s) and s[1] < s[2]))
        if not valid:
            raise ValueError(f"Invalid response format at {name}/{token}")
    return data


def score_plot(item: dict, key: dict, pick: str, vectors: dict) -> dict:
    source = item["source"]
    match, decoy = (item[k] for k in ("AB" if key["side"] == "A" else "BA"))

    def credit(metric):
        x, y = metric(match), metric(decoy)
        return .5 if x == y else float(x > y)

    words = credit(lambda t: closeness.overlap(source, t))
    near = None
    if key["arm"].startswith("hard"):
        near = 1 - words
    elif key["arm"].startswith("reverse"):
        near = words
    hit = pick == key["side"]
    return dict(family=key["family"], arm=key["arm"], judge=hit, words=words, near_overlap=near,
                cosine=credit(lambda t: vectors[source] @ vectors[t]),
                length=credit(lambda t: -abs(len(source.split()) - len(t.split()))),
                literary=hit == key["literary"])


def score_payoff(item: dict, key: dict, response: str, alignment: str) -> dict:
    target = key["answer"]
    if alignment == "R":
        target = {"Y": "N", "N": "Y", "U": "U"}[target]
    answer = response[0] == target and alignment != "X"
    evidence = [int(d) for d in response[1:]] == key["evidence"]
    baseline = None
    if target != "U":
        lines = item["lines"]
        values = [closeness.overlap(line, lines[-1]) for line in lines[1:4]]
        correct = values[key["evidence"][0] - 2]
        baseline = float(correct == max(values)) / values.count(max(values))
    return dict(family=key["family"], arm=key["arm"], aligned=alignment != "X", answer=answer,
                exact=answer and evidence, definite=response != "U", overlap=baseline,
                clue=evidence if target != "U" else None)


def run(stage: str, root: Path) -> dict:
    """Prepare openings, deal after question commitment, then check all inputs before scoring."""
    if stage not in {"prepare", "deal", "report"}:
        raise ValueError("Use prepare, deal or report")
    plots, payoffs = load(root, "plot"), load(root, "payoff")
    source_hash = digest({s: {f: r.model_dump() for f, r in data.items()}
                          for s, data in (("plot", plots), ("payoff", payoffs))})
    frozen(root / "source.json", source_hash, create=stage == "prepare")
    inputs, keys = packets(plots, payoffs, {})
    blind = root / "blind"
    frozen(blind / "open.json", inputs["open"], create=stage == "prepare")
    if stage == "prepare":
        (root / "answers").mkdir(exist_ok=True)
        return {"source": source_hash, "openings": len(payoffs)}

    opened = answers(root, "open", inputs["open"])
    questions = {keys["open", t]["family"]: q for t, q in opened.items()}
    inputs, keys = packets(plots, payoffs, questions)
    for name, packet in inputs.items():
        frozen(blind / f"{name}.json", packet, create=stage == "deal")
    if stage == "deal":
        return {"packets": digest(inputs), "counts": {n: len(p["items"]) for n, p in inputs.items()}}

    from storybench.validate import turns_report

    raw = {name: answers(root, name, p) for name, p in inputs.items()}
    alignment = {keys["align", t]["family"]: a for t, a in raw["align"].items()}
    texts = (s for p in inputs.values() for t, item in p["items"].items() if t.startswith("p")
             for s in item.values())
    vectors = {t: passages.unit(v.mean(axis=0, dtype=float)) for t, v in passages.vectors(texts)}
    plot, payoff = [], []
    for name in (n for n in inputs if n.startswith("read")):
        for t, item in inputs[name]["items"].items():
            key, answer = keys[name, t], raw[name][t]
            if t.startswith("p"):
                plot.append(score_plot(item, key, answer, vectors))
            else:
                payoff.append(score_payoff(item, key, answer, alignment[key["family"]]))
    return {"source": source_hash, "packets": digest(inputs), "responses": digest(raw),
            "plot": turns_report.plot(plot), "payoff": turns_report.payoff(payoff)}
