"""E16 (research/plan-2026-12-23b.md): the 2019 embedding measure of cognitive interest, M, on people's choices.

After Behrooz, Robertson and Jhala (AIIDE 2019). No model calls: BERT-large runs locally with numpy only.

    pip install numpy safetensors tokenizers pyarrow
    python scripts/embedding_interest.py check BERT_DIR             # fill-in-the-blank test and the published example
    python scripts/embedding_interest.py embed BERT_DIR FROM TO     # stories of near-equal-length LitBench pairs
    python scripts/embedding_interest.py score

STATUS: does not yet reproduce the published example (see the plan), so `embed` and `score` have not been run on human data.

BERT_DIR holds model.safetensors and tokenizer.json from huggingface.co/google-bert/bert-large-uncased.
"""

import pickle
import random
import re
import sys
from pathlib import Path

import numpy as np

LAYERS, HEADS, SIZE = 24, 16, 1024
WINDOW = 510
STOP = set("""a about above after again against all am an and any are as at be because been before being below between both but
by can could did do does doing down during each few for from further had has have having he her here hers herself him himself his
how i if in into is it its itself just me more most my myself no nor not now of off on once only or other our ours ourselves out
over own same she should so some such than that the their theirs them themselves then there these they this those through to too
under until up very was we were what when where which while who whom why will with would you your yours yourself s t d ll re ve m
don didn doesn isn wasn couldn wouldn""".split())
EXAMPLE = ["Sam and Judy went out for dinner at their favorite restaurant.",
           "While driving to the restaurant, Judy's favorite song played on the radio.",
           "Sam found a parking space at the very front of the restaurant.",
           "Sam and Judy were seated immediately and ordered their favorite food to the waiter.",
           "He looked distracted and tired but was polite while taking their order.",
           "Sam's favorite song played on the radio while they waited for their food.",
           "When the waiter returned with their food it was all wrong!",
           "The waiter apologized and returned a few minutes later with the correct order.",
           "Sam and Judy enjoyed their meal.",
           "They paid their tab, left a tip for the waiter, and drove back home."]


class Bert:
    def __init__(self, folder: str) -> None:
        from safetensors.numpy import load_file
        from tokenizers import Tokenizer
        w = load_file(str(Path(folder) / "model.safetensors"))
        self.w = {k.replace("gamma", "weight").replace("beta", "bias"): v.astype("f4") for k, v in w.items()}
        self.tok = Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
        self.tok.no_truncation()
        self.tok.no_padding()

    def norm(self, x, name):
        x = x - x.mean(-1, keepdims=True)
        x /= np.sqrt((x * x).mean(-1, keepdims=True) + 1e-12)
        return x * self.w[name + ".weight"] + self.w[name + ".bias"]

    def lin(self, x, name):
        return x @ self.w[name + ".weight"].T + self.w[name + ".bias"]

    def run(self, ids: list[int]) -> np.ndarray:
        n = len(ids)
        e = "bert.embeddings."
        x = self.w[e + "word_embeddings.weight"][ids] + self.w[e + "position_embeddings.weight"][:n]
        x = self.norm(x + self.w[e + "token_type_embeddings.weight"][0], e + "LayerNorm")
        split = lambda t: t.reshape(n, HEADS, -1).transpose(1, 0, 2)  # noqa: E731
        for i in range(LAYERS):
            p = f"bert.encoder.layer.{i}."
            q, k, v = (split(self.lin(x, f"{p}attention.self.{m}")) for m in ("query", "key", "value"))
            a = q @ k.transpose(0, 2, 1) / np.sqrt(SIZE // HEADS)
            a = np.exp(a - a.max(-1, keepdims=True))
            a /= a.sum(-1, keepdims=True)
            x = self.norm(x + self.lin((a @ v).transpose(1, 0, 2).reshape(n, SIZE), p + "attention.output.dense"),
                          p + "attention.output.LayerNorm")
            x = self.norm(x + self.lin(gelu(self.lin(x, p + "intermediate.dense")), p + "output.dense"), p + "output.LayerNorm")
        return x

    def fill(self, text: str) -> str:
        enc = self.tok.encode(text)
        x = self.run(enc.ids)[enc.tokens.index("[MASK]")]
        x = self.norm(gelu(self.lin(x, "cls.predictions.transform.dense")), "cls.predictions.transform.LayerNorm")
        scores = self.w["bert.embeddings.word_embeddings.weight"] @ x + self.w["cls.predictions.bias"]
        return self.tok.id_to_token(int(scores.argmax()))


def gelu(x):
    from math import sqrt
    # exact form through a table-free erf (Abramowitz and Stegun 7.1.26, error below 2e-7)
    z = np.abs(x) / sqrt(2)
    t = 1 / (1 + 0.3275911 * z)
    erf = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-z * z)
    return (0.5 * x * (1 + np.sign(x) * erf)).astype("f4")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])[\"')\]]*\s+", text.strip()) if re.search(r"\w", s)]


