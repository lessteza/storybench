#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Good stories are often said to have a character who changes, a symbol, and something to take away. Counting these would reward models, which already use more of all three (@presence). So we ask whether each one works.

#figure(caption: [Share of stories, about 10,000 prompts. Our count from StoryScope's labels @storyscope.], table(columns: (1fr, auto, auto), rule,
  table.header([*In the story*], [*People*], [*Five models, mean*]), thin,
  ..r.presence.map(t => ([#t.at(0)], [#f2(t.at(1))], [#f2(t.at(2))])).flatten(), rule)) <presence>

*Earned change.* The judge quotes who a character is, the event that acts on it, and who they are at the end. Code checks that the lines exist and come in that order. On planted stories the judge prefers a change with a cause to the same change after an unrelated event, #ci(r.arc.ring) across different stories. A character who holds firm at a cost also beats one who changes for no reason, #ci(r.arc.firm). It chose an intact human story over its shuffled copy 25 times, and the copy once. No other single-factor measure here behaves as well. Yet it does not say which story readers upvoted: #ci(r.arc.people), the same as picking the longer one. Short stories written for a forum may be the wrong place to look for arcs. We report it as a description.

*Symbols.* A question about objects that return with a new meaning was never wrong when it answered, but it found nothing in 80% of comparisons between human stories and their shuffled copies. We stopped it there.

*Takeaway.* Three simulated readers each write one sentence on what a story says about life, and another call matches the sentences blind, one in eight by chance. They match #ci(r.takeaway.intact) of the time for intact human stories and #ci(r.takeaway.shuffled) for shuffled ones. The gap is real but small, so this mostly measures how clear the theme is. It has not met human votes yet.

*Weights.* The separate scores could be combined with weights learned from votes. In a first trial on 100 pairs, learned weights on four measures reached 0.70 and equal weights 0.62, against 0.76 for the ordinary judge alone. One of the four was already known to do well on these pairs, so 0.70 is generous. In a simulation, about 200 voted pairs put two weights in the right order 0.93 of the time.
