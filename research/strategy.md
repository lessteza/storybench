# Where story-bench should go

## 27 December 2026 · What we can test without a reader panel

**Start with repetition, then test payoff.** [E42–46](results-2026-12-27.md) found a repeatable
difference between samples from the same model and samples from different models. We can still see
it in summaries on six briefs. We do not know whether a writer repeats a plot, a motif or a way
of phrasing the answer. On interest, surprise and engagement were much more closely related when
the same person rated both. A single simulated reader could reproduce that association for the wrong reason.

Use fresh examples next. The two tests below are proposals. Before scoring, fix the number of independent
story families, the predicted answers, pass rules, exclusions and uncertainty estimates in a new plan.
Keep all variants of a story in the same split. Reserve examples from a second writer for transfer.

1. **Change the choice.** Write a source, a retelling with a different setting and style, and a
   near-copy with a different decision and consequence. Cross the style assignments and vary which
   rival shares names and props. Can the measure find the same decision in both styles? Compare with
   word overlap and the frozen E43 encoder. If the match follows shared wording, stop before counting
   repeated plots. If it holds, keep the unrelated-brief control and test fresh samples.
2. **Change what the clue explains.** Before reading an ending, record one unresolved question and
   the exact lines that raise it. Change one fact so the answer flips, then separately change a fact
   that should leave it alone. Include an unresolved ending and a shuffled middle. Check the answer
   and its supporting lines against a hidden key. Invented resolutions and a response to the irrelevant
   change both count against the measure. This tests whether the model can track a payoff. Whether
   people enjoy it needs independent reader evidence later.

Keep the existing interest and originality scores out of the ranking. Retire the current samples for
tuning. The 23-model comparison, the second judge and new human votes can wait. See the
[handoff](../HANDOFF.md) for the data and the split between Codex and Opus.

## Earlier strategy · 22–26 December 2026

Based on the second literature review (`related-work.md`) and experiments E3-E10 (`results-2026-12-22b.md`, `results-2026-12-23.md`).

## The position

> **The storytelling benchmark that tests the story, not the sentences, and shows you how it knows.**

Two things make that different from what exists.

1. **It measures what a story does in separate parts.** Does it hold together? Would another writer have told it anyway?
   (The originality score failed its placebo on 26 December and is out until repaired, [E38](results-2026-12-26.md).)
   (A third, whether the ending changes what you already read, failed its tests and was dropped.) Readers' preference is reported beside them, not instead of them.
