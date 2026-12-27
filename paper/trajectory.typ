#let r = yaml("results.yaml").trajectory
#let p = r.plots
#let g = r.goals
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.78em)

We set the rules before Claude Opus 5.5 wrote the stories. GPT-6.2 Sol read them in fresh contexts without keys or rival versions. Both tests required at least 12 of 16 complete families and separate controls.

*E51. Which choice defines a plot?* Each story had six paragraphs and several decisions (median #p.median words). A reader chose the pivotal paragraph and described the action, motive and consequence. Another reading compared only these accounts. A match required all three elements. The reader picked the writer's pivotal paragraph in #p.exact of 64 stories. It accepted #p.accepted disguised retellings and #p.false_hits near misses, one with a different motive and one with a different consequence. In one error the account preserved an immediate benefit while omitting a later loss.

The reader got both decisions right in #p.correct of #p.families families (90% interval 56–94%). This just passed. We allowed two false matches and one across unrelated briefs. Of 16 independent responses to the same brief, #p.same matched. Across briefs, #p.other matched (exact 90% upper bound 17%).

*E52. Did the odds change?* From each opening the reader chose a desired outcome and a hurdle. It recorded desire and both probabilities. Each subsequent reading estimated the odds and what had been settled. Clearing the hurdle raised the goal's prospects relative to failure in #g.direction of 16 cases. The goal stayed open after success in #g.cleared. On setbacks, only #g.failed readings closed the hurdle while leaving the goal open. In #g.open_both both stayed open, in #g.lost_both both appeared lost. A failed attempt can leave another method available. Missing a deadline can close every route.

The reader agreed with both of the writer's opening questions #g.aligned times, and with the final goal outcome #g.final times. Only #g.joint families passed all requirements together (6–38%). E52 failed despite passing the three controls below.

#figure(caption: [How often the intended version produced more movement. The first two comparisons use just the fourth beat and the third uses the whole story. Each weighted count had to reach 12.], table(columns: (1fr, auto, auto), rule,
  table.header([*Comparison*], [*Raw*], [*Weighted*]), thin,
  ..g.controls.map(row => row.map(x => [#x])).flatten(), rule))

Raw movement sums absolute changes in goal probability. We weighted each by opening desire and uncertainty $4 p (1-p)$ at the previous probability $p$. Changes counted only with a cited earlier cause. The model cited one for every success and no lucky breaks or irrelevant surprises.

*E53. Public votes.* On 64 prompts from the LitBench training release @litbench we hid the votes and compared two stories posted within 15 minutes, with length ratio at most 1.25. We excluded prompts and exact texts from the earlier test release. Each story had five parts. We compared each candidate with two other responses to that prompt. Just one of 256 comparisons matched all three elements.

#figure(caption: [Agreement with Reddit upvotes. Ties earn half. The first two rules needed at least 48 decisions, 60% agreement, a lower bound above 50% and a lead over both length and earlier posting.], table(columns: (1fr, auto, auto, auto, auto, auto), rule,
  table.header([*Prediction*], [*Wins*], [*Ties*], [*Losses*], [*Score*], [*90% interval*]), thin,
  ..r.votes.map(row => row.map(x => [#x])).flatten(), rule))

Neither rule passed. Supported movement led length by 3.1 points (paired interval −12.5 to +18.8). The release selects pairs where the later post won, making the time comparison uninformative. Upvotes measure popularity in a selected sample. These results leave both enjoyment and originality open.
