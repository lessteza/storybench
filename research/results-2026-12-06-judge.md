# Judge prompt tuning (2026-12-06, Claude Sonnet judge; GPT columns after Codex quota resets 2026-12-11)

Dev split = LitBench pairs 150–250 (used to choose); test split = pairs 0–100 (run once, after choosing).

| Prompt | LitBench dev | LitBench test | Polish trap (plain real story beats polished cliché) |
|---|---|---|---|
| ours v1 (5 literary questions) | 0.595 | 0.730 | 0.69 |
| **v2 (reader experience + payoff)** | 0.700 | 0.740 | 0.67 |
| v3 (holistic, "judge the story not the sentences") | 0.695 | – | 0.69 |
| generic "which is better?" | 0.715 | 0.785 | 0.52 |
| rubric (13 criteria, per story) | – | 0.750 | 0.45 |

- Chosen: v2 (tied with v3 on dev; v2 keeps per-question diagnostics).
- Trade-off on held-out pairs: v2 agrees with Reddit upvotes about 4–5 points less than the generic
  prompt and on par with the rubric, but picks the fresh idea over polished clichés 0.67 vs 0.52
  (generic) and 0.45 (rubric). The common methods buy their upvote agreement partly by rewarding polish.
- Polish-trap sanity check passed: the rubric rated the clichés higher on prose (7.88 vs 6.79) and
  lower on originality (5.33 vs 6.30).
- GPT judge on v2: done 2026-12-25, see below. Still to do: switch the main pipeline to v2 and re-judge.

## GPT judge (gpt-6.2-sol-codex, 2026-12-25)

LitBench pairs 0–150 in both orders; polish trap with 144 pairs, one alternating order. No call errors.

| Prompt | LitBench (150 pairs) | order consistency | Polish trap |
|---|---|---|---|
| ours v1 | 0.640 | 0.91 | 0.72 |
| **v2** | 0.737 | 0.81 | 0.71 |
| generic | 0.760 | 0.92 | 0.62 |
| rubric | 0.757 | – | 0.55 |

Paired differences for v2 (90% CI; LitBench by pair, trap averaged within each of the 24 clichés):

| v2 minus | LitBench, GPT | Trap, GPT | Trap, Claude |
|---|---|---|---|
| v1 | +0.097 (+0.048 to +0.145) | -0.014 (-0.042 to +0.014) | -0.014 (-0.060 to +0.033) |
| generic | -0.023 (-0.065 to +0.019) | +0.083 (+0.043 to +0.124) | +0.153 (+0.098 to +0.207) |
| rubric | -0.020 (-0.074 to +0.034) | +0.160 (+0.110 to +0.210) | +0.226 (+0.156 to +0.295) |

- The Claude pattern replicates: v2 keeps v1's resistance to polish and beats generic and rubric on the trap.
  With GPT the lead over generic is smaller.
- v2 recovers most of v1's LitBench loss. Its gap to generic is not distinguishable from zero here.
- Not fully held out for GPT: v1's GPT errors on these LitBench pairs informed the design of v2, so 0.737
  may be optimistic. The prompt was selected on the dev split with the Claude judge.
- v2 is more order-sensitive (0.81 vs 0.91), so the main pipeline must keep judging both orders.
- The trap is weaker for GPT: its rubric rates cliché prose only slightly higher (8.96 vs 8.71; originality
  7.25 vs 7.99). GPT-written clichés are harder to beat than Claude-written ones (v2: 0.60 vs 0.82).
