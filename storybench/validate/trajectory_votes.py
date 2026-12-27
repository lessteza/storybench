"""E53. Select by timing, length and anonymous content before opening the vote columns."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from storybench.validate.litbench import LITBENCH
from storybench.validate.turns import digest

TRAIN = LITBENCH.with_name("train.parquet")
HASHES = {
    LITBENCH: "268c41b4d3458be6e09827cadffb409ebd43adb2f4d1e7f900b88b7f855d1332",
    TRAIN: "b654e9bc8670dd021301490fd5fefd1fdcfb059860c9d37a931a62653687a1bd",
}
SIDES = ("chosen", "rejected")


def norm(s):
    return " ".join(s.casefold().split())


def order(value):
    return digest(["trajectory/53", value])


def segments(text: str) -> list[str]:
    """Five nearly equal word counts. Prefer punctuation or paragraph boundaries."""
    words = list(re.finditer(r"\S+", text))
    n = len(words)
    if n < 5:
        raise ValueError("Too short for five beats")
    cuts = [0]
    for i in range(1, 5):
        target = round(i * n / 5)
        choices = [k for k in range(cuts[-1] + 1, n - (5 - i) + 1)
                   if abs(k - target) <= n / 12 and
                   (re.search(r"""[.!?]["'”’)]*$""", words[k-1].group())
                    or "\n" in text[words[k-1].end():words[k].start()])]
        cuts.append(min(choices, key=lambda k: abs(k-target)) if choices else target)
    offsets = [words[k].start() for k in cuts] + [len(text)]
    return [text[a:b].strip() for a, b in zip(offsets, offsets[1:])]


def select(rows, excluded, n=64):
    blocked = {norm(r["prompt"]) for r in excluded}
    seen = {norm(r[s + "_story"]) for r in excluded for s in SIDES}
    pool = defaultdict(dict)
    candidates = defaultdict(dict)
    for idx, r in enumerate(rows):
        prompt = norm(r["prompt"])
        if not prompt or prompt in blocked:
            continue
        pair = []
        for s in SIDES:
            text = r[s + "_story"].strip()
            key = norm(text)
            if key in seen or not 170 <= len(text.split()) <= 450:
                continue
            pool[prompt][key] = min(text, pool[prompt].get(key, text))
            pair.append((key, r[s + "_timestamp"]))
        if len(pair) != 2 or pair[0][0] == pair[1][0]:
            continue
        (a, ta), (b, tb) = sorted(pair)
        m, k = sorted((len(a.split()), len(b.split())))
        if k <= 1.25 * m and abs((ta-tb).total_seconds()) <= 900:
            candidates[prompt].setdefault((a, b), idx)
    output = {}
    for prompt in sorted(candidates, key=order):
        peers = pool[prompt].keys() - seen
        if len(peers) < 4:
            continue
        for pair in sorted(candidates[prompt], key=order):
            if not peers.issuperset(pair):
                continue
            a, b = sorted(pair, key=order)
            c, d = sorted(peers - set(pair), key=order)[:2]
            texts = {s: pool[prompt][key] for s, key in zip("abcd", (a, b, c, d))}
            output[len(output)] = {"texts": texts, "row": candidates[prompt][pair]}
            seen.update((a, b, c, d))
            break
        if len(output) == n:
            return output
    raise ValueError(f"Only {len(output)} eligible prompts")


def sample():
    import pyarrow.parquet as pq

    for path, expected in HASHES.items():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected data at {path}")
    cols = ["prompt", "chosen_story", "rejected_story"]
    excluded = pq.read_table(LITBENCH, columns=cols).to_pylist()
    rows = pq.read_table(TRAIN, columns=cols + [s + "_timestamp" for s in SIDES]).to_pylist()
    return select(rows, excluded)


def outcomes(panel):
    """Called only after all anonymous predictions have been frozen."""
    import pyarrow.parquet as pq

    cols = [s + "_" + key for key in ("story", "timestamp", "upvotes") for s in SIDES]
    table = pq.read_table(TRAIN, columns=cols).take([v["row"] for v in panel.values()])
    result = {}
    for family, row in zip(panel, table.to_pylist(), strict=True):
        index = {norm(row[s + "_story"]): s for s in SIDES}
        a, b = (index[norm(panel[family]["texts"][s])] for s in "ab")
        result[family] = {"votes": row[a + "_upvotes"] - row[b + "_upvotes"],
                          "earlier": (row[b + "_timestamp"] - row[a + "_timestamp"]).total_seconds()}
    return result
