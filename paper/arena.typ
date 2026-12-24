#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Arena published 135,634 votes from 2025, with the texts @arena140k. By fixed rules we kept the pairs in which someone asked for a short story, both answers had 200 to 2,000 words and one won: 295 pairs by models of spring and summer 2025, one vote each. The rules for passing were written down before scoring.

#figure(caption: [Agreement with Arena votes on 295 story pairs. Always picking the longer story agrees 0.62 (0.57–0.67) of the time.], table(columns: (1fr, auto, auto), rule,
  table.header([*Question*], [*Agrees with the vote*], [*Minus the longer story*]), thin,
  ..r.arena.map(h => ([#h.at(0)], ci(h.at(1)), sci(h.at(2)))).flatten(), rule)) <arena>

*Nothing beats length.* The judge is better than chance but not clearly better than picking the longer story (@arena). On the 98 pairs of similar length it agrees with the vote #ci(r.arena_even) of the time (looked at afterwards). It is not wavering: on 0.90 of pairs it gives the same answer in both orders.

*The usual judges do no better, and no worse.* We put two common designs to the same pairs with the same model: a simple question and a rubric in the style of other benchmarks, not a copy of one (@judges). The differences from our judge are −0.01 (−0.04 to +0.02) and 0.00 (−0.04 to +0.05). How the judge is asked hardly matters for predicting these votes. What sets our prompt apart is that it falls for polish less often, and votes do not test that.

#figure(caption: [Three ways of judging, one model, the same 295 votes. The right column has the 98 pairs whose lengths are within 1.25 times of each other.], table(columns: (1fr, auto, auto), rule,
  table.header([*Judge*], [*All pairs*], [*Similar length*]), thin,
  ..r.judges.map(h => ([#h.at(0)], ci(h.at(1)), ci(h.at(2)))).flatten(), rule)) <judges>

*No sign of favouring its own family.* Where one of the two stories is by Claude (96 pairs), people pick it 0.60 of the time and the judge 0.58.

*Learned weights.* We fitted weights for judge, length and the four separate questions on these votes and tested them on held-out pairs. The four questions add nothing we can show: 0.62 with them, 0.64 without. So they stay descriptions.

One anonymous vote per pair cannot tell a weak judge from a matter of taste. In a recent study seven readers of close pairs from GPT-5 and others barely agreed with each other (Krippendorff's alpha 0.07), while a model judge preferred the reasoning model in 59 of 60 pairs @zheng2026.

== Does the judge rank models as people do? <arena-models>

A single vote is mostly taste. Arena also publishes a creative-writing score per model from hundreds to thousands of votes, corrected for length and formatting @arenaboard. We took new pairs, 371 from votes of summer 2024 @arena100k, fixed the rules, and compared.

*Yes, at equal length.* With the pull of length taken out, the judge's strengths for 28 models follow people's scores, _r_ = #ci(r.models_2024.r). Among pairs of similar length it picks the story of the model people score higher #ci(r.models_2024.near) of the time. On these pairs it also beats length against the single votes, by #sci(r.models_2024.over_length).

#figure(caption: [How often each picks the story whose model people score higher in creative writing. The 2024 pairs were the test. The 2025 pairs had been looked at before.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([], [*2024*], [*similar length*], [*2025*], [*similar length*]), thin,
  ..r.model_picks.map(h => ([#h.at(0)], ..h.slice(1).map(x => [#f2(x)]))).flatten(), rule)) <picks>

*The judge follows the crowd better than one voter does,* by #sci(r.models_2024.over_voter) over both sets (looked at afterwards). So the low agreement with single votes says as much about single votes as about the judge.

*It is not better than the usual designs here either.* On the 2025 pairs the simple question reaches 0.72 and the rubric 0.74, against 0.72 for ours.

People's scores cover all creative writing, not only stories, and come from visitors of a chat site, not from trained readers.
