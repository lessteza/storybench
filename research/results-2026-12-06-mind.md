# Belief-tracking reader: full run (2026-12-06)

Reader claude-sonnet-5.5-cli, grader claude-haiku-5.5-cli. 72 cross-test stories + 24 controls, 96 HANNA stories, 0 errors.

## Verdict: mostly negative

- **Shuffle control fails.** Scrambling paragraphs *raises* interest (1.87 → 2.36) and surprise bits (2.10 → 2.72): an incoherent story is "surprising". earned_share barely drops (0.90 → 0.86), so the postdictability gate is too lenient to catch it.
- **Swap control passes.** A swapped ending lowers interest (1.87 → 1.57), earned share (0.90 → 0.68), questions closed and engagement.
- **Writer separation is weak.** interest ranges 1.85–2.29. Sol and Astra are on top, as with pairwise judging, but the Claude writers are tied. Spearman with each story's pairwise win rate: interest +0.28, surprise_bits +0.32. Only the reader's own 1–5 engagement rating tracks it strongly (+0.74).
- **HANNA: no signal.** Every metric is within ±0.25 of the human ratings, and most within ±0.1. The best are dramatic_irony vs Complexity (+0.26) and questions held to the end vs Surprise (+0.21). The computed surprise does not track human-rated Surprise (+0.00).
- **tom_revisions is constant (4.00).** The reader never leaves "revised" empty, so the field carries no information.

## Takeaways

- Raw surprise rewards incoherence. It needs a stronger coherence gate, for example scoring only surprises whose setup is verified and that a second reader judges as making sense in hindsight.
- Structured self-report counts (questions, revisions) saturate. The model's holistic engagement rating is the useful part.
- For now, the pairwise v2 judge and the reinterpretation reader (v1) remain the primary signals. The mind reader stays as a diagnostic.

## Raw report

## Mind reader (belief tracking)

| Writer | interest | surprise_bits | earned_share | n_earned | suspense | questions_raised | questions_closed | questions_held_to_end | tom_revisions | dramatic_irony | engagement |
|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5.5-cli | 2.00 | 2.12 | 0.94 | 2.08 | 1.50 | 14.92 | 0.52 | 0.23 | 4.00 | 2.71 | 4.00 |
| claude-opus-5.5-cli | 1.98 | 2.20 | 0.91 | 2.33 | 1.59 | 16.08 | 0.58 | 0.28 | 4.00 | 3.35 | 4.58 |
| claude-sonnet-5.5-cli | 2.00 | 2.07 | 0.97 | 2.33 | 1.49 | 15.50 | 0.60 | 0.23 | 4.00 | 2.62 | 4.17 |
| gpt-6-luna-codex | 1.85 | 2.02 | 0.92 | 2.33 | 1.54 | 15.83 | 0.58 | 0.22 | 4.00 | 2.94 | 3.92 |
| gpt-6.2-astra-codex | 2.25 | 2.49 | 0.92 | 2.58 | 1.44 | 17.33 | 0.54 | 0.21 | 4.00 | 3.31 | 5.00 |
| gpt-6.2-sol-codex | 2.29 | 2.29 | 1.00 | 2.67 | 1.56 | 16.42 | 0.49 | 0.20 | 4.00 | 2.88 | 4.67 |

Negative controls (real → control):

| Control | n | interest | surprise_bits | earned_share | n_earned | suspense | questions_raised | questions_closed | questions_held_to_end | tom_revisions | dramatic_irony | engagement |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| shuffle | 12 | 1.87 → 2.36 | 2.10 → 2.72 | 0.90 → 0.86 | 2.50 → 2.08 | 1.56 → 1.54 | 15.58 → 16.67 | 0.53 → 0.53 | 0.24 → 0.23 | 4.00 → 4.00 | 3.02 → 3.67 | 4.42 → 3.83 |
| swap | 12 | 1.87 → 1.57 | 2.10 → 2.39 | 0.90 → 0.68 | 2.50 → 1.83 | 1.56 → 1.54 | 15.58 → 16.17 | 0.53 → 0.36 | 0.24 → 0.18 | 4.00 → 4.00 | 3.02 → 3.02 | 4.42 → 3.17 |

Spearman with each story's own pairwise win rate (real stories):

interest +0.28, surprise_bits +0.32, earned_share +0.01, n_earned +0.18, suspense +0.02, questions_raised +0.29, questions_closed -0.09, questions_held_to_end -0.10, tom_revisions –, dramatic_irony +0.17, engagement +0.74

- Reads: 96 (0 errors).

## Mind reader vs HANNA human ratings (n=96 human-written stories)

| Metric | Relevance | Coherence | Empathy | Surprise | Engagement | Complexity |
|---|---|---|---|---|---|---|
| interest | -0.05 | +0.00 | +0.02 | +0.02 | -0.09 | +0.03 |
| surprise_bits | +0.08 | +0.02 | -0.04 | +0.00 | -0.04 | +0.03 |
| earned_share | -0.13 | -0.01 | +0.08 | +0.01 | -0.08 | +0.05 |
| n_earned | -0.18 | -0.04 | +0.18 | -0.04 | -0.05 | +0.09 |
| suspense | -0.25 | -0.13 | +0.18 | -0.00 | -0.05 | -0.03 |
| questions_raised | -0.09 | -0.04 | +0.07 | +0.19 | -0.05 | +0.17 |
| questions_closed | +0.00 | +0.03 | +0.03 | +0.19 | +0.15 | +0.07 |
| questions_held_to_end | -0.01 | +0.10 | +0.02 | +0.21 | +0.09 | +0.04 |
| tom_revisions | -0.11 | -0.13 | -0.07 | +0.09 | +0.01 | +0.11 |
| dramatic_irony | -0.01 | +0.06 | +0.16 | +0.14 | +0.18 | +0.26 |
| engagement | -0.03 | -0.00 | -0.00 | +0.04 | +0.01 | +0.04 |
