"""E67. Score within-family reversals separately from pooled preference."""

from statistics import fmean

from storybench.validate.forks_report import checked
from storybench.validate.leads_writer import MODELS
from storybench.validate.relevance import CONTEXTS, writers
from storybench.validate.third_report import agree
from storybench.validate.trajectory_report import interval, rate


def score(rows, tests, decisions):
    if decisions.keys() != MODELS.keys():
        raise ValueError("Expected both E67 readers")
    return switching(rows, tests, decisions, authors=writers(), n=32)


def switching(rows, tests, decisions, *, authors, n):
    if not decisions or set(tests) != {"power", "about"}:
        raise ValueError("Missing reader or independent check")
    ids = list(range(n))
    keys = {(*k, j) for k in CONTEXTS for j in (0, 1)}
    for values in (rows, *tests.values(), authors):
        if sorted(values) != ids:
            raise ValueError(f"Expected all {n} families")
    for reader in decisions.values():
        checked(reader, keys, n)
        if any(v not in ("px", "py", "pass") for r in reader.values() for v in r.values()):
            raise ValueError("Unknown choice")

    def length_ok(i):
        x, y = (len(rows[i][k].split()) for k in ("px", "py"))
        return 4*max(x, y) <= 5*min(x, y)

    checks = rate(tests["power"][i] == 4 and tests["about"][i] == 2 for i in ids)
    lengths = rate(length_ok(i) for i in ids)
    by_name, repeats, passes = {}, {}, {}
    for name, data in decisions.items():
        by_name[name] = {i: {k: fmean(agree(data[i][*k, j], ("px", "py")[k[0]]) for j in (0, 1))
                             for k in CONTEXTS} for i in ids}
        repeats[name] = [fmean(agree(data[i][*k, 0], data[i][*k, 1]) for k in CONTEXTS) for i in ids]
        passes[name] = sum(v == "pass" for row in data.values() for v in row.values())
    pooled = [{k: fmean(t[i][k] for t in by_name.values()) for k in CONTEXTS} for i in ids]
    per_family = [fmean(p.values()) for p in pooled]
    main = interval(per_family)
    by_reader = {k: interval(fmean(t[i].values()) for i in ids) for k, t in by_name.items()}
    by_writer = {k: interval(per_family[i] for i in ids if authors[i] == k)
                 for k in sorted(set(authors.values()))}
    positions = {label: interval((p[0, j]+p[1, j])/2 for p in pooled)
                 for j, label in enumerate(("first", "last"))}
    stable = interval(fmean(x) for x in zip(*repeats.values(), strict=True))
    strict = rate(all(z > .5 for z in p.values()) for p in pooled)
    switched = rate(all(p[j, 0]+p[j, 1] > 1 for j in (0, 1)) for p in pooled)
    x_central = [(p[0, 0]+p[0, 1])/2 for p in pooled]
    x_side = [1-(p[1, 0]+p[1, 1])/2 for p in pooled]
    passed = (checks["count"] >= .75*n and lengths["count"] >= .75*n and main["mean"] >= .65
              and main["ci90"][0] > .5 and stable["mean"] >= .75
              and all(m["mean"] >= .6 for g in (positions, by_reader) for m in g.values())
              and all(g["mean"] > .5 for g in by_writer.values()))
    return {"pass": passed, "consistent_switching": strict["count"] >= n/2, "alignment": main,
            "checks": checks, "length": lengths, "correct_checks": {k: sum(v.values()) for k, v in tests.items()},
            "readers": by_reader, "writers": by_writer, "passes": passes, "order": positions,
            "consistency": stable, "strict": strict, "pooled_reversals": switched,
            "first_character": {"central": interval(x_central), "peripheral": interval(x_side),
                                "shift": interval(a-b for a, b in zip(x_central, x_side, strict=True))}}
