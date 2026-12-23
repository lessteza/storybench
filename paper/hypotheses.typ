#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#show figure: set block(breakable: true)
#figure(caption: [Hypotheses and where they stand.], table(columns: (auto, 1fr, auto, 1.15fr), rule,
  table.header([], [*Hypothesis*], [*Status*], [*Evidence*]), thin,
  [H1], [A language model judge can match human story preferences about as well as the best published untrained judges.], [Supported], [0.76 on 100 LitBench pairs, and again 0.76 on 100 more with new prompts; published best is 0.73. Human-written stories only.],
  [H2], [The judge responds to the story, not to its prose.], [Partly], [Ranking survives a style swap, but polished clichés win about a third of the time, and a copyedit lifts a story from 0.50 to 0.62.],
  [H3], [The judge notices when a story's structure is broken.], [Partly], [Gross damage: intact stories win 0.97. One plot hole: 0.52, no better than chance.],
  [H4], [Reinterpretation, once verified, captures something about storytelling that plain ratings miss.], [Rejected], [Falls to near zero on broken stories, but links to human ratings are weak: +0.21 on HANNA, +0.08 on mystery endings.],
  [H5], [Surprise computed from a reader's predictions tracks interest.], [Rejected], [Shuffled stories score higher than real ones. No link to human ratings.],
  [H6], [Judges do not favour their own model family.], [Supported], [Same result from both judges (155 and 156 of 216). Two families tested.],
  [H7], [Rarity of the central idea, above a quality bar, separates models in a way quality alone does not.], [Early], [Works mechanically. Only 12 stories per prompt.],
  [H8], [The benchmark's ranking of current models matches what human readers prefer.], [*Open*], [0.68 on 91 pairs of older models' stories, against 0.59 for picking the longer one. Current models untested.],
  [H9], [Human stories contain more earned surprise than model stories.], [Mixed], [0.73 against 0.69 for the best model by StoryScope's labels. Our own reader finds no human lead (−0.37 lines, interval includes zero).],
  [H10], [Plot holes can be measured in a single story.], [Supported], [Flawed copy scores worse 0.78 of the time. Short stories, one model.],
  [H11], [A judge can compare plots and ignore prose, so originality can be measured.], [Supported], [Right on 87 of 87 retellings; agrees with people 0.80. Easy rivals, one model.],
  [H12], [Interest can be read from a choice between unfinished stories, or from an ending against the expected ones.], [Rejected], [Pull 0.55 and Payoff 0.04 against people, although both reject nonsense.],
  [H13], [Single factors of interest can be measured apart from overall quality.], [Partly], [Goal and humor pass the factor grid; only humor also follows readers (0.61). Inner life and threat do not pass. One judge, 16 stories.],
  [H14], [The judge leans towards model writing.], [*Open*], [Not against models of 2023, where it prefers people more than readers do. Against Claude Opus 5.5 the human story wins 0 of 60.],
  [H15], [The judge weighs oddity and threat as people do.], [Rejected], [Odd events alone beat an ordinary scene 1.00 of the time; people chose them 0.55, in animations.],
  [H16], [Setup and payoff can be measured by quoting both lines.], [Rejected], [Perfect on planted hints, 0.69 then 0.65 with readers, but 0.60 against shuffled copies.],
  [H17], [Models return to fewer life themes than people.], [Partly], [Less varied in 3 of 6 fields. More repair, learning and identity in all.],
  [H18], [Whether a character's path is earned can be measured, and readers prefer it.], [Partly], [Measured: yes, 0.94 on planted stories. Preferred: no sign, 0.54 on upvotes.],
  rule)) <hyp>
