#let r = yaml("results.yaml").turns
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))

The results in @local led us to test decision making and payoff with controlled edits.

We wrote new microfiction in two rounds. In each round two Codex sessions each wrote twelve plot families and twelve separate families about a payoff. Six other sessions each read one version of every story, without the keys or other versions. We set the rules before scoring each round. We compare readings with the writer's intended answers. Writers and readers share a model family.

*Finding a repeated choice.* In E47 we gave a reader a source and two retellings. Only one kept the decisive choice, motive and consequence. We varied which candidate kept the names and setting and which got the more literary voice. In the hardest comparison, changing the setting preserved the decision while keeping the setting changed it.

#figure(caption: [Correct matches across the 24 E47 families. Each of the first two rows includes both assignments of voice. The encoder is from @local. Ties count half.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Where the match appears*], [*Reader*], [*Shared words*], [*Encoder*]), thin,
  ..r.pairs.map(row => row.map(x => [#x])).flatten(), rule)) <paired-turns>

All 24 families passed all six comparisons. Both similarity rules always chose the familiar setting when the settings differed. This leaves open what happens when there is no correct match to pick.

*One candidate at a time.* In E49 the reader could reject the candidate. In each setting, one version kept all three elements, one changed just the motive and one changed just the consequence. We required at least 18 complete families, eight per writer and 80% accuracy on every version. The reader accepted #r.accepted matches, rejected #r.rejected_motive changes of motive and #r.rejected_result changes of consequence, and passed #r.complete families.

*What was the question?* In E48 and E50 a reader recorded a question from the opening alone. A separate reader checked that it meant what the writer intended. Other readers then saw that recorded question and five lines of story. They had to answer it and select the exact clue and ending. We changed a decisive detail, edited an incidental detail and rotated the middle lines. Only the first change should reverse the answer. Replacing the ending or removing the clue should leave the answer unknown.

#figure(caption: [Payoff tests. Complete families need all six versions right. The last two columns count definite answers when evidence was missing. The last row supplies the writer's question as a separate diagnostic.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Opening and question*], [*Aligned*], [*Complete*], [*Open ending*], [*Clue missing*]), thin,
  ..r.questions.map(row => row.map(x => [#x])).flatten(), rule)) <question-turns>

E48 passed. Fourteen openings included a question mark. In E50 the writer implied the concern and added a distracting detail. The reader selected both evidence lines in #r.evidence resolved cases, yet only ten opening questions matched the key. All ten passed. We required 18, so E50 failed.

Giving a fresh reader the writer's question raised complete accuracy by #r.help_points.first() percentage points (90% interval #r.help_points.at(1) to #r.help_points.last()). This also removes the penalty for asking a different question. For instance, a reader wanted to know whether a family would escape a valley. The key asked whether the permit covered the first available train. The story can settle one without settling the other.

*Limits.* A family is the unit of evidence. For 24 successes in 24 families the exact 90% lower bound is 0.88. These stories were designed to have a particular reading. Recognizing that reading cannot establish which stories people enjoy or how often a writer repeats a plot in ordinary use.
