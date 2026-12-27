# Shared openings and conflicting endings · E56G–61

## Locked before E61 choices

[Plan](plan-2026-12-27k.md) committed at `9ffc003`. We completed the sixteen
individual Codex packets before any E61 pairwise calls. The model saw no
pooled scores or public labels. These digests identify the exact material,
including the individual quote checks.

| SHA-256 over canonical JSON | Digest |
|---|---|
| Sample with source row IDs | `3713c5e8deed50eeab2c9ce1c823101ea23b7877ee554beffe0155a5529514b6` |
| Predictions including length | `e6cb4709af2460e47e337d653534a89cff21857bf4fd0a8c28970b5d86b8866d` |
| Independent readings | `ded5c8984da972b641ad62af61a67804fcd5fbc6665d617a5ccc70cc6ee7921f` |

## Offline replay

Use the checkout containing the local packets. The files under `data/` are
deliberately excluded from Git. Keep all five new directories under
`data/validation/` named `third_reader`, `forks`, `accounts`, `clues` and
`questions`. Also keep the [E56 inputs](routes.md) and both LitBench files.
Each command below fails on a missing packet or a changed request. None sends
a model request. Results are written once and compared on replay.

```bash
.venv/bin/python -m storybench.validate.third_reader primary
.venv/bin/python -m storybench.validate.forks partial
.venv/bin/python -m storybench.validate.accounts report
.venv/bin/python -m storybench.validate.clues report
.venv/bin/python -m storybench.validate.questions report
```

[Coverage amendment](coverage-2026-12-27.md) precedes E57–58 reading. The
first two commands preserve the exact coverage of this interim report. A
missing third reader or missing reverse pass leaves the original joint
verdict unset. A later full report uses separate result files. E61 predictions
are checked against `before.json`. Only a report with frozen choices opens
the upvote columns. The packet digests and published numbers allow a private
recount. Fresh sampling from a model can produce different answers.
