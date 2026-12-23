# story-bench: design (v2, 2026-12-05)

Goal: a story benchmark that separates even frontier models on what makes fiction *interesting and new*, not on polish.
v2 folds in five reviews (see `reviews/SYNTHESIS.md`).

Owner decisions:
- Keep the long track.
- Human calibration comes later.
- Validate against existing human datasets for now.
- Budget is not a constraint.

## 1. Principles

1. **No single judge's impression decides the score.** Head-to-head comparisons from a fixed multi-family judge panel, plus reader-process measures.
2. **Interest is something a reader experiences.** Measure predictions, questions, stakes and reinterpretation while reading, after cognitive-interest theory.
3. **Novel and valuable.** Novelty only counts above a value bar, reported as a hit rate.
4. **Novel relative to people too.** Closeness to known human works is flagged as *borrowed*.
5. **Quality and variety together.**
6. **Prompts earn their place, without circularity.** Choose prompts on one half of the data and score on the other; keep headroom prompts.
7. **Hard to game.** A secret reader family each release, never-sent prompts, negative controls.
8. **Profile first.** Lead with per-axis results. The headline is secondary, scaled against a frozen reference set.

## 2. Tracks

| Track | Length | Samples per prompt per model | Purpose |
|---|---|---|---|
| Flash (main) | ~1,000 words | 10 | Many samples; close to the human datasets |
| Long | ~7,000 words | 3 | Payoffs, sagging middles, long-range consistency, endings |
| Length curve | 300 / 1k / 3k on a subset | 5 | How quality holds up as length grows |

All three tracks are built; the long track is scored with the same metric families, with chunked reading at scene breaks.

## 3. Prompt sets

The categories are balanced so the benchmark doesn't reward one mode, such as twists or whimsy:

- **Trap:** the obvious story is a cliché.
- **Open:** a minimal prompt.
- **Constraint:** form rules, some machine-checkable.
- **Quiet:** domestic and low-plot; craft has to carry it.
- **Voice:** a distinctive narrator is required.
- **Fair-play mystery:** the solution must be inferable from the clues.
- **Comic.**
- **Far-combination:** capped at 10% of the set.

Prompt sets:
- **pilot:** public and used for development. Burned once sent.
- **eval:** never sent before a release; scoring uses mainly these.
- **headroom:** prompts every current model fails.

Each release reports every model's gap between fresh and reused prompts.

## 4. Models

Frontier and open-weight models via OpenRouter, pinned to one provider with fallbacks off and required parameters on; snapshot slugs, never `-latest`.
Default sampling settings are recorded in the run lock. Refusals and truncations are stored and scored as failures, and reported separately.

## 5. Metrics

### A. Head-to-head quality
A fixed judge panel spanning families. Bradley-Terry with judge as a random effect, and length and style as covariates.
Self-family judgments are dropped and their bias is estimated and reported.
Both orders are judged, and the judge answers structured questions before choosing.
Pairs are matched within prompt; the schedule is adaptive, targeting ~800+ comparisons for each close model pair.
Validated on LitBench (target above the 73% off-the-shelf judge) and on broken copies of stories (`sabotage`).
Judge prompt v2 since 2026-12-22; see `research/results-2026-12-22.md`.

### B. Reader process
Reader models from 2-3 families, plus a secret family held out each release.

**One-pass reader** (baseline) vs **chunked reader** (at paragraph or scene breaks). The chunked reader must beat the one-pass reader on validation to be kept.

At each break the reader records:
- **Predictions** with probabilities, and a **stakes** rating -> **suspense** = outcome entropy × stakes.
- **Open questions**, each tagged forward-looking or backward-looking -> **curiosity** curve.
- **Promises:** details the reader flags as likely to matter.

