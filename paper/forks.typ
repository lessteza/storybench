#let r = yaml("results.yaml").forks
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.86em)
#show figure: set block(above: 1.2em, below: 1.2em)

*E56G. A third reader.* On the same 128 choices as @routes, Gemini Helium High agreed 72.7% with Opus and 78.5% with Codex. The frozen formula predicted 39.8% of its choices. We stopped Google calls to conserve subscription quota. The reverse pass for E56G and Helium readings for E57 and E58 remain open. We fixed this partial coverage before E57 and E58 judgments.

*E57. Same opening, different events.* Opus and Gemini Hydrogen High each wrote 16 openings with a goal and two ways to achieve it. Opus and Codex chose between possible next passages, in both orders. Closing a route beat a self-contained detail in 124/128 readings, the primary comparison. A new mystery about a character beat the detail 128 times and the closed route 124 times. The events differed. We used the last finding to design E60.

*E60. Same surprise, different evidence.* After each of those 32 mysteries, Opus added either a clue, an explanation or a pause that moved the action along. Codex identified the three versions separately in every set. All kept both routes open and stayed within a factor of 1.25 in length. Each check required 24/32 sets.

#figure(caption: [Choosing the first option. We resampled whole openings for 90% intervals. Consistency means choosing the same text after a swap. Both readers always chose a passage.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Comparison*], [*Codex*], [*Opus*], [*Pooled share*], [*Consistency*]), thin,
  ..r.mystery.map(row => row.map(x => [#x])).flatten(), rule))

The clue beat the explanation on 28 openings, split two and lost two. This passed the primary test of 60%, a lower bound above 50%, a majority by reader and opening author, and 75% consistency. A delay alone split evenly. The readers made simulated decisions without having to read another page.

*E61–62. Independent fiction.* We stopped three fifths into 64 fresh LitBench training pairs @litbench. Codex scored each story for an open character question, clues and stakes. The score predicted 56.6% of Opus choices (49.6–63.3). It separated only 40 pairs. We required 60% and 48 pairs. Opus's own picks agreed 62.1% with upvotes. We tested this secondary result on the next 128 prompts.

#figure(caption: [E62. Agreement with votes on complete posts. Each prompt contains both orders. A pass earns half. The longer excerpt scored 52.7%. Differences are percentage points.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Reader*], [*Vote agreement*], [*Choices*], [*Consistency*], [*Lead over length*]), thin,
  ..r.votes.map(row => row.map(x => [#x])).flatten(), rule))

Only Opus passed. Both had to reach 60% with a lower bound above 50%, beat length and reach 75% on coverage and consistency. The readers agreed with each other 76.1% of the time. All four readings chose the same text on 77 prompts. That choice agreed with votes on 50.

Both public samples used pairs within 15 minutes of each other and within a factor of 1.25 in length. The later post always won, a consequence of selection. Neither reader saw timestamps or votes. We froze the choices before opening the vote labels. We have no human continuation decisions.

*E58–59. When to withhold judgment.* Codex identified all 48 cases where the absent ending left the comparison uncertain. It rejected all 16 early changes of motive. We kept two conflicting endings visible and changed which account the record supported, including neither. On the same 16 settings, both models got all 192 judgments right, including 64 abstentions. The exact 90% lower bound on complete families is 83%. Explicit testimony leaves little ambiguity.
