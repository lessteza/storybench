#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#figure(caption: [Hypotheses and where they stand.], table(columns: (auto, 1fr, auto, 1.15fr), rule,
  table.header([], [*Hypothesis*], [*Status*], [*Evidence*]), thin,
  [H1], [A language model judge can match human story preferences about as well as the best published untrained judges.], [Supported], [0.76 on 100 unused LitBench pairs; published best is 0.73. Human-written stories only.],
  [H2], [The judge responds to the story, not to its prose.], [Partly], [Ranking survives a style swap, but polished clichés still win about a third of the time.],
  [H3], [The judge notices when a story's structure is broken.], [Supported], [Intact stories win 0.97 overall. Weakest on replaced endings.],
  [H4], [Reinterpretation, once verified, captures something about storytelling that plain ratings miss.], [Partly], [Falls to near zero on broken stories. Modest link to human-rated surprise (+0.21).],
  [H5], [Surprise computed from a reader's predictions tracks interest.], [Rejected], [Shuffled stories score higher than real ones. No link to human ratings.],
  [H6], [Judges do not favour their own model family.], [Supported], [Same result from both judges (155 and 156 of 216). Two families tested.],
  [H7], [Rarity of the central idea, above a quality bar, separates models in a way quality alone does not.], [Early], [Works mechanically. Only 12 stories per prompt.],
  [H8], [The benchmark's ranking of current models matches what human readers prefer.], [*Untested*], [Needs human votes on model-written stories.],
  rule)) <hyp>
