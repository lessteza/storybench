#let r = yaml("results.yaml").routes
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.7em)
#show figure: set block(above: .95em, below: .95em)

We set the rules before Opus 5.5 wrote the stories. GPT-6.2 Sol via Codex read each variant blind in a separate context. We resampled whole families.

*E54. The person who pays.* For each story we described a choice, motive and consequence (@trajectory). We compared this with recording immediate effects, lasting effects and the person affected separately. Fresh readers compared the descriptions. All elements had to match.

#figure(caption: [Matches on planted variants. The two middle rows count errors.], table(columns: (1fr, auto, auto), rule,
  table.header([*Comparison*], [*One consequence*], [*Expanded*]), thin,
  ..r.plots.map(row => row.map(x => [#x])).flatten(), rule))

E54 passed. We required 12 complete sets, 13 retellings, a loss of at most one retelling and a positive lower bound for the drop in false matches. The reduction was 21.9 percentage points (paired 90% interval 12.5–31.3). All seven corrections concerned who gained or lost.

For 32 fresh LitBench prompts @litbench we compared one story with two other responses, then nine including those two. Full matches rose from zero in 64 to one in 281 scorable comparisons. Seven lacked a clear choice. In 97 of 320 stories the reader gave no lasting effect. Unknowns could never establish a match. The single hit has no independent verification.

*E55. What can still happen?* We fixed the opening and failed attempt, varying time and options. Readers inferred a goal from the opening. Fresh contexts assessed the attempt, remaining routes and goal prospects.

#figure(caption: [The first attempt failed in all 96 readings. Estimates refer to achieving the larger goal.], table(columns: (1fr, auto, auto), rule,
  table.header([*What happens next*], [*Goal still open*], [*Mean chance*]), thin,
  ..r.progress.map(row => row.map(x => [#x])).flatten(), rule))

In 14/16 families all six states were correct. In those same families both confirmed options outranked speculation, which beat every blocked option. Each check needed 12 families. Two families treated a late option as viable, the maximum allowed. E55 passed. Giving the author's question produced 15 complete families.

*E56. The next passage.* For each of the same 32 prompts, we selected two stories within 5% of each other in length. At four stops, each model chose a story to keep reading or passed on both. Each decision used a new context. Before these choices, we froze predictions from separate Codex readings. We picked the larger $d dot 4p(1-p) dot (1+m)$ for opening desire $d$, current probability $p$ and latest absolute change $m$ supported by a cited earlier cause. All are fractions. At the opening $m = 0$.

#figure(caption: [Agreement by fifth of the story. The last fifth stayed hidden. Ties or passes get half credit. The final column gives the mean and 90% interval over prompts.], table(columns: (1fr, auto, auto, auto, auto, auto), rule,
  table.header([*Comparison*], [*First*], [*Second*], [*Third*], [*Fourth*], [*All stops*]), thin,
  ..r.choices.map(row => row.map(x => [#x])).flatten(), rule))

E56 failed. We required 75% usable decisions, 60% agreement, a lower bound above 50% and a lead over desire and visible length. Against Opus, the primary reader, the rule trailed both (50.4% and 51.6%). Human continuation remains untested.
