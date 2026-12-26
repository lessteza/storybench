#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(calc.abs(x), digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
A score earns a place beside the overall judge only if it separates models reliably (random halves of the briefs, at least 0.70) and is not the judge's ranking again (correlation with the judge's strengths, corrected for unreliability, below 0.80 in size). We fixed both rules first and tried two scores on the stories of @current-models.

*Holds together: passes on the second try.* The share of stories with a serious contradiction failed (reliability 0.45 over 920 stories): only 74 had one. The mean severity of each story's worst contradiction, a second look there, was then tested on 920 fresh stories and passed: reliability 0.87, corrected correlation with the judge −0.79. The second number is barely inside the line.

#figure(caption: [Holds together: mean severity of the worst contradiction, 0 (none) to 5, over 80 stories per model. Lower is better. Rows follow the judge's ranking.], table(columns: (1fr, auto, auto, auto, 0.6em, 1fr, auto, auto, auto), align: (left, right, right, right, left, left, right, right, right), rule,
  table.header([*Model*], [*People*], [*Judge*], [*Severity*], [], [*Model*], [*People*], [*Judge*], [*Severity*]), thin,
  ..range(12).map(i => { let c(k) = if k < r.e37.holds.len() { let h = r.e37.holds.at(k); ([#h.at(0)], [#h.at(1)], [#h.at(2)], ci(h.slice(3))) } else { ([], [], [], []) }; (..c(i), [], ..c(i + 12)) }).flatten(), rule)) <holds>

*It may see something the judge misses (looked at afterwards).* Models with fewer contradictions score higher with people, _r_ = −0.74, and with the judge's strength held equal the link remains, #sci(r.e37.partial). Google's four models hold together better than their neighbours in the judge's ranking, which accounts for part of the gap in @current-models but not most of it. Adding this score to the judge raises agreement with people from 0.75 to 0.79, a gain that is not established. Small slips are rough evidence: of 14 we read, about 8 were fair. The score compares models and should not be used against one story.

*Originality: withdrawn.* Asked which of two stories is closer to a third (@originality), the judge separated models very reliably (0.92), and strong models came out closer to the others, the opposite of what we predicted. So we asked again with a placebo: the same two candidates, but a reference that answers another brief.

#figure(caption: [How often the candidate by the stronger model is called closer to the reference.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Reference by*], [*Same brief*], [*Another brief (placebo)*], [*Difference*]), thin,
  [One of the 7 strongest models], ..r.e37.placebo_strong.slice(0, 2).map(ci), sci(r.e37.placebo_strong.at(2)),
  [One of the 7 weakest models], ..r.e37.placebo_weak.slice(0, 2).map(ci), sci(r.e37.placebo_weak.at(2)), rule)) <placebo>

We needed a difference of 0.10 and got 0.05. The judge leans to the stronger writer's story even when the reference answers another brief. Either it is drawn to better writing, or strong models tell similar stories whatever the brief; we cannot separate the two, and the score does not measure what we claimed. Had we skipped the placebo, we would have reported that the best models tell the same stories. Any benchmark that ranks writers by judged similarity needs this check. Subtracting the placebo may repair the score (reliability 0.63 so far); that needs a test of its own.
