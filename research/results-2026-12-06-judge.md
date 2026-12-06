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
- Still to do: GPT judge on v2 (dev + test + trap); switch the main pipeline to v2 and re-judge.
