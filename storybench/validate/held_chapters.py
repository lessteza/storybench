"""E71. Concurrent prediction with disjoint people and non-overlapping chapter endpoints."""

import argparse
import json

import numpy as np

from storybench.config import DATA
from storybench.validate.chapters import FIELDS, SHA256, panel
from storybench.validate.panels import direction, distribution
from storybench.validate.turns import frozen

ROOT = DATA / "validation" / "held_chapters"
MODELS = {"surprise": (2,), "excitement": (3,), "both": (2, 3),
          "with_curiosity": (2, 3, 0), "confusion": (4,)}


def folds(n=26):
    steps = np.arange(n)
    for test in np.array_split(steps, 5):
        train = steps[(steps < test[0]-1) | (steps > test[-1]+1)]
        yield train, test


def predict(x, y):
    if x.ndim != 3 or x.shape[:2] != y.shape or y.shape[1] != 26:
        raise ValueError("Expected aligned splits with 26 transitions")
    out = np.empty_like(y, dtype=float)
    for train, test in folds():
        values = x[:, train]
        mean = values.mean(axis=1, keepdims=True)
        sd = values.std(axis=1, keepdims=True)
        sd = np.where(sd > 0, sd, 1.)
        z = (values-mean)/sd
        t = y[:, train]
        intercept = t.mean(axis=1, keepdims=True)
        gram = z.transpose(0, 2, 1) @ z + .1*len(train)*np.eye(z.shape[2])
        rhs = z.transpose(0, 2, 1) @ (t-intercept)[:, :, None]
        beta = np.linalg.solve(gram, rhs)
        out[:, test] = intercept + (((x[:, test]-mean)/sd) @ beta)[:, :, 0]
    return out


def analyze(train, target):
    # target has no role in fitting or scaling.
    guesses = {k: predict(train[:, :, fields], train[:, :, 1]) for k, fields in MODELS.items()}
    guesses.update(zero=np.zeros_like(target), interest=train[:, :, 1])
    errors = {k: np.abs(v-target).mean(axis=1) for k, v in guesses.items()}
    if any(np.any(e <= 0) for k, e in errors.items() if k in ("both", "excitement", "surprise")):
        raise ValueError("Relative reduction needs nonzero comparison error")
    gains = {b: distribution(1-errors[a]/errors[b]) for a, b in
             (("both", "surprise"), ("both", "excitement"), ("with_curiosity", "both"))}
    def clears(label):
        return gains[label]["median"] >= .05 and gains[label]["range90"][0] > 0
    return {"joint_pass": clears("surprise") and clears("excitement"), "curiosity_pass": clears("both"),
            "reduction_over": gains, "models": {k: {"absolute_error": distribution(errors[k]),
            "direction": distribution(direction(v, target))} for k, v in guesses.items()}}


def report(a, draws=1000):
    if a.shape != (49, 27, len(FIELDS)):
        raise ValueError("Expected the E66 reader panel")
    rng = np.random.default_rng(0)
    order = np.array([rng.permutation(len(a)) for _ in range(draws)])
    x = np.diff(a[order[:, :24]].sum(axis=1), axis=1)/24
    y = np.diff(a[order[:, -24:], :, 1].sum(axis=1), axis=1)/24
    return {**analyze(x, y), "splits": draws, "source": SHA256}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    result = report(panel())
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))
