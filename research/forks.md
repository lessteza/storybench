# Shared openings and conflicting endings · E56G–62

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
deliberately excluded from Git. Keep all six new directories under
`data/validation/` named `third_reader`, `forks`, `accounts`, `clues`,
`questions` and `read_on`. Also keep the [E56 inputs](routes.md) and both LitBench files.
Each command below fails on a missing packet or a changed request. None sends
a model request. Results are written once and compared on replay.

```bash
.venv/bin/python -m storybench.validate.third_reader primary
.venv/bin/python -m storybench.validate.forks partial
.venv/bin/python -m storybench.validate.accounts report
.venv/bin/python -m storybench.validate.clues report
.venv/bin/python -m storybench.validate.questions report
.venv/bin/python -m storybench.validate.read_on report
```

[Coverage amendment](coverage-2026-12-27.md) precedes E57–58 reading. The
first two commands preserve the exact coverage of this interim report. A
missing third reader or missing reverse pass leaves the original joint
verdict unset. A later full report uses separate result files. E61 predictions
are checked against `before.json`. Only a report with frozen choices opens
the upvote columns. The packet digests and published numbers allow a private
recount. Fresh sampling from a model can produce different answers.

## What ran

[Results](results-2026-12-27e.md) and plans
[E56G–58](plan-2026-12-27h.md), [E59](plan-2026-12-27i.md),
[E60](plan-2026-12-27j.md), [E61](plan-2026-12-27k.md), [E62](plan-2026-12-27l.md).
The command names below refer to modules under `storybench.validate`.
Live phases send story text through signed-in subscription clients. The
ordinary CLI packet cache and the optional Google helper use separate formats.

| Study | Live phases in order | Saved result |
|---|---|---|
| E56G | `third_reader pilot`, `third_reader read` paused after the first order | `third_reader/primary.json` |
| E57–58 | `forks_writer opus`, `forks_writer hydrogen`, `forks checks`, `forks choices`, `forks judge` | `forks/partial.json` |
| E59 | `accounts read` | `accounts/results.json` |
| E60 | `clues read` | `clues/results.json` |
| E61 | `questions predict`, `questions read` | `questions/results.json` |
| E62 | `read_on read` | `read_on/results.json` |

Across these new studies, 96 scored packets used Opus 5.5 and 88 used
GPT-6.2 Sol at medium effort. Two incomplete Opus packets triggered one
automatic replacement each. All other accepted subscription CLI packets
matched the first responses. Eight Google packets used Helium High and four
used Hydrogen High through the optional local ask-gemini helper. No paid
API keys are needed. The dependent studies replay the saved Google writing
without that helper installed.

For the missing parts, `third_reader read` resumes with eight reverse
packets. `forks helium57` and `forks helium58` would request six and eight
packets. Check quota before live use. Run `third_reader report` and
`forks report` only with those complete. The full reports are distinct
from the interim files. Future providers or effort settings need a separate
study. The existing digests pin each input and model.

| Frozen material | SHA-256 digest |
|---|---|
| E56G primary manifest | `fd9c064c7c1e68edbc813f343b4a8f232991383724eb6fff2dc260b2e9574535` |
| E57–58 interim manifest | `ea4b9c86e7a6899a3efcf3b1f51d8f6d3241cac58d1e388211126a60cdb17343` |
| E59 manifest | `8ca5720259bafeb83bfc87a1198766c04ade6c475336e728e2252885dea4a731` |
| E60 manifest | `ea8f7fc32e611ca05a8161a4355fd15ca8817d6095b43155d22cc6b5454e6bc3` |
| E61 choices | `f8505035ef5f05f1bcd30fab8bf1841cf31014ab562438b32ad57747d0c657f5` |
| E61 manifest | `d16d6b34be0c36aede13ed00269cf55cdcbd4e8d670b43132d9ce63cb9d7054f` |
| E62 new sample | `0f11c918c3e8fcb4f095d16462624abdd38dabc8bdfde93bc4d95706b5b06164` |
| E62 choices | `cd332f44d5d15568273343520461dd4f249f05a35560c8cb30b6ea130ce262c0` |
| E62 manifest | `83013d4a8c540e7863dc6127afdb83f8cfd747ded50674838289c8c23965063e` |
