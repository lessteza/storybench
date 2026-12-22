"""Draw the paper's figures from results.yaml. Run through build.py."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, DIM, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
                     "font.size": 8.5, "text.color": INK, "axes.edgecolor": BASE, "axes.labelcolor": DIM,
                     "xtick.color": DIM, "ytick.color": INK, "axes.linewidth": 0.8, "svg.fonttype": "path"})


def _axes(w, h, n=1, **kw):
    fig, ax = plt.subplots(1, n, figsize=(w, h), **kw)
    for a in ([ax] if n == 1 else ax):
        a.spines[["top", "right", "left"]].set_visible(False)
        a.tick_params(length=0)
        a.grid(axis="x", color=GRID, linewidth=0.7)
        a.set_axisbelow(True)
    return fig, ax


def _ref(ax, x, label):
    ax.axvline(x, color=DIM, linewidth=1.1, linestyle=(0, (5, 3)), zorder=1)
    ax.annotate(label, (x, 1.0), xycoords=("data", "axes fraction"), xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", color=DIM, fontsize=7.5)


def _dots(ax, rows, y, color, label=None):
    """rows: (mean, lo, hi) or None, one per y position."""
    pts = [(v, p) for v, p in zip(rows, y) if v]
    for (m, lo, hi), p in pts:
        ax.plot([lo, hi], [p, p], color=color, linewidth=1.8, solid_capstyle="round", zorder=2)
    ax.scatter([v[0] for v, _ in pts], [p for _, p in pts], s=46, color=color, edgecolor="white", linewidth=1.3,
               zorder=3, label=label)


def judges(r, out):
    rows = r["fresh_litbench"]["methods"]
    names = ["Our prompt v1", "Our prompt v2", "Generic: “which is better?”"]
    fig, ax = _axes(5.6, 1.55)
    y = [2, 1, 0]
    vals = [rows[k] for k in ("v1", "v2", "generic")]
    _dots(ax, vals, y, BLUE)
    for v, p in zip(vals, y):
        ax.annotate(f"{v[0]:.2f}", (v[2], p), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_yticks(y, names)
    ax.set_ylim(-0.6, 2.6)
    ax.set_xlim(0.45, 0.92)
    _ref(ax, 0.5, "chance 0.50")
    ax.set_xlabel("Agreement with human preference")
    fig.savefig(out / "judges.svg", bbox_inches="tight")


def sabotage(r, out):
    d = r["sabotage"]["methods"]
    kinds = [("shuffle", "Paragraphs shuffled"), ("swap", "Ending from another story"), ("cut", "Ending removed")]
    fig, ax = _axes(5.6, 1.9)
    y = [2, 1, 0]
    _dots(ax, [d["v1"][k] for k, _ in kinds], [v + 0.15 for v in y], BLUE, "Prompt v1")
    _dots(ax, [d["v2"][k] for k, _ in kinds], [v - 0.15 for v in y], ORANGE, "Prompt v2")
    ax.set_yticks(y, [n for _, n in kinds])
    ax.set_ylim(-0.6, 2.6)
    ax.set_xlim(0.45, 1.02)
    _ref(ax, 0.5, "chance 0.50")
    _ref(ax, 0.9, "predicted 0.90")
    ax.set_xlabel("How often the intact story wins")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.27), ncols=2, labelcolor=DIM)
    fig.savefig(out / "sabotage.svg", bbox_inches="tight")


def style_swap(r, out):
    d = r["style_swap"]["writers"]
    fig, ax = _axes(5.6, 2.2)
    y = list(range(len(d)))[::-1]
    for (name, a, b), p in zip(d, y):
        ax.plot([a, b], [p, p], color=BASE, linewidth=1.8, zorder=2)
    ax.scatter([v[1] for v in d], [p + 0.12 for p in y], s=46, color=BLUE, edgecolor="white", linewidth=1.3, zorder=3, label="Original prose")
    ax.scatter([v[2] for v in d], [p - 0.12 for p in y], s=46, color=ORANGE, edgecolor="white", linewidth=1.3, zorder=3, label="Same stories in plain prose")
    ax.set_yticks(y, [v[0] for v in d])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Win rate against the other writers")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=2, labelcolor=DIM)
    fig.savefig(out / "style_swap.svg", bbox_inches="tight")


def controls(r, out):
    d = r["reader_controls"]["rows"]
    fig, axes = _axes(6.4, 1.75, 2, sharey=True)
    y = [2, 1, 0]
    for ax, key, title in zip(axes, ("raw", "verified"), ("Reader's own rating", "After verification")):
        vals = [row[key] for row in d]
        ax.barh(y, vals, height=0.42, color=BLUE)
        for v, p in zip(vals, y):
            ax.annotate(f"{v:.2f}", (v, p), xytext=(4, 0), textcoords="offset points", va="center")
        ax.set_yticks(y, [row["name"] for row in d])
        ax.set_xlim(0, 4)
        ax.set_title(title, fontsize=8.5, loc="left", color=INK)
        ax.axvline(0, color=BASE, linewidth=1)
    fig.supxlabel("Mean reinterpretation score (0–5)", fontsize=8.5, color=DIM, y=0.04)
    fig.tight_layout(w_pad=2)
    fig.savefig(out / "controls.svg", bbox_inches="tight")


def plotholes(r, out):
    d = r["plotholes"]
    rows = [("Told one has a contradiction", d["direct"]), ("Our prompt v2", d["v2"]),
            ("Generic: “which is better?”", d["generic"])]
    fig, ax = _axes(5.6, 1.55)
    y = [2, 1, 0]
    _dots(ax, [v for _, v in rows], y, BLUE)
    for (_, v), p in zip(rows, y):
        ax.annotate(f"{v[0]:.2f}", (v[2], p), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_yticks(y, [n for n, _ in rows])
    ax.set_ylim(-0.6, 2.6)
    ax.set_xlim(0.2, 1.02)
    _ref(ax, 0.5, "chance 0.50")
    ax.set_xlabel("How often the copy without the plot hole is chosen")
    fig.savefig(out / "plotholes.svg", bbox_inches="tight")


def draw(results: dict, out: Path) -> None:
    out.mkdir(exist_ok=True)
    for f in (judges, sabotage, plotholes, style_swap, controls):
        f(results, out)
        plt.close("all")
