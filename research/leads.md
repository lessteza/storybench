# Replaying the chapter, clue and plot studies

[Results](results-2026-12-27f.md) · [Overview](../reports/index.html) · [Prior round](forks.md)

All report phases run locally. Raw stories, judgments, participant-level
ratings and model caches stay outside Git. Use the built-in plans to
distinguish what was fixed in advance from what we learned later.
An available replay needs no subscription, API key or running model.

## Public studies

Use Python 3.12 or newer, base R with `Rscript`, and the optional
validation and sentence encoder dependencies. Fetch files once. The
`passages` option also prepares the earlier E42–46 sources. The first
narrative replay builds the missing sentence vectors on the CPU.

```bash
.venv/bin/pip install -e '.[dev,validate,passages]'
bash scripts/fetch_data.sh chapters
bash scripts/fetch_data.sh narrative
bash scripts/fetch_data.sh cliffhangers
bash scripts/fetch_data.sh passages
bash scripts/replay_leads.sh public
```

This covers E66, E70, E71, E74, E75 and E77. The script prints one status
per step and stops on a missing file or mismatch. To see the numbers run
any corresponding module directly, for example
`.venv/bin/python -m storybench.validate.panels report`. Aggregates stay
under `data/validation/<module>/results.json`. Each module writes a new
result only once and checks subsequent replays. Preserve existing results
and the encoder cache. Floating-point results can differ on another platform.

