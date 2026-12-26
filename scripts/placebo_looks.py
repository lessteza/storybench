"""Free look after E38 A (exploration): is anything left of the originality score once the placebo is taken off?"""

import numpy as np

from storybench.config import DATA
from storybench.runs import read_jsonl
from storybench.validate import current as c, table as t

if __name__ == "__main__":
    out = DATA / "validation" / "current"
    w = t.own_strengths(out, "claude-sonnet-5.5-cli")
    rows = [r for r in read_jsonl(out / "table_placebo.jsonl") if r["verdict"] and r["real"]]
    items = {k: [(r[s], r["brief"], f(r, s.upper())) for r in rows for s in "ab"] for k, f in (
        ("real", lambda r, s: float(r["real"] == s)), ("placebo", lambda r, s: float(r["verdict"] == s)), ("real minus placebo", lambda r, s: float(r["real"] == s) - float(r["verdict"] == s)))}
    m = {k: t.means(v) for k, v in items.items()}
    names = sorted(w, key=w.get, reverse=True)
    for k, v in items.items():
        print(f"{k}: reliability {t.reliability(v):.2f}, r with strength {c.r_of([m[k][n] for n in names], [w[n] for n in names]):+.2f}")
    print(f"same answer with real and placebo reference: {np.mean([r['real'] == r['verdict'] for r in rows]):.2f}; picks A: real {np.mean([r['real'] == 'A' for r in rows]):.2f}, placebo {np.mean([r['verdict'] == 'A' for r in rows]):.2f}")
    for n in names:
        print(f"  {n}: real {m['real'][n]:.2f}, placebo {m['placebo'][n]:.2f}, difference {m['real minus placebo'][n]:+.2f}")
