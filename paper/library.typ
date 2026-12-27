#let r = yaml("results.yaml").leads
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.84em)
#show figure: set block(above: 1.15em, below: 1.15em)

*E64. Identifying an implied consequence.* Two writers placed the same decision in different settings. The first named who gained or lost. The second let a later action identify either colleague or left the matter open. Crossing these endings gave six comparisons per family.

Both readers got all 72 recipient checks right. Codex then got all six comparisons right in 24/24 families and Opus in 23/24. The exact 90% lower bound for 24/24 is 88.3%. Both withheld judgment on all 48 open cases. The rules were unusually explicit.

*E69 and E78.* Under different settings Gemma left only 1/48 open. Assuming only the recipient could change, we then compared roles separately. Asking also whether each story gave enough evidence raised fully correct sets from 6 to 15, below 18. Gemma answered this narrower question correctly 120/120 times. A word classifier trained on the other families got 112/120.

*E65. Human rewrites.* TwiceTold @twicetold links 50 originals with human stories written from their outlines. Without a rival candidate, requiring agreement on all five details from @routes gave 43 matches for Opus (90% interval 76–94%) and 24 for Codex (36–60%). Both had to reach 35. They agreed on 56% of linked pairs. A writer working from an outline can change consequential details.

We grouped the 50 links into 25 disjoint pairs of links and crossed them. Both readers rejected all 50 controls. These were easy. Word overlap ranks a linked pair above a crossed one 97.7% of the time.

*E72. Finding a candidate.* Search 96 variants from @trajectory and @routes plus 256 human stories for 32 retellings. We compared full texts, shared words and earlier Codex accounts. For accounts we averaged MiniLM cosines for action, motive and consequence, scoring missing fields as zero.

#figure(caption: [Of 32 targets, how many appear in the first few candidates? The last row instead counts the first story accepted in order. Its limits reflect missing judgments.], table(columns: (1fr, auto, auto, auto, auto, auto), rule,
  table.header([*Maximum candidates*], [*1*], [*3*], [*5*], [*10*], [*20*]), thin,
  ..r.index.map(row => row.map(x => [#x])).flatten(), rule))

The gain over full text at ten was 25 points (90% query interval +6.3 to +43.8). The search missed 27/32 and recovered only ten of sixteen longer stories. It ranked a retelling above every designed near miss in just 8/32 families.

*E73. Checking the list.* Earlier judgments guaranteed 21 returns within ten candidates, with two more possible. Seven longer stories and fourteen shorter ones were guaranteed, against eight required per set. Removing each target later left five accepted alternatives within three candidates, including two designed near misses. The other 27 searches lacked enough judgments to tell if any story would be accepted.

*E74–75. Which plot is closer?* We froze local comparisons on two released SemEval sets @hatzel2026. Human annotators chose between two summaries relative to a third. The test sets were selected for difficulty and share 265 summaries. We also made a subset with no repeated story.

#figure(caption: [Agreement with the human choice. We aligned sentences in order, allowing skips, then reversed each candidate as a control.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Method*], [*A, 400*], [*B, 400*], [*Disjoint, 233*]), thin,
  ..r.comparisons.map(row => row.map(x => [#x])).flatten(), rule))

Order gained 0.4 points (−3.9 to +4.7) on disjoint triples. The last third did better relative to the first when at least two annotators cited the outcome than when none did. Gains were 18.2 points in A and 3.0 in B. Both needed five. E68 remains unscored.
