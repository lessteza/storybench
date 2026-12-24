#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Lech Mazur's short-story benchmark publishes stories by 31 current models on 400 shared briefs, with a ranking made by model judges only @mazur. For 23 of the models people's scores exist. We put 696 pairs of these stories to our judge, one call each, after fixing the rule of @arena-models again.

*Our judge follows people on current models too.* With length taken out, _r_ = #ci(r.e36.ours) over 23 models (interval over models). We had predicted a fail. The other benchmark's ranking does as well on the same models, #ci(r.e36.theirs), and the two agree with each other almost fully (0.98), though theirs rests on 144,028 judgments. Over all 64 of its models that people have scored, its agreement with people is #ci(r.e36.theirs_all).

#figure(caption: [Rank among 23 current models in creative writing: people on Arena (all creative writing, corrected for length), our judge, and the judges of the other benchmark (stories only).], table(columns: (1fr, auto, auto, auto, 1em, 1fr, auto, auto, auto), align: (left, right, right, right, left, left, right, right, right), rule,
  table.header([*Model*], [*People*], [*Ours*], [*Theirs*], [], [*Model*], [*People*], [*Ours*], [*Theirs*]), thin,
  ..range(12).map(i => { let c(k) = if k < r.e36.ranks.len() { r.e36.ranks.at(k).map(x => [#x]) } else { ([], [], [], []) }; (..c(i), [], ..c(i + 12)) }).flatten(), rule)) <ranks>

*Where judges and people part (looked at afterwards).* Both sets of judges place Google's newest models about seven ranks lower than people do (@ranks); without Google our _r_ is 0.84. In the other benchmark's full table, judges also rate OpenAI's models higher than people do, and xAI's lower. This fits the lead of GPT-6.2 in our pilot, but does not prove its cause. Either judges miss something that people like, or people's scores reward things that have little to do with stories.

*Weak at the top.* Among the 12 models that people score highest, _r_ is 0.47. The judge tells strong from weak better than strong from strong.
