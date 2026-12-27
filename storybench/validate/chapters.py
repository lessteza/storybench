"""E66. Analyze an existing reader panel locally. No fiction or subject IDs in output."""

import argparse
import hashlib
import io
import json
import subprocess

import numpy as np

from storybench.config import DATA
from storybench.validate.turns import frozen

SOURCE = DATA / "external" / "hopp" / "user_engagement_data.RData"
SHA256 = "5eb9eb5df29c3d650030a782d3bd6499edbf2d63ed3dbbb9a54cfa71265bd5e2"
ROOT = DATA / "validation" / "chapters"
FIELDS = ("curious", "interesting", "surprised", "exciting", "confused")
# Only base R is needed. Export an ordered matrix of ratings without subject codes.
EXTRACT = """
data <- new.env(parent=emptyenv())
stopifnot(identical(load(commandArgs(TRUE)[1], envir=data), "data_wide"))
x <- as.data.frame(data$data_wide)
id <- match(x$subject,unique(x$subject))
stopifnot(!anyNA(id),length(unique(id))==49, all(sort(unique(x$chapter))==1:27),
          nrow(x)==1323, all(table(id,x$chapter)==1))
write.table(x[order(id,x$chapter),commandArgs(TRUE)[-1]], sep=",", row.names=FALSE, col.names=FALSE)
"""


def panel(path=SOURCE):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("E66 requires the pinned engagement file")
    result = subprocess.run(["Rscript", "--vanilla", "-e", EXTRACT, str(path), *FIELDS],
                            check=True, capture_output=True, text=True)
    a = np.loadtxt(io.StringIO(result.stdout), delimiter=",")
    if a.shape != (49*27, len(FIELDS)) or not np.isfinite(a).all() or a.min() < 0 or a.max() > 100:
        raise ValueError("Expected a complete panel with 0–100 ratings")
    return a.reshape(49, 27, len(FIELDS))


def centered(a):
    """Remove reader and chapter means from a balanced reader x time x variable array."""
    a = a - a.mean(axis=1, keepdims=True)
    return a - a.mean(axis=0, keepdims=True)


def design(a):
    # Use the same set of predictor chapters for forward, backward and concurrent comparisons.
    return np.concatenate((a[:, 1:-1], a[:, 2:, 1:2], a[:, :-2, 1:2]), axis=-1)


def statistics(x):
    z = centered(x).reshape(-1, x.shape[-1])
    cross = z.T @ z
    scales = np.sqrt(cross.diagonal())
    if not np.all(scales > 0):
        raise ValueError("No variation after reader and chapter effects")
    cor = cross / np.outer(scales, scales)

    def slope(y, *cols):
        return float(np.linalg.solve(cor[np.ix_(cols, cols)], cor[list(cols), y])[0])

    ahead = slope(5, 0, 1)
    behind = slope(6, 0, 1)
    return {"forward": ahead, "backward": behind, "direction": ahead-behind,
            "same_chapter": float(cor[0, 1]), "without_interest": float(cor[0, 5]),
            "adjusted": slope(5, 0, 1, 3, 4, 2), "surprise": slope(5, 2, 1)}


def bootstrap(a, draws=4000):
    x = design(a)
    rng = np.random.default_rng(0)
    estimates = statistics(x)
    reps = [statistics(x[rng.integers(len(x), size=len(x))]) for _ in range(draws)]
    return {k: {"estimate": v, "ci90": np.quantile([r[k] for r in reps], [.05, .95]).tolist()}
            for k, v in estimates.items()}


def splits(a, sizes=(1, 3, 6, 12, 24), draws=1000):
    if min(sizes) < 1 or max(sizes)*2 > len(a):
        raise ValueError("Panels must be positive and disjoint")
    rng = np.random.default_rng(0)
    order = np.array([rng.permutation(len(a)) for _ in range(draws)])
    out = {}
    for n in sizes:
        left = a[order[:, :n], :, :3].mean(axis=1)
        right = a[order[:, -n:], :, :3].mean(axis=1)
        left -= left.mean(axis=1, keepdims=True)
        right -= right.mean(axis=1, keepdims=True)
        denom = np.sqrt((left**2).sum(axis=1) * (right**2).sum(axis=1))
        corr = np.divide((left*right).sum(axis=1), denom, where=denom > 0,
                         out=np.full_like(denom, np.nan))
        out[str(n)] = {}
        for i, k in enumerate(FIELDS[:3]):
            valid = corr[np.isfinite(corr[:, i]), i]
            if not valid.size:
                raise ValueError("No defined correlations")
            q = np.quantile(valid, [.05, .5, .95])
            out[str(n)][k] = {"median": float(q[1]), "range90": [float(q[0]), float(q[2])],
                              "undefined": draws-len(valid)}
    return out


def report(a):
    b = bootstrap(a)
    passed = (b["forward"]["estimate"] >= .10 and b["forward"]["ci90"][0] > 0
              and b["direction"]["ci90"][0] > 0)
    return {"pass": passed, "effects": b, "panels": splits(a),
            "readers": len(a), "chapters": a.shape[1], "source": SHA256}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    result = report(panel())
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))
