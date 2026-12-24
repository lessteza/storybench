#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Good stories are often said to have a character who changes, a symbol, and something to take away. Counting these would reward models, which already use more of all three (@presence). So we ask whether each one works.

#figure(caption: [Share of stories, about 10,000 prompts. Our count from StoryScope's labels @storyscope.], table(columns: (1fr, auto, auto), rule,
  table.header([*In the story*], [*People*], [*Five models, mean*]), thin,
  ..r.presence.map(t => ([#t.at(0)], [#f2(t.at(1))], [#f2(t.at(2))])).flatten(), rule)) <presence>

*Earned change.* The judge quotes who a character is, the event that acts on it, and who they are at the end. Code checks that the lines exist and come in that order. On planted stories the judge prefers a change with a cause to the same change after an unrelated event, #ci(r.arc.ring) across different stories. A character who holds firm at a cost also beats one who changes for no reason, #ci(r.arc.firm). It chose an intact human story over its shuffled copy 25 times, and the copy once. Yet it does not say which story readers upvoted: #ci(r.arc.people), the same as picking the longer one.

In literary stories it goes wrong. Expert writers answered a question on character development for New Yorker stories and three models' stories on the same plots @ttcw. Where they differ, the measure sides with them #ci(r.arc.experts) of the time, the ordinary judge 0.76. Its reasons say that in the New Yorker story "no event acts on a specific trait". It finds arcs one can point at and misses quiet ones. We report it as a description of short, plain stories only.

*Symbols.* A question about objects that return with a new meaning was never wrong when it answered, but it found nothing in 80% of comparisons between short human stories and their shuffled copies. On New Yorker stories it answered more often (0.54), was again always right, and agreed with experts' answers on subtext #ci(r.symbol_experts) of the time. That test was easy: each pair set a New Yorker story against a model of 2023, and the ordinary judge got all of them.

*Takeaway.* Three simulated readers each write one sentence on what a story says about life, and another call matches the sentences blind, one in eight by chance. They match #ci(r.takeaway.intact) of the time for intact human stories and #ci(r.takeaway.shuffled) for shuffled ones. On 48 pairs with votes, the story with the clearer takeaway was the upvoted one #ci(r.takeaway.people) of the time. Nearly every story has a takeaway, so having one does not set a story apart. We dropped it.

*Hints again.* A second model now checked each pair of lines the payoff question had quoted (@theory). That helped against shuffled stories (0.82 of answers right) but not enough against stories with another story's ending (0.73; we required 0.80).
