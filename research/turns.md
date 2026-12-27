# Running the two blind reading tests

Use [the E47 and E48 design](plan-2026-12-27d.md) to create a **fresh** test. The private sets and
responses used in the December run stay under ignored `data/validation/turns`. Use a different
directory for a new run. The CLI creates packets, verifies commitments and calculates results.
It never calls a judge. Install the validation and passages extras and fetch the pinned encoder
as described in [the README](../README.md#local-tests-of-interest-and-repetition).

## Authoring

Two writers work independently. Each produces two JSON arrays of 12 objects without sharing the
answer key with readers. Put the files under `a/` and `b/` inside the study directory. All strings
are single lines. The authoring fields refer to [these schemas](../storybench/validate/turns.py).

- `plot.json` has a neutral `source`, then `near_same`, `near_other`, `far_same`, `far_other`, each
  with a `plain` and `literary` telling. Aim for 25–55 words apiece. Near keeps names, setting and
  props. Far changes them. Same preserves the concrete decision, motivation and consequence. Other
  changes the decision and consequence believably. Keep events fixed across the two voices.
- `payoff.json` has a single `opening` raising one binary question, a list of three independent lines
  called `middle`, a 1-based `clue` index into them, the intended `question` and a boolean `yes`.
  With the original ending `end` the answer requires the clue. `flip` changes one decisive detail
  of the ending and reverses the answer. `unresolved` leaves the question open. `irrelevant`
  replaces the first non-clue middle line with an incidental edit. `neutral` replaces the clue,
  making the original ending insufficient. Use 6 true and 6 false answers per writer and 4 cases
  per clue position. Aim for 8–25 words per line. A cyclic rotation should preserve the answer.

## Reading and scoring

1. Run `storybench validate-turns prepare --root DIR`. It records a SHA-256 digest of the source
   objects. Give a fresh reader just `DIR/blind/open.json`. Save its ID-to-question object verbatim
   as `DIR/answers/open.json`.
2. Run `storybench validate-turns deal --root DIR`. This fixes the questions in the remaining packets.
   Give `blind/align.json` to a separate reader to compare question meanings. Give each of
   `blind/read1.json` through `blind/read6.json` to its own fresh reader with no previous items or
   feedback. Use the instructions in each packet. Save one JSON object per packet under `answers/`
   with the corresponding file name. Only the named packet should be available to each reader.
3. Run `storybench validate-turns report --root DIR`. It regenerates and compares the packets,
   checks all response IDs and codes, runs the local encoder baseline and prints aggregate JSON.
   Record the three digests with the results. Replaying the same responses requires all these local
   files. The digests identify an input set. Reproduction also requires the files themselves.

A plot packet uses A and B for the two candidates. A reading code is U for unknown or Y/N followed
by two supporting line indices in ascending order. For instance, Y35 selects the third and fifth
lines verbatim. Incorrect evidence gets no exact credit. Alignment S means same question, R reverses
yes/no, X scores the family as failed. The matching key comes from the writer. It can itself be
ambiguous or wrong. Report disputed cases without changing the scores.

The CLI keeps keys out of the blind packets. On a shared machine readers need to respect the
one-file restriction. The CLI does not enforce access controls.

## Harder round with one candidate and an implicit question

For [E49–50](plan-2026-12-27e.md) add `--implicit` to **every** command. This selects a separate
study directory at `data/validation/implicit` unless overridden with `--root`.

- In `plot.json`, supply seven strings per family, one `source` and six separate candidates.
  Cross `near_` and `far_` with `same`, `motive` and `result`. A match preserves choice, motive and
  consequence. A foil changes just the named element. Aim for 28–45 words each.
- In `payoff.json` keep the same fields. Imply the concern in the 20–40 word opening. Exclude
  question marks and the words “if”, “whether” and “wondered”. Include an incidental line that
  shares language with the ending. Retain cases regardless of how much the words overlap.
- Readers of the six read packets now answer M for match or D for difference on the plot items.
  Payoff codes stay the same. Send `given1.json` through `given6.json` to six additional isolated
  readers using the same procedure. These packets include the author's question. Their results
  are diagnostic only. Keep the primary reader's questions and scores intact.