def words(bert: Bert, sents: list[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Vector, sentence number and text of every content word, each read in context."""
    pieces, owner = [], []  # word pieces, and which kept word they belong to
    kept: list[tuple[int, str]] = []
    for si, s in enumerate(sents):
        for wi, m in enumerate(re.finditer(r"[A-Za-z]+(?:'[a-z]+)?|\S", s)):
            word = m[0]
            base = word.lower().split("'")[0]
            name = wi > 0 and word[0].isupper() and word != "I"
            keep = word[0].isalpha() and base not in STOP and len(base) > 1 and not name
            ids = bert.tok.encode(word, add_special_tokens=False).ids
            if keep:
                kept.append((si, word))
            pieces += ids
            owner += [len(kept) - 1 if keep else -1] * len(ids)
    total, count = np.zeros((len(kept), SIZE), "f8"), np.zeros(len(kept))
    for i in range(0, len(pieces), WINDOW):
        x = bert.run([101, *pieces[i:i + WINDOW], 102])[1:-1]
        for v, o in zip(x, owner[i:i + WINDOW]):
            if o >= 0:
                total[o] += v
                count[o] += 1
    return (total / count[:, None]).astype("f4"), np.array([k[0] for k in kept]), [k[1] for k in kept]


def cos(a, b):
    return (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-9)


def measure(vec: np.ndarray, sent: np.ndarray) -> tuple[float, np.ndarray]:
    """M and the outlier words. Words are in reading order."""
    start = int(np.argmax(sent > sent[0])) if (sent > sent[0]).any() else len(sent)
    if len(sent) - start < 5:
        return 0.0, np.array([], int)
    before = np.cumsum(vec, 0)[start - 1:-1] / np.arange(start, len(vec))[:, None]
    sim = cos(before, vec[start:])
    z = (sim - sim.mean()) / (sim.std() + 1e-9)
    for t in np.arange(1.5, 4.01, 0.05):
        out = np.flatnonzero(z < -t) + start
        if len(set(sent[out])) == 2:
            break
    else:
        return 0.0, np.array([], int)
    a = 1 - cos(vec.mean(0), vec[out].mean(0))
    b = np.mean([cos(vec[i], vec[[j for j in out if j != i]].mean(0)) for i in out])
    return float((a + abs(b)) / 3), out


def near_pairs() -> list[dict]:
    from storybench.validate.litbench import load_pairs
    size = lambda s: len(s.split())  # noqa: E731
    return [p for p in load_pairs(10**6) if abs(size(p["chosen_story"]) - size(p["rejected_story"])) /
            max(size(p["chosen_story"]), size(p["rejected_story"])) < 0.2]


def folder() -> Path:
    from storybench.config import DATA
    (DATA / "validation" / "e16").mkdir(parents=True, exist_ok=True)
    return DATA / "validation" / "e16"


def check(bert_dir: str) -> None:
    b = Bert(bert_dir)
    print("France:", b.fill("The capital of France is [MASK]."), "| lock:", b.fill("She opened the door with a [MASK]."))
    for name, s in (("published example", EXAMPLE), ("without hint and twist", [x for i, x in enumerate(EXAMPLE) if i not in (4, 6, 7)])):
        vec, sent, text = words(b, s)
        m, out = measure(vec, sent)
        print(f"{name}: M {m:.2f}, outliers {[text[i] for i in out]}")


def embed(bert_dir: str, lo: str, hi: str) -> None:
    b, out = Bert(bert_dir), folder()
    for i, p in enumerate(near_pairs()[int(lo):int(hi)], int(lo)):
        path = out / f"{i}.pkl"
        if not path.exists():
            path.write_bytes(pickle.dumps([words(b, sentences(p[k]))[:2] for k in ("chosen_story", "rejected_story")]))


def score() -> None:
    from storybench.metrics.stats import mean_ci
    rng, pick, mixed, found, found_mixed = random.Random(0), [], [], [], []
    files = sorted(folder().glob("*.pkl"), key=lambda p: int(p.stem))
    for f in files:
        ms = []
        for vec, sent in pickle.loads(f.read_bytes()):
            m = measure(vec, sent)[0]
            order = sorted(set(sent))
            rng.shuffle(order)
            idx = np.concatenate([np.flatnonzero(sent == s) for s in order])
            new = np.concatenate([np.full((sent == s).sum(), k) for k, s in enumerate(order)])
            k = measure(vec[idx], new)[0]
            mixed.append(1.0 if k > m else 0.5 if k == m else 0.0)
            found.append(m > 0)
            found_mixed.append(k > 0)
            ms.append(m)
        pick.append(1.0 if ms[0] > ms[1] else 0.5 if ms[0] == ms[1] else 0.0)
    show = lambda x: "{:.3f} ({:.3f}-{:.3f})".format(*mean_ci([float(v) for v in x], n=2000))  # noqa: E731
    print(f"pairs {len(files)}\nupvoted story has higher M {show(pick)}\nshuffled copy has higher M {show(mixed)}")
    print(f"M above 0: stories {show(found)}, shuffled {show(found_mixed)}")


if __name__ == "__main__":
    {"check": check, "embed": embed, "score": score}[sys.argv[1]](*sys.argv[2:])
