#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(-x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
Our first judge prompt (v1) asked five literary questions, about voice and subtext among others. On 150 LitBench pairs with a GPT-6.2 Sol judge it did clearly worse than simply asking "which is better?" (0.64 against 0.76). It was over-rewarding literary choices. We wrote v2, which asks about attention, payoff and the strength of the idea, and tells the judge not to reward polish.

v2 looked better on the pairs used to choose it, but about the same as v1 on an earlier test set (0.74 against 0.73), and that set overlapped with the pairs used to diagnose v1. So we fixed a decision rule in writing (`research/plan-2026-12-22.md`) and ran both prompts on 100 pairs we believed unused.

#figure(image("figures/judges.svg", width: 84%), caption: [Agreement with human preferences on 100 LitBench pairs not used before†. Judge: Claude Sonnet 5.5, both orders.]) <fresh>

v2 beats v1 by 0.10 (interval 0.04 to 0.16)† and is now the default. It is level with the generic question: the difference is −0.02 (−0.07 to +0.04)†. That matters because the generic question is much easier to fool with polish (@trap). v2 therefore keeps the human agreement of the simple question and gives up less to pretty prose. v2 is also the most consistent when the order of the stories is reversed, giving the same winner for 0.95 of pairs.

*Correction.* These 100 pairs were not all new: 2 had been used to choose the prompt, and 25 share a prompt with an earlier test set. On the other 75, v2 scores 0.78 (0.70–0.85) and v1 0.63 (0.54–0.72). On 100 further pairs whose prompts no test had touched, v2 again agrees with readers #ci(r.interest.judge).

Two notes. The best untrained judge in the LitBench paper reached 0.73 and trained judges 0.78, but on the full test set, so the comparison is loose. And two of the 100 pairs had been judged once with v2 in a software check before the plan was written.

*Stories written by models.* All of that concerns human writing. WritingPreferenceBench @wpb pairs two model-written texts and records which one trained annotators preferred. It is described as length-matched, but in its 345 English fiction pairs the longer story wins #f2(r.model_stories.longer_all) of the time, so a judge that only counted words would look good. We kept the 91 pairs of similar length, where always picking the longer one scores #f2(r.model_stories.longer).

On these, v2 agrees with people #ci(r.model_stories.methods.v2) of the time and the generic question #ci(r.model_stories.methods.generic). v2 meets the bar we set in advance, an interval above the length baseline, by less than 0.01. Compared pair by pair with the length rule, its lead is #sci(r.model_stories.v2_minus_longer), which includes zero. This is our first human evidence on model-written stories. It points the right way and is weak.
