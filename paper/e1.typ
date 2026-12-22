#let r = yaml("results.yaml")
Our first judge prompt (v1) asked five literary questions, about voice and subtext among others. On 150 LitBench pairs with a GPT-6.2 Sol judge it did clearly worse than simply asking "which is better?" (0.64 against 0.76). It was over-rewarding literary choices. We wrote v2, which asks about attention, payoff and the strength of the idea, and tells the judge not to reward polish.

v2 looked better on the pairs used to choose it, but about the same as v1 on an earlier test set (0.74 against 0.73), and that set overlapped with the pairs used to diagnose v1. So we fixed a decision rule in writing (`research/plan-2026-12-22.md`) and ran both prompts on 100 unused pairs.

#figure(image("figures/judges.svg", width: 84%), caption: [Agreement with human preferences on 100 LitBench pairs not used before†. Judge: Claude Sonnet 5.5, both orders.]) <fresh>

v2 beats v1 by 0.10 (interval 0.04 to 0.16)† and is now the default. It is level with the generic question: the difference is −0.02 (−0.07 to +0.04)†. That matters because the generic question is much easier to fool with polish (@trap). v2 therefore keeps the human agreement of the simple question and gives up less to pretty prose. v2 is also the most consistent when the order of the stories is reversed, giving the same winner for 0.95 of pairs.

Two notes. The best untrained judge in the LitBench paper reached 0.73 and trained judges 0.78, but on the full test set, so the comparison is loose. And two of the 100 pairs had been judged once with v2 in a software check before the plan was written.
