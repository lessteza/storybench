#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Three public sets have people rating human and model stories written for the same prompt @ttcw @psychdepth @confederacy. We asked the judge the same questions.

#figure(caption: [How often the human story wins. The first set was rated by professional writers, the others by ordinary readers. The third rests on five human stories.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Set*], [*Pairs*], [*People*], [*Judge*], [*Difference*]), thin,
  ..r.humans.map(h => ([#h.at(0)], [#h.at(1)], ci(h.at(2)), ci(h.at(3)), sci(h.at(4)))).flatten(), rule)) <humans>

*No lean towards machines, on older models.* We expected the judge to favour model writing. It does the opposite: it prefers human stories far more often than ordinary readers do, and it sides with professional writers every time (@humans).

*Current models are another matter.* Thirty upvoted human stories met a new story by Claude Opus 5.5 for the same prompt. The human story won none of 60 comparisons, and none after its errors were corrected or the whole text copyedited. Against new Opus stories on the same plots, even New Yorker stories win only #ci(r.new_opus) of the time, and hiding the plot from the judge changes nothing. Nor does removing all paragraph breaks from both stories, which the New Yorker texts lack as published (0.12). The judge is a Claude model as well, although the same judge ranks GPT-6.2 stories above Claude's.

So the judge orders writing as _older models, people, newest model_. Professional writers agree with the first step; ordinary readers mostly do not. The second step has no human evidence at all: we know of no public votes that set current models against good human writing. Until there are some, "models now write better stories than people" is a statement about judges.
