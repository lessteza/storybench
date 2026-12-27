# E51–53 · How to replay the longer stories and reader checks

Read the [plan](plan-2026-12-27f.md) for the tests and thresholds. The reporting unit is a
family of variants in E51 and E52 and a prompt in E53. All stories, answer keys and individual
judgments stay under the ignored data directory.

## Replay on the study machine

Use the repository virtual environment with the validate extra. Replay needs the saved packets in
`data/validation/trajectory/` and both files in `data/external/litbench/`. It verifies the sample,
packet requests, IDs, schema and frozen outputs. It cannot issue a model call. First reporting
creates predictions before opening the vote columns and then saves the aggregate report.
Subsequent reports refuse to overwrite a different result.

```bash
.venv/bin/python -m storybench.validate.trajectory report
.venv/bin/python -m pytest -q tests/test_trajectory.py
```

## Starting an independent run

Use a clean data directory. Leave an existing study intact. The download command fetches only
the two LitBench files and skips existing files. The Python sampler checks both SHA-256 digests.
The two inference commands use the signed-in subscription CLIs at medium effort. They consume
quota. They send story text to the respective model services. No OpenRouter key is needed.
Running again resumes from saved packets and the request cache. Fresh generations can differ.

```bash
scripts/fetch_data.sh trajectory
.venv/bin/python -m storybench.validate.trajectory synthetic
.venv/bin/python -m storybench.validate.trajectory public
.venv/bin/python -m storybench.validate.trajectory report
```

The synthetic command runs both writing and reading. To stop after writing, run
`.venv/bin/python -m storybench.validate.trajectory_packets` first. Each planted E51 family
has its own writing context, the independent responses come four per context and E52 has two
families per context. The client makes up to three attempts on unparseable output, missing IDs,
duplicates or invalid fields. Every successfully parsed case stays in the denominator.

## What the reader knows

- **E51.** One of four stories per brief in an extraction batch. The reader sees a list of
  paragraphs. A new context sees only the two extracted descriptions in random order, without
  paragraph numbers. It can accept each element independently. Comparisons with a story from
  the next brief use separate batches for even and odd source indices so no borrowed story can
  occur twice within a batch.
- **E52.** One opening, then eleven distinct prefixes per family in separate contexts. Four
  continue in order, three substitute the fourth beat, four reverse the middle three beats.
  The questions from the first reading travel with the prefix. Earlier probability judgments,
  writer answers and the other paths do not. A separate reader compares questions with the
  writer after all predictions. Cause numbers must point backwards. The code checks that
  constraint, while the model decides whether a cause actually supports the event.
- **E53.** The sampler uses [LitBench-Train](https://huggingface.co/datasets/SAA-Lab/LitBench-Train).
  Both positions in a pair are processed symmetrically. No prompt, votes, timestamp, column names
  or author information from metadata is sent to readers. Candidate and reference order comes
  from hashes of normalized text. The reference pool includes other eligible-length responses,
  independent of their timestamps and votes. Selection into the original dataset can itself
  depend on votes. This sample covers prompts with at least four distinct eligible stories.
  It cannot rule out near-duplicates, prior model exposure or multiple stories by one author.

An absent pivotal decision on any of the four public stories makes both repetition rules abstain
on that prompt. Each abstention or tied prediction earns half a point. This prevents missing
information from winning as originality. The two reference comparisons share a candidate.
They do not provide independent votes.

## Implementation

- [Writing and packets](../storybench/validate/trajectory_packets.py) contains the exact prompts,
  backends, retry policy, anonymous IDs and batch construction.
- [Readings](../storybench/validate/trajectory.py) constructs all branches and freezes the blind
  public packet digest. [Sampling](../storybench/validate/trajectory_votes.py) separates selection
  from reading the votes. Only the report opens the upvote columns.
- [Scoring](../storybench/validate/trajectory_report.py) uses integer arithmetic for comparisons.
  With probabilities expressed as fractions, one supported step contributes the absolute change
  in goal probability times opening desire times four times the previous probability times its
  complement. This is largest for a reader who cares and was uncertain. The hurdle is a separate
  state check. Raw movement ignores desire, uncertainty and evidence. Ties fail the planted
  controls. Bootstrap intervals use whole prompts or families. At 0 or 100% the report also gives
  the exact 90% binomial bound for binary counts.
