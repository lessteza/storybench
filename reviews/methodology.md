# Methodology review: story-bench DESIGN.md (draft 1)

Angle: ML evaluation methodology and psychometrics.

## Verdict

The construct thinking is better than any existing creative-writing benchmark, but the measurement design is underpowered for the number of quantities it estimates. Almost every metric is produced by LLMs, so the metrics share method variance. The validation datasets cannot show separation among 2026 frontier models. As written, the benchmark would produce confident-looking rankings with no evidence of reliability or validity. Cut scope by about two thirds and preregister reliability and validity gates before scaling.

## Biggest risks (ranked)

**1. Prompt selection by discrimination is circular.**
Section 3 keeps the 25 of 60 prompts that best separate the pilot models, then scores those same models on them. That is double dipping: part of the kept between-model variance is noise, so gaps shrink on re-run (winner's curse). It also fits the item set to today's 8 models and discards the floor prompts where future models will separate.
*Fix:* select on samples 1-5 and report scores on samples 6-10 and a fresh run. Use an IRT (2PL or graded-response) model, select for discrimination across a spread of difficulty, and keep some floor items. Say which metric the selection criterion is computed on; selecting on quality alone biases the other axes.

**2. Confidence intervals ignore most of the variance.**
Section 7 resamples prompts only. The variance comes from prompts, samples within prompts, judge families, and judge stochasticity. The design never says which pairs are compared, so power is unknown. Detecting a 55/45 win rate needs about 800 independent comparisons, and clustering within prompts may double that.
*Fix:* use a hierarchical bootstrap (prompt, then sample, then judge) or a mixed-effects Bradley-Terry model with random effects for prompt and judge. Do the power calculation before the pilot. Report how many frontier pairs have intervals that don't overlap. If most overlap, the benchmark fails its own goal.

**3. Asymmetric judge panels confound the Bradley-Terry ranking.**
Excluding each model's own family means every model is scored by a different set of judges, so scores are not on one scale. Self-preference also works through fluency (models prefer text with low perplexity under themselves), which crosses family lines.
*Fix:* use a fixed judge panel from vendors not under test, or fit judge-by-model interaction terms; report the other judges as a sensitivity check. Put length and style in the BT model as covariates (Arena-style), and don't just "normalize". Model ties, and gate each judge on position-swap consistency.

**4. The validation data cannot validate frontier discrimination.**
- **HANNA:** stories from GPT-2-era models plus human WritingPrompts stories. Human "surprise" there is confounded with incoherence, and agreement between raters is low, which caps achievable correlation. A good Spearman correlation says little about telling two fluent stories apart (range restriction, distribution shift).
- **TTCW:** 48 stories, a quarter by New Yorker authors and the rest from 2023-era LLMs. Any metric that separates human from AI writing "tracks the experts" for free.
- **LitBench:** human-versus-human Reddit pairs labeled by upvotes. Transfer to LLM-versus-LLM pairs is untested.

*Fix:* stratify. Run TTCW within AI stories only, and HANNA on coherent stories only. Report split-half human noise ceilings next to every correlation, and set numeric pass thresholds in advance. Budget a small human study: about 200 frontier story pairs with 3 expert raters each. Without it, "checked against human judgment" is not met for the population you actually rank.

**5. Shared method variance.**
Quality, surprise, the value gate, unguessability and the abstracts all come from LLMs reading stories. Novelty is also gated on quality (A) and earned surprise (B), so it is mechanically correlated with both.
*Fix:* run a multitrait-multimethod matrix with discriminant checks against length, slop rate, readability and reference-model perplexity. Merge or drop any axis that correlates above 0.8 with another axis or with length.

**6. Aggregation depends on the model pool.**
Percentiles change whenever a model is added, products of percentiles are not interval-scaled, and an equal-weight mean of correlated axes double-counts the axes that overlap.
*Fix:* scale against a frozen reference set (fixed baseline models plus human anchors). Make the per-axis profile the primary output. If a headline is kept, run a weight-sensitivity analysis showing how stable the ranks are.

**7. Unguessability and fingerprintability drift.**
The guesser panel and the classifier get stronger each release, so scores change while the stories don't. Frontier guessers also reward stories unlike the guessers, not stories unlike human work.
*Fix:* freeze and version both, and re-score all models whenever either changes.

## What's missing

- **Reliability study:** regenerate and rejudge, then report Kendall's tau of the model rankings, ICC per axis, Krippendorff's alpha across judge families, and agreement between reader families.
- **Test equating:** rotating and private prompts break comparisons between releases. Keep a fixed anchor set of prompts and link versions with IRT.
- **Generation controls:** "default temperature" is not comparable across vendors, and many reasoning models fix it. Record reasoning effort and the system prompt, and set a policy for refusals and truncation.
- **Pairing design:** say whether all pairs, sampled pairs or adaptive pairs are compared, within the same prompt only.
- **Anchor protocol:** human anchors must answer the same prompts, or they don't test "rewards AI polish".
- **Test of the reader-model assumption:** compare reader-model predictions with human continuation predictions on about 50 stories.

## What to cut or simplify

- Defer the long track and the length curve until the flash track passes the reliability gates.
- Drop novelty items 4-6 (trope PMI, transformational, insight). Each adds an unvalidated extraction step. Keep nearest-neighbor distance and unguessability.
- Fold belief change and coping into the judge rubric.
- Make fingerprintability diagnostic only.
- Replace score products (earned surprise, Creative Novelty) with threshold gates or a 2D Pareto report.
- Reduce the Arena correlation to a single sentence.

## Specific changes to DESIGN.md

1. **Section 3:** use held-out IRT selection that keeps floor items. Use at least 40 prompts, or justify 25 with a power calculation.
2. **Section 4:** state the temperature and reasoning settings for each model, and the refusal policy.
3. **Section 5A:** specify the pairing design, a fixed judge panel with judge random effects, BT style and length covariates, and a position-swap gate.
4. **Section 5B:** replace the product with surprise conditioned on postdictability above a threshold, and add the human-prediction check.
5. **Section 6.3:** freeze and version the guesser panel.
6. **Section 7:** use a hierarchical bootstrap, scale against a frozen reference, make the profile primary, and add weight sensitivity.
7. **Section 9:** add stratified analyses, noise ceilings, preregistered thresholds, a test-retest study, and the frontier human study.
8. **Section 10:** after the pilot, add "reliability and power analysis" and gate every later step on it.
