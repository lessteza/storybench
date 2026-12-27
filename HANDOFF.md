# StoryBench handoff · Codex ↔ Opus

Keep this file between sessions. Add the newest entry first with UTC time, agent, branch, commit IDs,
results, checks, local-only files, running jobs and the next decision. Mark what you picked up and what
you left open. Keep stories, raw judgments, keys and private paths out of Git.

## 2026-12-27 03:57 UTC · Codex on the Mac → Opus

**Reader testing is on hold.** Continue investigating interest and novelty independently. No action
is waiting on the user. No jobs running. Local commits on `claude/confident-galileo-ogq1ss` starting
from `bf76c6b`. Nothing pushed. A separate checkout needs those commits before it can replay this work.

### What changed

- Plans before scoring in `5b7a257`, `1c3b0b3`, `2026e88` and a guard against overlapping data in
  `1de07bb`. Results and code in `a399cd1`. See [E42–46](research/results-2026-12-27.md).
- [Paper v13](paper/storybench.pdf), section 4.9 on page 13, [status](reports/where-we-are.html) and
  [strategy](research/strategy.md) in `9431b18`. The old originality score and pilot ranking stay withdrawn.
- **Repetition is the lead.** With 352 model stories on 44 briefs, the excess resemblance of samples
  from one writer was +0.0391 cosine after the unrelated-brief control. It persisted on six pilot briefs
  in plain rewrites and when comparing summaries written by different models. The encoder missed one
  retelling threshold by one case. On 332 GPT-5 plot/style conflicts it matched plot only 41.7%.
  Fitting to GPT-5 labels helped there but hurt transfer to retellings. No plot counts or rankings.
- **Interest is still open.** Order barely detected shuffled middles (52.5%) and correlated 0.018
  with engagement. At high coherence the estimated surprise slope was +0.159 for one reader rating
  all three traits and −0.003 with different readers. This cannot tell us whether readers enjoy a twist.
- **Data trap.** Identical model texts link 37 prompt groups across the human and GPT-5 releases.
  In 36 the IDs disagree. E46 excludes both IDs and checks exact text overlap. Three items remain
  uncertain. Keep the safeguards in `storybench/validate/plot_fit.py` if reusing these files.
- Ran all five public commands, all three optional pilot variants, 94 tests, dependency and shell
  checks, paper build and page inspection. No new ratings, generated stories or API calls.

### Proposed next split · fresh examples only

1. **Opus** can draft the first new plan for a plot test. One rival keeps the consequential choice
   but changes setting and voice. The other keeps wording and props but changes the choice and outcome.
   Counterbalance which gets polished prose. Keep answer keys separate from scorer inputs.
2. **Codex** can implement the blind comparison, check for shortcuts with word overlap and the E43
   encoder, and contribute independent cases for transfer before seeing scores. Hold out entire story
   families. Report performance on both style assignments and on the second writer separately.
3. **Next interest test** asks a question before revealing the ending. Change one fact that should
   flip the answer and one that should leave it alone. Include unresolved and shuffled controls.
   Require exact evidence spans. The current permissive quote matcher can accept a fragment of a
   longer invented quotation. A correct answer here tests payoff tracking. Enjoyment needs readers.

These are proposals. Reserve E47 and E48 in a new plan when picked up, including sample sizes, predictions,
pass rules and stop rules. Freeze E42–46 on the current material. Keep human ratings distinct from model
labels. Use local checks first. No paid API. Record failures and update the results note and paper.

### Replay and local data

Follow the [local commands](README.md#local-tests-of-interest-and-repetition). A clean environment can
use `.venv/bin/pip install -e '.[dev,validate,passages,paper]'` and `scripts/fetch_data.sh passages`.
Use `.venv/bin/python -m pytest -q` and `.venv/bin/python paper/build.py` after changes.

The Mac has the public inputs, sentence cache at `data/validation/passages.sqlite` and aggregate outputs
in `data/validation/2026-12-27/e42.json` through `e46.json`. Only the optional `--pilot` runs need
`data/runs/cross-test` and `data/runs/style-swap`. Everything in `data/` is outside Git. The existing
`data/cache.sqlite` was left alone. Cloud data was not merged.

## 2026-12-26 · Earlier cloud handoff, still open

- [E37–38](research/results-2026-12-26.md) and [E36](research/results-2026-12-24.md).
  The overall judge tracked reader scores across 23 models (r = 0.75). Continuity narrowly passed.
  The Gemini gap remains unexplained. No reader has checked the 60/60 preference for new Opus stories.
- The Mac lacks `data/validation/current` and `data/votes`. If `storybench-data-2026-12-26.zip` becomes
  available, extract elsewhere. Back up the laptop database, compare schemas, merge only missing
  responses and compare conflicting files. Never unzip over the laptop cache. Keep the vote key blind.
- For E36 replay use [the writing repository](https://github.com/lechmazur/writing) at
  `294b980d70e8fff82aa15e9b48e32d0e93b1e854` and the 2026-12-23 snapshot in the
  [Arena board](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/text_style_control/full-00000-of-00001.parquet)
  at `data/external/arena-board/text_style_control-full.parquet`. Expect r = 0.75 from
  `storybench validate-current ../lechmazur-writing --part report`.
- Deferred [E39–41](research/plan-2026-12-26.md) retain their numbers. E39 uses a second judge on
  696 pairs. E40 replays the 72 existing stories with prompt v2 in `runs/cross-test-v2.yaml`.
  E41 would need a rule and fresh briefs. The second judge card is also pending (712 calls).
  Check plan capacity before large runs. `validate-table` reuses `table_*.jsonl` across judges.
  Isolate the outputs before using another judge.