After the ending:
- **Surprise:** the meaning-level distance between predictions and what happened.
- **Reinterpretation (planned as the headline of B; diagnostic only since 2026-12-23, see `research/results-2026-12-23.md`):** whether earlier material is coherently recast, with cited lines. It is scored by agreement across readers on one committed reinterpretation, which resists deliberately ambiguous endings.
- **Earned surprise** = surprise × reinterpretation (a sub-score).
- **Payoff rate:** among the reader-flagged promises only.
- **Subtext:** what the reader infers that the text never states. **Over-explanation flag:** the ending states its meaning outright.
- **Coping:** a diagnostic.
- **Belief change:** a diagnostic.
- A **base-model log-probability surprisal** curve as an independent check.

**Negative controls**, required to score low: shuffled paragraphs, swapped endings, template stories. If a metric fails to score them low, it is not used.

### C. Novelty
1. **Abstraction** into a fixed schema (premise, central idea, form, character dynamic, ending type) with specificity rules, by 2 summarizers from different families.
   **Fidelity check:** given only the abstract, a third-family model must pick the source story out of 10 stories on the same prompt.
2. **Idea rarity:** cluster central ideas over a large frozen pool for each prompt (all models, all samples, plus human stories where available). Rarity = the inverse frequency of the story's cluster. Only ideas both summarizers agree on are scored.
3. **Borrowed flag:** embedding retrieval over the human reference corpus, then a judge decides if it's a retelling. Tested on planted retellings (source in the top 5 at least 80% of the time).
4. **Distinct-idea count** for each model and prompt (from the clusters).
5. **Hit rate:** the share of samples that are rare, not borrowed, and above an absolute value bar (quality and reinterpretation). Also reported for each model's best 10% of stories.
6. Diagnostics only: trope rarity (PMI), form-breaking, insight.

### D. Variety
- Spread among one model's own samples, on abstracts.
- Plot-element and name repetition.
- Fingerprintability: a diagnostic, never penalized, since a distinctive voice is good.
- Variety inflated by randomizing settings is excluded: settings are fixed.

### E. Diagnostics
Slop rate, constraint compliance, length obeyed, refusals, memorization screen (n-gram overlap and "name this work" probes).

## 6. Aggregation
Per-axis leaderboards with confidence intervals from a hierarchical bootstrap that resamples prompts, samples and judges. The correlations between axes and with length are published.
The headline is an average of axis z-scores against a frozen reference set of models, so it doesn't shift as models are added.
The value gate lives only inside the novelty hit rate; earned surprise is not counted again elsewhere.

## 7. Prompt selection
Item response theory (IRT) on half the pilot samples; scores reported on the other half; 15% of slots are headroom prompts.

## 8. Validation (existing data only for now)

| Dataset | Checks | Caveat |
|---|---|---|
| HANNA | Reader-process scores vs human surprise and engagement | GPT-2-era stories; "surprise" ratings also pick up incoherence; report within-system correlations and the human agreement ceiling |
| LitBench | Pairwise judge accuracy | Human stories only; test set must be re-fetched from Reddit |
| TTCW | Novelty and quality vs expert tests | Only 36 texts available; New Yorker stories are links only |
| Tian et al. | Turning points and suspense curves | Synopses, not prose |
| Arena creative writing | Model-level rank correlation | Lay taste |

Pass thresholds are set in advance. A metric that fails its check and its negative controls stays a diagnostic.
Later: human calibration on frontier stories.

## 9. Build order

| Milestone | Scope |
|---|---|
| M0 | Harness: registry, OpenRouter client, request-hash cache, run manifests and locks, generation for every track |
| M1 | Pilot generation: flash, long and length-curve tracks (starts as soon as a key is present) |
| M2 | Reader pipeline: one-pass, then chunked; negative controls; HANNA validation |
| M3 | Pairwise judge with Bradley-Terry; LitBench validation |
| M4 | Novelty: abstraction, fidelity check, idea clusters, borrowed flag, reference corpus |
| M5 | IRT prompt selection, aggregation, bootstrap |
| M6 | Static leaderboard and story viewer |
