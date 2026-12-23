#let r = yaml("results.yaml")
#let f2(x) = if x == none [–] else { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
The tests so far mostly damage a story. Here we plant something in a plain one and ask whether the judge responds as theory and earlier human studies say. A model wrote 16 uneventful stories and the passages planted in them. Every version has passages of similar length in the same places.

*Oddity.* In a study with animated shapes @behrooz2018, people preferred a threat to plain movement, were nearly indifferent to odd events alone, and liked the two together best. The judge orders the planted versions the same way, with one large difference: an odd event alone beats an ordinary scene every time (@planted). Shapes are not prose, and our plain stories are dull by design, so the size of the gap is uncertain. The direction is a warning: a story can buy its way up with incident.

#figure(caption: [How often the first-named version is found more interesting. People: animations, 60 per row @behrooz2018. Judge: 16 written stories, each version compared with a different story.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Comparison*], [*People*], [*Judge, interest*], [*Judge, usual question*]), thin,
  ..r.planted.map(p => ([#p.at(0)], [#f2(p.at(1))], [#f2(p.at(2))], [#f2(p.at(3))])).flatten(), rule)) <planted>

*Hint and twist.* A hint that pays off should beat an equally curious detail that leads nowhere. Across different stories it does so only #ci(r.payoff.decoy_interest) of the time. We then built a question that must quote an early line and the later line that gives it a new meaning. On planted hints it was right every time. On 100 human pairs it agreed with readers #ci(r.payoff.explore), our best result for a single question. It did not last. On 100 fresh pairs it scored #ci(r.payoff.confirm), with a lead over the longer story of only #sci(r.payoff.lead), and it preferred intact stories to shuffled ones just #ci(r.payoff.shuffled) of the time. In a real story the judge can nearly always find some pair to quote. The question is not scored.

*Uncertainty.* Theory says an open question holds a reader if its source is clear and it seems solvable @campion2009 @behrooz2019thesis. The judge prefers to read on after a clear question over a vague unease (#ci(r.solvable.vague)). Whether the question can be answered matters less (#ci(r.solvable.unsolvable)).

*Life themes.* StoryScope's labels @storyscope cover about 10,000 prompts, each with one human and five model stories. Models heal, learn and make up where people lose and want (@themes). People are more varied in what is at stake, in basic plot and in how relationships go, but not in themes overall. The prompts were drawn from the human stories, which should pull the models towards them, and a model made the labels. We report this and never score it.

#figure(caption: [Share of stories, about 10,000 prompts. Our count from StoryScope's labels @storyscope.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*In the story*], [*People*], [*Five models, mean*], [*Claude Sonnet 4.6*]), thin,
  ..r.themes.map(t => ([#t.at(0)], [#f2(t.at(1))], [#f2(t.at(2))], [#f2(t.at(3))])).flatten(), rule)) <themes>

*Personal interest.* If a topic suits one reader more than others, a reader who liked one story on a premise should like the next one on it too. In HANNA and in Psychological Depth @psychdepth there is no trace of this (correlation +0.01 and −0.04). Those readers never said what matters to them, so a new voting page asks.
