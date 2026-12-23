#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
Several taxonomies list what makes stories interesting @schank1979 @behrooz2019thesis @bae2021. We merged them, with the criteria used in recent story evaluation, into 15 candidate measures (`research/measures.md`). Ratings on a scale cannot validate them. In HANNA, each factor's link with engagement is 0.74 to 1.00 once noise is removed, so they look like one impression under five names; among stories by the same system, two readers agree at only 0.03 to 0.11 on all but relevance.

*The factor grid* tests a measure without ratings. One model takes a human story and weakens a single thing in it, such as what the main character wants, by replacing a few passages. It also makes a control edit of similar size that weakens nothing. A second model answers one question per factor. A measure passes if it sees its own edit, ignores the control and the other edits, and still works when the two sides are _different_ stories.

#figure(caption: [Factor grid, 16 human stories. How often the version that was not weakened wins; 0.50 is chance. Columns say what was weakened. Bold: the measure's own factor.], table(columns: (1fr, auto, auto, auto, auto, auto, auto, auto), rule,
  table.header([*Question*], [*Goal*], [*Inner life*], [*Humor*], [*Threat*], [*Control*], [*Different stories*], [*Passes*]), thin,
  ..r.grid.enumerate().map(((i, g)) => ([#g.at(0)], ..range(1, 6).map(k => if k == i + 1 and i < 4 [*#f2(g.at(k))*] else [#f2(g.at(k))]),
    if g.at(6) == none [–] else { ci(g.at(6)) }, [#g.at(7)])).flatten(), rule)) <grid>

Goal and humor pass (@grid). Inner life reacts just as strongly to weakened humor, since in these stories the jokes are often a character's thoughts, and both it and threat miss the control mark of 0.40 by 0.02. A pilot on 14 other stories had an unfair control, and there no measure passed. Humor rests on eight stories.

*Do the two follow readers?* On 100 pairs of human stories with new prompts, the funnier story is the upvoted one #ci(r.factor_people.humor) of the time and the one with clearer stakes #ci(r.factor_people.goal), against #ci(r.factor_people.longer) for the longer story. So humor can count towards a score, provisionally, since its lead over length is not established and Reddit is kind to jokes. Goal is reported as a description only. The two pick the same story 0.53 of the time, so they are separate measures. Neither beats the ordinary judge (#f2(r.interest.judge.at(0))): they explain a verdict, they do not improve it.

*What the ordinary judge rewards.* The last row shows what "which story is better?" responds to. It punishes a weaker goal and lost humor. It does not punish lost inner life: here it even preferred those versions, though in the pilot it was indifferent.
