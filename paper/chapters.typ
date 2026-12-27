#let r = yaml("results.yaml").leads
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.84em)
#show figure: set block(above: 1.15em, below: 1.15em)

*E77. One story, two samples.* Schibler, Hahn and Green @schibler2024 randomly assigned people to an unresolved ending, a protagonist victory or an antagonist victory. Their overall result for desire was known. We reanalyzed the #link("https://osf.io/f4kv5/")[published data] without covariates, separating a question about continuing the series from one explicitly asking about finding out how the story resolves.

#figure(caption: [Chance that a cliffhanger reader rates higher than a reader who saw the protagonist win. Split ties. Resample people within each ending for 90% intervals. Last row in percentage points.], table(columns: (1fr, auto, auto), rule,
  table.header([*Rating*], [*Study 1, 60 vs 72*], [*Study 2, 86 vs 96*]), thin,
  ..r.installment.map(row => row.map(x => [#x])).flatten(), rule))

Continuation and enjoyment moved in opposite directions. Both differences between the two measures cleared zero. Continuation needed 55% with a lower bound over 50% in both samples. Only the second passed. Against an antagonist victory the gap shrank to 0.0 and 1.9 points. We have stated intentions for one story, without observations of subsequent reading.

*E66. One reader over time.* We reanalyzed #link("https://github.com/manuelhopp/pers_homol_data")[ratings] (CC BY-NC 4.0) from 49 people after all 27 chapters of _The Hunger Games_ @hopp2025. Removing reader and chapter averages, curiosity correlated with current interest at +0.42. Its standardized coefficient for next interest fell from +0.093 to −0.017 (−0.076 to +0.042) after controlling current interest. We needed +0.10. The forward estimate also failed to beat the backward one.

*E70. Other readers.* In 1,000 random splits of 24 people per side the median correlation of the groups' chapter interest means was 0.72. With one person per side it fell to 0.10.

#figure(caption: [How often does a change in one group's rating go the same way as the change in the other group's interest? Medians across splits, half credit for ties. Shifts use the same 24 interior steps.], table(columns: (1fr, auto, auto, auto, auto, auto), rule,
  table.header([*First group*], [*26 steps*], [*Middle 90%*], [*One early*], [*Aligned*], [*One late*]), thin,
  ..r.changes.map(row => row.map(x => [#x])).flatten(), rule))

Curiosity just cleared 65%. Its lead over both shifts changed sign across splits, failing the timing test. The ranges describe splits of the same readers for one book.

*E71. Held-out chapters.* After seeing E70 we combined surprise and excitement. A ridge regression trained on one group predicted interest changes in the other. We withheld consecutive blocks and every training step touching a test chapter. The median across splits of mean absolute error was 3.10 points out of 100, against 3.21 for either rating alone and 4.05 for predicting no change. Gains missed 5% with positive fifth percentiles. Adding curiosity raised error to 3.25.

*E63. Misleading clues.* Opus and Codex took turns writing an opening and its follow-ups. A clue can support the first explanation, point to another, prove incidental or give way to a separate puzzle. We asked which passage to keep reading, with both orders and a half point for declining both.

#figure(caption: [128 decisions per contrast. Intervals resample all 32 openings.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Comparison*], [*First preferred*], [*90% interval*], [*Opus*], [*Codex*]), thin,
  ..r.choices.map(row => row.map(x => [#x])).flatten(), rule))

The preferences passed. The material missed. Codex recognized all four intended moves in 23 openings, one below target. Eight corrections looked incidental and one seemed to support the first explanation. Both registered tests therefore failed.

*Local reader.* Separate readings with an installed model are in progress. E67 has no scored choices.
