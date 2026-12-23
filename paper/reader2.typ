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

#let sd(x) = if x < 0 [−#f2(-x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
#let n = r.endings
*Does it match what people feel?* We rewrote the reader so it can name up to three earlier lines whose meaning changed, each still checked by a second model. We then tested both versions on 90 endings of 30 mystery openings, each rated by four people @bissell. The main target was fixed in advance: endings rated hard to predict and sensible afterwards.

#figure(caption: [Rank correlation with human ratings, comparing only endings of the same opening.], table(columns: (1fr, auto, auto), rule,
  table.header([*Score*], [*Earned surprise*], [*Voted most surprising*]), thin,
  [Verified, one line (old)], sci(n.v1.earned), sci(n.v1.vote),
  [Verified, up to three lines (new)], sci(n.v2.earned), sci(n.v2.vote),
  [Plain surprise rating], sci(n.surprise.earned), sci(n.surprise.vote), rule)) <endings>

The answer is no, or not yet. One person's ratings follow the other three with a correlation of only #sd(n.rater), so the target is noisy, but our scores do not come near even that. By our own rule the measure cannot be a headline. The new version narrowly met the rule for replacing the old one, and none of 30 shuffled stories got a line past the checker.

*A last chance, and the end of it.* One unplanned result kept the idea alive: the new reader found #f2(n.human_lines) changed lines in human endings and #f2(n.ai_lines) in the AI endings of the same openings, a gap of #sci(n.lines_gap). But the human author had also written every opening. So we set up a fair version and fixed the rule first: 30 upvoted human stories against one new Claude Opus 5.5 story each, same prompt, same length, each writer writing the whole story. If the interval included zero, the measure would be dropped.

#let w = r.whole
Human stories had #f2(w.human) accepted lines and AI stories #f2(w.ai). The gap is #sci(w.gap), where we had predicted +0.40. The measure is dropped as a headline and kept as a diagnostic. The earlier gap probably came from who wrote the opening, or from the older model that wrote those endings; this test changed both, so it cannot say which.

A warning came with it. The same reader rated the AI stories well above the upvoted human ones for coherence (#f2(w.coherence.at(0)) against #f2(w.coherence.at(1))) and enjoyment (#f2(w.engagement.at(0)) against #f2(w.engagement.at(1))). Reader and writer are both Claude models. Whether people would agree is unknown, so these ratings are not used in any score.
