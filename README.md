# story-bench

[Read the illustrated research update and project overview](reports/index.html). Open the file
in a browser to read it offline. See [page 23 of the paper](paper/storybench.pdf#page=23)
for the 23-model comparison and [the research strategy](research/strategy.md) for next steps.

We test whether a benchmark can tell when a story holds a reader's interest or takes an original turn.
The [judge test](judge-cards/README.md) and the continuity check are usable now. Interest and originality
remain research questions. See [cliffhangers, chapter ratings and plot search](research/results-2026-12-27f.md),
[clues, conflicting endings and public votes](research/results-2026-12-27e.md),
[consequences, deadlines and reading on](research/results-2026-12-27d.md),
[longer stories and votes](research/results-2026-12-27c.md), [blind tests](research/results-2026-12-27b.md),
[reader data and repetition studies](research/results-2026-12-27.md) and the
[original design](DESIGN.md).

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev,validate]'
cp .env.example .env   # then add your OPENROUTER_API_KEY (only for OpenRouter models)
scripts/fetch_data.sh  # public datasets with known answers, for the validate-* and faceoff commands
```

Models ending in `-cli` run through the Claude Code CLI and `-codex` through the Codex CLI;
each needs that CLI installed and signed in, but no API key.

## Use

```bash
.venv/bin/storybench models                  # check registry slugs exist on OpenRouter
.venv/bin/storybench plan runs/pilot.yaml    # count what would be generated
.venv/bin/storybench generate runs/smoke.yaml
.venv/bin/pytest -q
```

Every call is cached in `data/cache.sqlite` by a hash of the exact request, so `generate`
can be re-run at any time: finished calls are replayed and only failures are retried.
Output: `data/runs/<run_id>/stories.jsonl` and `manifest.lock.json`.

`data/` is not in git. To move work between machines, copy `data/cache.sqlite` (every paid call)
and `data/runs/`; `data/external/` can be downloaded again.
To add calls made on another machine to an existing cache:

```bash
sqlite3 data/cache.sqlite "ATTACH 'other/cache.sqlite' AS o; INSERT OR IGNORE INTO responses SELECT * FROM o.responses;"
```

## Judge prompts

Set `judge_prompt: v1 | v2 | v3` in a run manifest (default `v2`; the December 5-6 runs are pinned to `v1`). Judging a run again with another
prompt rewrites its `judgments.jsonl`; the earlier answers stay in the cache.

LitBench ranges are drawn by `load_pairs`. They overlap a little (see the correction in `research/results-2026-12-23.md`), so
new tests take prompts from `fresh_pairs()`, which leaves out every prompt used below:

| Pairs | Used for |
|---|---|
| 0-150 | test split; also where v1's weaknesses were diagnosed, so not a clean test of v2 |
| 150-250 | dev split; v2 was chosen here |
| 250-350 | v1, v2 and generic compared on 2026-12-22 |
| 400+ | stories for the sabotage test |

```bash
.venv/bin/storybench faceoff --judge claude-sonnet-5.5-cli --start 250 --n 100 --methods ours,v2,generic
.venv/bin/storybench sabotage --methods ours,v2   # does the judge notice broken stories?
.venv/bin/storybench validate-pairs wpb                # do people agree with it on model-written stories?
.venv/bin/storybench validate-pairs plotholes --methods v2,generic,direct   # does a plot hole change its choice?
.venv/bin/storybench validate-continuity               # can a separate check find plot holes in one story?
.venv/bin/storybench validate-convergent               # reader score against StoryScope's label
.venv/bin/storybench validate-endings                  # reader versions against human-rated endings
.venv/bin/storybench validate-closeness --dry-run      # which of two stories is closer to a third? (originality)
.venv/bin/storybench sameness                          # how alike four labs' stories are, from released judgments
.venv/bin/storybench validate-whole own                # human against AI stories, each writing the whole story
```

## Test a judge

`storybench judge-test` scores any story judge, yours or a model's, on 712 questions with known answers and writes a one-page
card. See [judge-cards/](judge-cards/README.md).

## Other models as judge or reader

Every test takes `--judge` (or `--reader`, `--model`) with an id from `registry/`. Codex models need the Codex CLI signed in:

```bash
.venv/bin/storybench judge-test run --judge gpt-6.2-sol-codex --dry-run       # counts the calls first
.venv/bin/storybench judge-test run --judge gpt-6.2-sol-codex --out judge-cards
.venv/bin/storybench validate-closeness --judge gpt-6.2-sol-codex
.venv/bin/storybench validate-continuity --model gpt-6.2-sol-codex
```

The three story scores on the December stories, judged by both families (needs that run's stories in `data/`):

```bash
.venv/bin/storybench generate runs/cross-test-v2.yaml      # replays saved stories
.venv/bin/storybench judge runs/cross-test-v2.yaml
.venv/bin/storybench continuity runs/cross-test-v2.yaml    # holds together: 72 calls per checker
.venv/bin/storybench originality runs/cross-test-v2.yaml   # 180 calls per judge
.venv/bin/storybench report runs/cross-test-v2.yaml
```

## Local tests of interest and repetition

These studies use existing reader ratings and a fixed local sentence encoder. They need no API key,
paid calls or new raters. The first run caches sentence vectors in `data/validation/passages.sqlite`.
The commands print aggregate JSON. See [E42–46](research/results-2026-12-27.md) for the decisions.

```bash
.venv/bin/pip install -e '.[validate,passages]'
scripts/fetch_data.sh passages
.venv/bin/storybench validate-passages interest     # order, held-out upvotes and direct engagement
.venv/bin/storybench validate-passages reader-link  # three readers versus one, HANNA only
.venv/bin/storybench validate-passages repetition   # repeated samples minus a different-prompt control
.venv/bin/storybench validate-passages plot-style   # where existing plot and style judgments conflict
.venv/bin/storybench validate-passages plot-fit     # learn from plot choices and test on held-out prompts
```

Add `--pilot` to the last three commands to include previously saved answers in `data/runs/cross-test`
and `data/runs/style-swap`. Without those files, leave off the flag. The public comparisons run on
their own and the pilot checks remain untested. The encoder measures similarity and may follow style.
Do not use it to rank writers by originality.

## Blind tests of choices and payoffs

The [E47–50 guide](research/turns.md) explains how to prepare a new set of synthetic stories
and score independent readings. The original stories and responses stay local. On the machine
with the complete sets, replay each round independently.

```bash
.venv/bin/storybench validate-turns report             # E47–48, paired plots and an open question
.venv/bin/storybench validate-turns report --implicit  # E49–50, individual matches and implicit questions
```

The [E51–53 guide](research/trajectory.md) covers longer stories, changes in the chance of reaching
a goal and an independent sample of Reddit votes. With the saved packets and both LitBench files,
replay all three without model calls.

```bash
.venv/bin/python -m storybench.validate.trajectory report
```

The [E54–56 guide](research/routes.md) covers delayed consequences, deadlines and the
choice to keep reading. Replay the next round with its own saved packets.

```bash
.venv/bin/python -m storybench.validate.routes report
```

The [E56G–62 guide](research/forks.md) gives the six offline replays, source requirements
and pending Gemini checks. In the [same-mystery test](reports/index.html#clues), two AI readers
chose a clue over an immediate answer 111 times in 128 decisions. A delay alone split evenly.
On new human-written excerpts the question score missed its target. See the
[study notes](research/results-2026-12-27e.md) or [page 17](paper/storybench.pdf#page=17).
The interactive [third ticket](reports/index.html#platform) illustrates the distinction.

In [two published experiments](reports/index.html#cliffhanger), readers who saw a
cliffhanger rated continuing higher and enjoyment lower than readers who saw the
protagonist win. One sample cleared the full test. The [chapter panel](reports/index.html#readers)
and [352-story search](reports/index.html#library) let you vary the number of readers
or search results. [Pages 18–19](paper/storybench.pdf#page=18) summarize this round.
In a [separate local test](reports/index.html#local-reader) Gemma knew who
could help in 63/64 versions of 16 scenes but picked that person's continuation only 67/128 times.
Try the [night market example](reports/index.html#market) to see how an
earlier rule changes what the same last line can tell you.
The [E63–79 guide](research/leads.md) lists dependencies, data sources and the
separate offline replay with private packets.

```bash
# With base R and Python extras validate and passages installed
bash scripts/fetch_data.sh chapters
bash scripts/fetch_data.sh narrative
bash scripts/fetch_data.sh cliffhangers
bash scripts/fetch_data.sh passages
bash scripts/replay_leads.sh public
```

## Human votes

```bash
.venv/bin/storybench vote-humans                                 # human or model story? data/votes/human-model/vote.html
.venv/bin/storybench vote-humans-report votes-*.json
.venv/bin/storybench vote-holes                                  # do readers mind plot holes? data/votes/plotholes/vote.html
.venv/bin/storybench vote-holes-report votes-*.json
.venv/bin/storybench vote-page runs/cross-test.yaml --n 30      # data/runs/cross-test/vote.html, send it to readers
.venv/bin/storybench human-report runs/cross-test.yaml votes-*.json
.venv/bin/storybench view runs/cross-test.yaml                  # browse stories with their scores
```

## Paper

[paper/storybench.pdf](paper/storybench.pdf) documents the idea, hypotheses and results. Numbers live in
`paper/results.yaml`, text in `paper/*.typ`.

```bash
.venv/bin/pip install -e '.[paper]' && .venv/bin/python paper/build.py
```
