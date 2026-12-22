#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#let e = r.earned_surprise
*Is it worth measuring?* StoryScope @storyscope released labels for 304 story features on stories by people and by five models. We combined two of them, with the definition fixed in advance: a story has _earned surprise_ if its reveal gives several earlier scenes new meaning and was foreshadowed.

#figure(caption: [Share of stories by source, 10,178 prompts with all six stories. Labels by StoryScope. "Deep reframing" was added after seeing the data.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Writer*], [*Earned surprise*], [*Deep reframing*], [*Foreshadowed*]), thin,
  ..range(6).map(i => ([#e.sources.at(i)], [#f2(e.earned.at(i))], [#f2(e.deep.at(i))], [#f2(e.planted.at(i))])).flatten(), rule)) <earned>

Human stories lead the best model by #ci(e.earned_gap): a real difference, and a small one. It comes from depth. Models foreshadow more than people do, but their reveals change less of what came before. Two cautions: another model made the labels, and the human stories are published pieces from which the prompts were written back.

*Does our reader measure the same thing?* On 60 of those stories, the reader's own rating has a rank correlation of #ci(r.storyscope_link.raw) with StoryScope's label. After verification it falls to #ci(r.storyscope_link.verified), below the bar we had set. The verifier accepted a quote in only nine of the 60 stories, so nearly every score is zero. The plain rating cannot be used instead, because it is the one that shuffled stories fool.