2. **It publishes its own failures.** Every measure carries a card: the tests it was given, what it scored, what it gets
   wrong. [Judgemark](https://github.com/EQ-bench/Judgemark-v2) already tests creative-writing judges in public, for
   stability and for telling models apart. Ours adds stories with planted faults, where the right answer is known.

## Updated 24 December: what 295 public votes on recent models changed ([E33](results-2026-12-24.md))

- Claim rankings of **models over many stories**: at equal length the judge ranks 28 models of 2024 (r 0.69) and 23 current ones (0.75) much as people do ([E35, E36](results-2026-12-24.md)). Another benchmark does as well; ours needs 700 calls, theirs used 144,028. Weak among the top 12 (0.47).
- **Report who judges and people disagree on.** Model judges place Google and xAI below, OpenAI above, where people put them. No story leaderboard we know says so. This is a differentiator. Never verdicts on one close pair.
- **Do not show the pilot ranking of current models**: people put Claude Opus 5.5 above GPT-6.2, our pilot the reverse. Explaining this comes first.
- **Control length**: always show the length baseline, compare stories of like length.
- **Never claim to predict votes better than others**: a simple question and a rubric do as well (0.65, 0.64; ours 0.64, [E34](results-2026-12-24.md)). Claim resistance to polish, tested measures, open failures.
- Learned weights bring nothing yet. The parts stay a profile beside the verdict, never a sum.
- What a public vote cannot give: several readers per pair, and human stories against current models.

## Why not simply a better judge

- Professional readers beat us on human judgment, and Surge AI already pays them.
- Trained preference models beat us on predicting votes.
- EQ-Bench beats us on model coverage and habit.
- LLM judges agree with each other far more than with people, so adding judges makes a ranking look surer, not truer.
- Our own result: the judge can find a plot hole 88% of the time when asked, and still picks the flawed copy about half
  the time. A better single verdict does not fix that. Separate measures do.

## Two products, in this order

**A. The judge test (ready first).** A fixed set of tests for any LLM story judge: agreement with people next to a
length baseline, plot holes, broken stories, polished clichés, style swap. Anyone who runs a story leaderboard can score
their judge. It costs a few hundred calls, needs no story generation, and has a finding people can repeat to each other:
*leaderboard judges notice the plot hole and vote for it anyway.*

**B. The writer benchmark.** Models ranked on the measures that pass, each with its card, and with human stories as a row in
the same table. It launches only when each measure passes its card.

Judgemark is the neighbour here. The honest pitch is "Judgemark asks if your judge is steady; this asks if it is right".

A comes first because it is useful without paid models, it is where the evidence is strongest, and it earns the trust B needs.

## The measures

The full list of candidate measures and the test each must pass is in [measures.md](measures.md).

| Measure | How | Status |
|---|---|---|
| **Holds together** | Ask for contradictions, one story at a time, and check that both sides can be quoted | **Ready to use.** Flawed copy scores worse than its twin 0.78 of the time; serious flags on 39% of flawed and 4% of sound stories. Now a pipeline stage: `storybench continuity`. On 23 current models the mean severity passes on fresh stories: reliability 0.87, corrected r with the judge -0.79 ([E38](results-2026-12-26.md)) |
| ~~Earned surprise~~ | Reader quotes earlier lines whose meaning changed; a second model checks each | **Dropped as a headline on 23 December.** Never fooled by shuffled stories, but does not follow people's ratings (+0.08), and the human lead vanished once each writer wrote the whole story (-0.37, -0.77 to +0.03). Diagnostic only |
| **Humor** | "Which story is funnier, going by lines that are meant to be funny and work?" | **Passes the factor grid and agrees with upvotes 0.61.** Provisional: 8 stories in the grid |
| Goal and stakes | "In which story is it clearer what someone wants, and what failing would cost?" | Passes the grid, does not predict upvotes (0.52). Reported as a description |
| Earned change | "Whose inner path is better earned?", three lines quoted, order checked by code | Sound on planted stories; does not predict votes (0.54, 0.52) and fails on literary stories (0.43 with experts). Description of short stories only ([E28, E32](results-2026-12-23e.md)) |
| Takeaway | Three readers write one sentence each; do they agree on something that fits this story only? | Stopped: nearly every story has one; 0.46 on votes |
| Setup and payoff, both lines quoted | "Does something later give an early line a new meaning?" | **Not scored** ([E27](results-2026-12-23d.md)). Near perfect on planted hints, but fooled by shuffled stories. A second model checking each pair is the next idea |
| ~~Pull, Payoff~~ | Which half would you finish; does the ending beat the expected one | **Dropped on 23 December.** Reject nonsense, do not follow people |
| ~~Originality~~ | "Which of these two is closer to this story?" across writers on one prompt | **Withdrawn 26 December.** Finds a retold plot (87 of 87), but when it ranks writers the stronger one is called closer even against a reference for another brief ([E38](results-2026-12-26.md)). Repair: real minus placebo, untested |

## What to stop

- Belief tracking and suspense or curiosity curves. Ours failed, and published work finds models do not follow suspense as people do.
- Tuning the judge prompt on LitBench. v2 and the plain question are level on both human sets.
- Earned surprise as a headline, unless a new idea for measuring it comes along. Two reader versions have failed.
- The reader's own ratings of coherence and enjoyment as a score: it prefers Claude's stories to upvoted human ones, and we
  cannot yet say whether people would agree.
- One overall score. The measures disagree for good reasons.
- The paid pilot. StoryScope's MIT release has over 51,000 stories by GPT-5.4, Gemini 3 Flash, DeepSeek V3.2, Kimi K2.5
  and Claude Sonnet 4.6, which gives five labs for nothing.
- The 7,000-word track, until the short one is proven.

## Earlier plan and decision rules

| Step | Where | Cost | Change course if |
|---|---|---|---|
| 1. Continuity check on single stories | **done**: 0.78, passed | | |
| 1b. Earned surprise: human against AI stories, each writing the whole story | **done**: failed, axis dropped ([results](results-2026-12-23.md)) | | |
| 2. Originality by the closeness question | passed its first test, then **failed a placebo** when ranking 23 writers. Next: a repaired score, real minus placebo, on fresh briefs | about 1,100 calls | the repaired score is unreliable or follows strength |
| 3. Package the judge test | **built**: [judge-cards/](../judge-cards/README.md), Claude Sonnet done from saved answers. GPT judge: laptop | 712 calls per judge | judges do not differ on it |
| 4. Writer table from our own runs (one length for all), with prompt v2, continuity and originality | laptop, where the stories are | 72 calls for continuity, 180 for originality, more for judging | rankings flip between judges |
| 5. Current models, hidden prompts | laptop (Codex) and here | plan limits | |
| 6. People: ~200 pairs on the voting page, including plot-hole pairs | later, when you have time | your friends' time | people also prefer the flawed copies: then continuity is craft, not preference, and we say so |

**Step 6 is deferred as of 27 December.** The judge prefers new Opus stories to upvoted human ones 60 times out of 60, and to New
Yorker stories 92% of the time, while no reader has been asked. `storybench vote-humans` writes the page: 10 pairs. If readers
disagree, no ranking of current models by any LLM judge can be trusted as it stands, and showing that would itself be the
strongest result this project could publish.

Step 6 is the only one that can settle whether readers mind what our tests punish. Nothing before it should claim to.

## Risks

- **The judge rewards incident.** An odd event beats an ordinary scene 1.00 of the time; in a 2018 study with animations people chose it 0.55 (E22).
- **The judge rewards smooth sentences.** A copyedit alone lifts a story from 0.50 to 0.62 against another story (E20).
- **Claude judging Claude.** Everything here used one family. The GPT runs on the laptop are needed before any ranking.
- **Known data.** FlawedFictions, StoryScope and LitBench are public and may be in training data. Fine for testing judges; not for ranking writers.
- **Unequal lengths.** We planned a five-lab table on StoryScope stories and cancelled it: the median story is 6,472 words
  for GPT and 2,606 for DeepSeek, and only 2 of 100 prompts have five stories of similar, short length.
- **Small sets.** Plot holes: 46 pairs. Model-written stories: 91 pairs. Both intervals are wide.
