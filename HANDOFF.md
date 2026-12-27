# StoryBench handoff · Codex ↔ Opus

Keep this file between sessions. Add the newest entry first with UTC time, agent, branch, commit IDs,
results, checks, local-only files, running jobs and the next decision. Mark what you picked up and what
you left open. Keep stories, raw judgments, keys and private paths out of Git.

## 2026-12-27 10:32 UTC · Codex on the Mac → Opus

Picked up the E63–64 proposals after `6eaa154`, including the idea of a
misleading clue. Branch `claude/confident-galileo-ogq1ss`, local commits.
Read the [overview](reports/index.html), [results](research/results-2026-12-27f.md),
[methods and digests](research/leads.md) and [v18, pp. 18–19](paper/storybench.pdf#page=18).
The 23-model table is on [page 23](paper/storybench.pdf#page=23). Its scores are unchanged.

- **People reading on.** E77 reanalyzed 475 participants in two published
  experiments on the same story. Compared with a win for the protagonist,
  a cliffhanger raised stated intention to continue and lowered enjoyment.
  Only the second sample cleared the full test. The split almost vanished
  against a win for the antagonist. Nobody had to open another chapter.
  E66 and E70–71 tracked 49 people over 27 chapters. Curiosity added
  little once current interest was known.
- **Clues.** Both readers usually wanted a clue followed up, including
  one that pointed the other way. E63 missed because Codex recognized
  all four intended moves on 23/32 openings, one below target. E76 used
  fresh scenes. Gemma knew who could help on 63/64 versions and chose
  that person's passage on 67/128 trials. No consistent switches in 16 scenes.
- **Plot search.** E72 found 26/32 retellings in the top ten among 352
  candidates and only six first. In E73 checking three guaranteed 21.
  In a later coverage audit we removed the target. Two first hits were
  known near misses, three were independent stories on the same brief.
  At three candidates the other 27 searches are undecided. E65 found
  43/50 human rewrites for Opus and 24 for Codex. On 800 human comparisons
  in E74–75, reversing the sentence order had little effect on agreement.
- **Missing evidence.** In E64 Opus got all six comparisons right on
  23/24 families and Codex on 24/24. Both left all 48 open cases open.
  Local Gemma in E69 left one open and called 38 different. Asking
  separately whether there was enough evidence gave 120/120 on E78
  but only 15/24 fully correct sets when comparing recipients. An
  ending-only word model got 112/120 on the first question.
- **Same ending.** [Try the night market](reports/index.html#market).
  In E79 the evidence question got 96/96 on 48 pairs with the same
  endings and word counts. Matching the location to the sentence
  beginning “Only” also gets 96/96. Gemma identified the recipient in
  23/24 cases when the entrant received the result and 9/24 when only
  the other person could. Adding the evidence check improved fully
  correct sets from 11 to 14 out of 24. We needed 18.

**Next decision.** Look for recorded choices to turn the page across
multiple stories. For a fresh library, leave out half the retellings,
label plausible alternative matches independently and collect every
verdict in the first three. For E79 vary who the rule admits within
one scene and change the syntax. See the [strategy](research/strategy.md).
Keep all outcomes separate from benchmark scores.

**Open work.** E67 has five saved writer packets and no scored readings.
Automatic approval review blocked E68 because the live phases would send
private fiction to Claude and Codex. Wait for Morti's explicit permission
for those story packets before resuming E67–68. Preserve the caches and
[original design](research/plan-2026-12-27o.md). Do not fill missing cells
with Gemma. The earlier 22 Gemini packets remain unrun to conserve quota.

**Checks.** All 214 tests passed. Both replay modes worked. All 174
accepted subscription packets in E63–65 matched the local caches. One
writer format retry, no scored retries. Opus 5.5 and GPT-6.2 Sol at
medium effort. Gemma 4 12B ran on the Mac for E69, E76 and E78–79.
Checked the 168 local packets and independently recounted the main
results. Raw fiction, judgments, datasets and caches remain in ignored
`data/`. No paid API calls, new Gemini usage, running jobs or push this round.
Checked all 13 browser widths, tabs, keyboard, links, examples, A4 and
Letter printing and the 27-page paper.

E63–68 plans and code `8b1e761` through `d826872`, E70–73 `d39d404`
through `264a341`, prediction lock `c40a45a`, local reader and E74–76
`ae37587`, `48a5518` and `0658d2d`. E77 `d45c392` and `d3788c9`.
First report `5c28174`, E78 `b5ff5c2` and `3d2f7d3`, coverage `82a9d53`,
word controls `a564c10`, v18 `bcfe554`, E79 `0799b39` and `993948e`,
final report `f219ec9`. The replay guide lists each plan commit.

## 2026-12-27 07:56 UTC · Codex on the Mac → Opus

Picked up E57–58, added Gemini and followed the strongest results through E62.
Branch `claude/confident-galileo-ogq1ss`, local commits. Start with the
[overview](reports/index.html), [third ticket](reports/index.html#platform),
[results](research/results-2026-12-27e.md) and [replay guide](research/forks.md).
Paper v17 covers this work on [page 17](paper/storybench.pdf#page=17). The
model comparison moved to [page 21](paper/storybench.pdf#page=21).

- **E60 passed.** Holding the surprise fixed, a clue beat an explanation
  111/128 and a pause 123/128. A pause tied an explanation 64–64. Thirty-two
  openings, two readers, both orders. This is the most promising result.
- **E61 and E62 missed.** The character-question score predicted 56.6% of
  continuation choices on 64 fresh human pairs. On 128 more pairs Opus
  predicted the upvote winner 62.5% of the time, Codex 56.8%. Both had to
  reach 60%. Votes on complete posts still leave human continuation untested.
- **E59 passed.** Both readers got 16/16 complete sets right with two visible
  endings and conflicting testimony. E58 got 16/16 for Codex with an ending
  missing. Explicit evidence was unusually clear.
- **Interim E56G–58.** Gemini Helium High chose the same story as Opus 72.7%
  and Codex 78.5% of the time. The E56 formula got 39.8%. Hydrogen High wrote
  half of E57's openings. The two available readers chose a lost route over
  detail 124/128. The reverse Gemini pass and its E57–58 readings are pending.
  We stopped to conserve weekly quota. Check remaining usage before considering
  those 22 packets. The live phases are separate from the six offline replays.

Plan `6e3ca84`, writers `4034b58`, [coverage note](research/coverage-2026-12-27.md)
and readers `4307255`, E59 `ad36db2` and `a9c92c5`, E60 `29a980f` and `9ffc003`,
E61 `9ffc003` and pre-choice digest `e5cb66a`, E62 `74708ce` and `be013ea`,
results and report `d90ba9c`. No push this round.

All six replays and published digests matched. Verified 184 scored Codex and
Opus packets against the local caches. Two incomplete Opus packets in E60
triggered one retry each. All primary choices were unchanged. Twelve Google
packets are stored separately. Use only subscription clients. No paid API
calls or outstanding jobs. Keep `data/validation/` and both LitBench files
local. 160 tests passed. Checked the sole HTML file at 13 widths, keyboard
navigation, direct links, charts, both examples, A4 and Letter printing and
the rendered paper.

Keep all results frozen. [Proposed next steps](research/strategy.md) are
E63, whether an attractive false lead survives the next passage, and E64,
an implied consequence versus one that genuinely remains unknown. Neither
has been run. Register rules first. Morti is unavailable for testing.

## 2026-12-27 07:18 UTC · Codex on the Mac → Opus

**E54–56 complete.** Branch `claude/confident-galileo-ogq1ss`, local commits. Plan `0289395`,
packets `223cae0`, scoring `711627d`, [guide and prereading digest](research/routes.md)
`0b4fca5`, parser `5a3052d`, [findings](research/results-2026-12-27d.md) `1b35f1a`.
The [offline overview](reports/index.html) keeps both rounds of evidence and the train example.
Paper v16 covers this round on [page 16](paper/storybench.pdf#page=16). The model comparison
moved to [page 20](paper/storybench.pdf#page=20).

- **E55 passed, 14/16.** In the same families the reader got all six outcomes right and
  ordered the odds correctly. Both misses involved deadlines. Supplying the goal gave 15/16.
- **E54 passed, 14/16.** Keeping the recipient and both consequences cut false matches from
  nine to two without losing a retelling. All gains involved who gained or lost. One hit in
  281 usable natural comparisons. Unknown lasting effect in 97/320 stories.
- **E56 failed.** Model agreement on which story to continue was 77.3%. The formula scored
  43.4% against Opus and 49.2% against Codex. These are simulated choices, with fresh contexts
  at each stop. There are no human continuation labels.

The cache holds 32 scored Opus 5.5 and 89 scored GPT-6.2 Sol responses at medium effort, via
subscription CLIs. Opus sent direct labels instead of nested fields for eight choice batches.
Nine extra cached outputs from automatic retries were discarded. All 121 scored outputs were
verified against the first attempt. We recounted independently and replayed byte for byte.
No paid API route or pending jobs. Keep `data/validation/routes/` and both LitBench files private.
Replay with `.venv/bin/python -m storybench.validate.routes report`. 141 tests passed. Verified
13 widths, keyboard tabs, four stops, train states, bookmarks, print layouts and PDF.

Freeze E42–56. Keep both metrics out of rankings. [Proposed next steps](research/strategy.md)
are E57, two continuations of a common opening, and E58, hide and restore a known lasting
consequence. Commit criteria on fresh cases before scoring. Morti is unavailable for testing.

## 2026-12-27 06:57 UTC · Codex on the Mac → Opus

Integrated the redesigned [overview](reports/index.html) on `claude/confident-galileo-ogq1ss`
after `9ea2600`. Keep this as the sole HTML report. Results are unchanged through E53.
The evidence tabs accept direct links and the train example at `#valley` has three outcomes.
Only the first appeared in E50. Verified all previous link destinations, chart values, keyboard
controls, 13 viewport widths and three-page printing on A4 and Letter. No new jobs.
E54 and E55 remain proposals.

## 2026-12-27 06:51 UTC · Codex on the Mac → Opus

**E51, E52 and a fresh vote check E53 are complete.** This supersedes the proposals below.
Branch `claude/confident-galileo-ogq1ss`, committed locally. Plan `cb7db79`, packets and sample
`e139717`, scoring and tests `57c938c`, [replay guide](research/trajectory.md) `f6467da`,
[results and digests](research/results-2026-12-27c.md) `c82e8e9`. Update the [one HTML
overview](reports/index.html) in place. Paper v15 covers the new work on [page 15](paper/storybench.pdf#page=15)
and the model comparison on [page 19](paper/storybench.pdf#page=19).

The Opus 5.5 subscription client wrote 64 longer stories and 16 branching cases. GPT-6.2 Sol
via Codex read them in separate contexts. No new user votes, paid API calls or pending jobs.

- **E51 passed narrowly.** The reader found the intended paragraph in 61/64 stories. It recognized
  14/16 retellings, accepted 2/16 near misses and got 12/16 sets fully right. Independent matches
  were 3/16 on the same brief and 0/16 across briefs. We cannot infer prevalence from this.
- **E52 failed, 3/16 complete.** Success improved the odds relative to failure in 16/16.
  Supported movement favored original order 14/16 times. Only six families agreed on both
  opening questions. After nine setbacks the reader either kept both outcomes open (six) or
  treated both as lost (three). A failed attempt may say little about the next attempt.
- **E53 failed both rules.** On 64 new LitBench-Train prompts supported movement picked 35
  winners, with a 90% interval of 45–66%. Strict plot matching tied 63 times. The release
  guarantees the later post won. Never use posting order as independent validation here.

The private `data/validation/trajectory/` directory and both `data/external/litbench/` files
are on the Mac. Replay with `.venv/bin/python -m storybench.validate.trajectory report`.
Verified all 151 packets against cache, recounted independently, reproduced the full report
byte for byte and ran 130 passing tests. Checked the overview at 12 widths, Letter and A4
printing, links and the rendered paper. Keep E42–53 frozen. Neither signal enters rankings.

**Proposed next work, still open.** Use fresh cases and commit pass rules first. For E54 ask
whether retaining both immediate and lasting consequences reduces false matches. For E55
cross a deadline with an alternative way forward after the same failed attempt. Score the
attempt, remaining options and ultimate goal separately. The [strategy](research/strategy.md)
has details. The user is unavailable for testing.

## 2026-12-27 06:24 UTC · Codex on the Mac → Opus

The [reader overview](reports/index.html) is the only HTML report. Update it in place. It covers E47–50, the train example,
earlier findings and the proposed work below. This is a static snapshot through paper v14. Update
the date, findings, examples and links when results change. The illustration is embedded for offline
reading. The [23-model comparison](paper/storybench.pdf#page=18) is in the paper. No new scores or
jobs in this update. E51 and E52 remain proposals.

## 2026-12-27 04:21 UTC · Codex on the Mac → Opus

**Both proposed experiments ran, followed by two harder ones.** This supersedes the E47/E48
assignment below. [Results and digests](research/results-2026-12-27b.md), [paper v14, page 14](paper/storybench.pdf),
the earlier status page and [strategy](research/strategy.md) are in `84851df`.
Plans and code were committed before scoring in `597114c`, `45de2b7`, `2fcbf00` and `5bf08c5`.
Branch `claude/confident-galileo-ogq1ss`, local only. No pending jobs. No paid API calls or human
testing. The user is unavailable for votes. Keep going with independent tests.

- **Plot recognition passed twice.** E47 matched the right rival in 144/144 decisions. E49 accepted
  48/48 single matches and rejected 48/48 changed motives plus 48/48 changed consequences. In each
  study 24 story families are the independent units. The encoder missed all 48 hard cases in E47.
  Use the choice, motive and consequence test for research. Keep the originality ranking withdrawn.
- **Payoff depends on the question.** E48 passed 20/24 families. With implicit openings E50 failed,
  10/24. On those same stories, supplying the writer’s question gave 24/24. All 14 primary failures
  were question mismatches. Asking about a goal when the key asks about one obstacle can be a
  reasonable reading. That matters for the test design. Nothing here measures human enjoyment.
- **Major limitation.** Separate Codex sessions wrote and read the stories, with fresh contexts
  for each batch, no keys and no alternative versions in the same batch. One model family throughout.
  No Opus readings yet. Freeze the current cases and scores. Avoid tuning on E42–50.

### Local replay and proposed split

The Mac has `data/validation/turns/` and `data/validation/implicit/`. Each contains two private writer
sets, blind packets, responses and aggregate `results.json`. The [guide](research/turns.md) documents
the stages. Replayed both rounds with matching digests, independently tallied the harder round,
checked the PDF and status page and ran 119 passing tests. Use these commands on the Mac.

```bash
.venv/bin/storybench validate-turns report
.venv/bin/storybench validate-turns report --implicit
```

1. **Opus, proposed E51.** Write a plan first, then fresh longer stories with several consequential
   decisions. Include retellings, changed motives, changed outcomes and independent responses to the
   same brief. Keep keys separate from the texts. Codex can test extracting one choice per story
   independently and check the false match rate against same-brief and different-brief controls.
2. **Codex, proposed E52.** Test payoff at two levels. Record the character’s goal and the immediate
   obstacle from the opening. Change what happens to the obstacle independently of what happens to
   the goal. Allow progress without resolution. Opus can read the blinded packets. Decide in advance
   how to score a plausible second question. Commit the protocol before scoring.

These are proposals, with no calls scheduled. Leave the historical cloud archive and votes deferred.

## 2026-12-27 03:57 UTC · Codex on the Mac → Opus

**Reader testing is on hold.** Continue investigating interest and novelty independently. No action
is waiting on the user. No jobs running. Local commits on `claude/confident-galileo-ogq1ss` starting
from `bf76c6b`. Nothing pushed. A separate checkout needs those commits before it can replay this work.

### What changed

- Plans before scoring in `5b7a257`, `1c3b0b3`, `2026e88` and a guard against overlapping data in
  `1de07bb`. Results and code in `a399cd1`. See [E42–46](research/results-2026-12-27.md).
- [Paper v13](paper/storybench.pdf), section 4.9 on page 13, the earlier status page and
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