- [Hopp et al., ACL 2025](https://aclanthology.org/2025.acl-long.1364/),
  [research data](https://github.com/manuelhopp/pers_homol_data),
  [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
  The pinned file supplies 49 complete panels of 27 observations. We
  selected five numeric ratings, centered them, recomputed associations,
  split readers and held out blocks of chapters. No novel text is needed.
- [Hatzel et al., SemEval 2026 Task 4](https://aclanthology.org/2026.semeval-1.429/),
  [release and licenses](https://narrative-similarity-task.github.io/data/).
  The Wikipedia summaries are CC BY-SA 4.0. We use the CC0 option for
  labels. We compute sentence alignments and aggregate results by aspect.
  No example or annotation text is published. The code reads only the
  three text fields before the E74 prediction digest. Full labeled JSONL
  is available at source. This separation is procedural. See the
  [record before scoring](narrative-lock.md).
- [Schibler, Hahn and Green](https://doi.org/10.1080/15213269.2023.2219456),
  [open data](https://osf.io/f4kv5/). Use the two checksum-pinned CSV
  files locally. Only assigned ending, two desire ratings, their average
  and enjoyment enter the analysis. Ignore one empty record per file.
  We verified the coding separately in both original SPSS files and
  reproduced the first comparison with a rank-sum calculation in R.
  The authors reported adjusted results for the combined score. Our
  unadjusted analysis separates the two items. No redistribution of
  individual responses, demographics, free text or stimuli.

## Full local replay

On the original checkout use `bash scripts/replay_leads.sh all`. As well
as the public inputs, this needs the [TwiceTold files](https://huggingface.co/datasets/rishanthrajendhran/TwiceTold)
(CC BY-NC-SA 4.0), both [LitBench](https://huggingface.co/datasets/SAA-Lab/LitBench-Train)
files, the [E51–53](trajectory.md) and [E54](routes.md) packets, plus
`leads`, `rewrites`, `loopback`, `pivot`, `sufficiency` and `rule_swap` under `data/validation/`.
E72 and E73 compare anonymous texts using the frozen MiniLM encoder from
[the earlier studies](results-2026-12-27.md). Missing packets cause a
failure. No replay attempts to generate a replacement.

| Study | Plan commit | Module and phases used for the original data | Scoring |
|---|---|---|---|
| [E63–64](plan-2026-12-27m.md) | `8b1e761` | `leads_writer`, then `leads check63`, `check64`, `read63`, `read64` | `leads report` |
| [E65](plan-2026-12-27n.md) | `2f1605a` | `rewrites prepare`, `rewrites read` | `rewrites report` |
| [E66](plan-2026-12-27n.md) | `2f1605a` | Numeric ratings | `chapters report` |
| [E67–68](plan-2026-12-27o.md) | `2d879b0` | Incomplete, excluded from both scripts | No scores |
| [E69](plan-2026-12-27p.md) | `d826872` | `loopback pilot`, `loopback read` | `loopback report` |
| [E70](plan-2026-12-27q.md) | `d39d404` | E66 panel | `panels report` |
| [E71](plan-2026-12-27r.md) | `d9221f3` | E66 panel | `held_chapters report` |
| [E72](plan-2026-12-27s.md) | `6cbad5d` | E51, E53 and E54 texts and individual accounts | `library report` |
| [E73](plan-2026-12-27t.md) | `4fce544` | E72 ranking and a subset of judgments | `verify_library report`, then `verify_library coverage` |
| [E74](plan-2026-12-27u.md) | `264a341` | `narrative predict`, locked in `c40a45a` | `narrative report` |
| [E75](plan-2026-12-27v.md) | `ae37587` | E74 summaries and aspect marks | `thirds report` |
| [E76](plan-2026-12-27w.md) | `48a5518` | Input digest in `0658d2d`, `pivot read` | `pivot report` |
| [E77](plan-2026-12-27x.md) | `d45c392` | Two published samples, numeric ratings | `installments report` |
| [E78](plan-2026-12-27y.md) | `b5ff5c2` | Question split in `3d2f7d3`, `sufficiency read` | `sufficiency report`, then `sufficiency cues` |
| [E79](plan-2026-12-27z.md) | `0799b39` | Input digest in `993948e`, `rule_swap read` | `rule_swap report` |

Use `.venv/bin/python -m storybench.validate.` before each named module.
The later E73 coverage check keeps `results.json` intact and writes
`coverage.json`. It counts verdicts after removing each planted story.
To check the five accepted first hits, sort each row of the E72 scores
without column `3*i`, highest score first. Among accepted first hits
the candidate is the E51 independent answer on
three rows, an E51 near miss on one and an E54 changed recipient on one.

The original subscription phases send story inputs to signed-in providers.
They are **outside the replay commands**. E63–65 used Opus 5.5 and GPT-6.2
Sol at medium effort. Of 174 accepted packets, 78 came from Opus and 96
from Codex. One initial Codex writing response failed its format check and
the replacement was accepted. All checks and scored decisions used the
first response. A separate comparison against the local SQLite caches
verified every one of these packets. No paid API or new Google runs.

E69, E76, E78 and E79 use only the installed local Gemma 4 12B model via Ollama,
pinned by name and digest. The pilot is part of E69 and is never sampled
twice. Only live collection touches the loopback service. The saved
responses allow a complete replay on a computer without Ollama.
Guards reject model switches, remote tags, invalid JSON, active reasoning
and evidence of truncation. No fallback or model download is enabled.
The four runs contain 95, 28, 21 and 24 new packets respectively, with eight
judgments each. E78 also reuses nine earlier packets. Its later wording
diagnostics in `a564c10` produce `cues.json` separately from the original
questions. The fixed word lists are in `sufficiency.py`.
E79 uses the exact same two questions with new scenes. The
[night market](../reports/index.html#market) illustrates the change of
rule using a separate example. It is outside the test set.

E67 started collecting openings. One writer sometimes returned two
passages in place of names and omitted the two extra fields. We kept the
first valid saved packet, documented the compact form and verified the
names independently before preferences. There are five saved writer
packets and additional unscored attempts in the local cache. No reader
checked or chose a continuation. E68 has no judgments. Neither study is
eligible for a score. Do not mix the local reader with subscription data
to fill missing cells.

## Frozen input digests

| Canonical JSON | SHA-256 |
|---|---|
| E63 text | `9d514c8b39fd090fcbc822c26e3dffdbc263054d6e977a358d4ef055c3f73538` |
| E63 interpretation | `758d43bd4eda350c3dccb7453ad09745c8f9c872313a86addc041d009a94ce21` |
| E64 text | `cb659f0762e79fa7114cd997f41ad24061bb5c5b7923dbbd061e463d0cf2a4ee` |
| E64 interpretation | `7a7f11c8c32c8054d6fc938e8dc9bb237acaec3eebb940d27b899e8d648ea421` |
| E63–64 manifest | `9e54c0d91436fe08c550c9691deede858192dc5bd61b15d83e404fd29ed9031a` |
| E65 blocks | `10d43755b5a3b88885b8bafa27d3ed29dcdde9f7d783ff1c9dc97f0926a62cd9` |
| E65 manifest | `322f6166648334b088bfb4dc129d1b6ae4de74280dc2c47d9c532f63dc5953be` |
| E69 manifest | `48c18cea206081e41781f7f66b007fe449d828d7414d8ab26a188273827f7e9f` |
| E72 accounts and stories | `d5ff490065ae6cb4ab1c7ad51c1b6ac483b51295e4c235ccacbad3f111978d66` |
| E76 scenes | `d834a15e63ddc7b5d743010d07fd60685a0658ac01a5cec252826f7b28e91316` |
| E76 manifest | `13a3bc67bc5f12f2f55618a9ced4742407a789b35266f2c1c9fe12eba36d3f07` |
| E78 stories and consequences | `33cd8d9ce9d291a7184b1e29ee6b1d9babe1d2c4f8fc666164713179a6ee5773` |
| E78 questions | `6480bcf2909a53dfc13c2d6e4a6018b4321e2cd0fdff323c779dd4fab9ce0f40` |
| E78 manifest | `27dabd711fa0431795d75b2b3a77f1349106f552e536fbb61a241b12fe45d8a5` |
| E79 scene details | `57814627c67b5280e85d2d32564659330a37041ffcb008b645804d1515d7a7b4` |
| E79 all versions | `742951bd52d8cb4b4cd8456561e2d075fb968f27f6b8079b257715fc57f97e58` |
| E79 manifest | `c9c82402d98442e15097016e58eed1336e0bdca82230fc33156b3b2a6f75f2a4` |
