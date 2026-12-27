#let r = yaml("results.yaml").leads
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#set table(inset: (x: 5pt, y: 3pt))
#set par(spacing: 0.84em)
#show figure: set block(above: 1.15em, below: 1.15em)

*E64. Identifying an implied consequence.* Two writers received a shared decision in different settings. The first story named the person who gained or lost. In the second story a later action could indicate either colleague or leave the matter unresolved. Crossing the two explicit endings with all three implied endings gave six comparisons per family.

Both models identified the intended recipient or lack of evidence in all 72 independent checks. Codex then got all six comparisons right in 24/24 families and Opus in 23/24. The exact 90% lower bound for 24/24 is 88.3%. Both withheld judgment on all 48 open cases. Explicit rules in these short stories made the task unusually clear.

*E65. Human rewrites.* TwiceTold @twicetold links 50 originals with human stories written from their outlines. Without a rival candidate, requiring agreement on all five details from @routes gave 43 matches for Opus (90% interval 76–94%) and 24 for Codex (36–60%). Both had to reach 35. They agreed on 56% of linked pairs. A writer working from an outline can change consequential details.

We grouped the 50 links into 25 disjoint pairs of links and crossed them. Both readers rejected all 50 controls. These were easy. Word overlap ranks a linked pair above a crossed one 97.7% of the time.

*E72. Finding a candidate.* Search for each of 32 known retellings among 96 variants from @trajectory and @routes plus 256 human stories. Compare full texts, shared words and earlier Codex accounts of central choices. Each account averages the MiniLM cosines of corresponding actions, motives and consequences. Missing fields receive zero. We used no pair judgments for retrieval.

#figure(caption: [Of 32 targets, how many appear in the first few candidates? The last row instead counts the first story accepted in order. Its limits reflect missing judgments.], table(columns: (1fr, auto, auto, auto, auto, auto), rule,
  table.header([*Maximum candidates*], [*1*], [*3*], [*5*], [*10*], [*20*]), thin,
  ..r.index.map(row => row.map(x => [#x])).flatten(), rule))

The gain over full text at ten was 25 points (90% query interval +6.3 to +43.8). The search missed 27/32 and recovered only ten of sixteen longer stories. It ranked a retelling above every designed near miss in just 8/32 families.

*E73. Checking the list.* Replay the earlier judgments, using the five-field version where available. With ten candidates, 21 targets were sure to be returned. Five missing comparisons left two more possible. Six targets lay outside ten, one was rejected and two were preceded by an accepted candidate. Seven longer stories and fourteen shorter ones were guaranteed, against eight required per set. All queries had a true retelling.

*E74–75. Which plot is closer?* We froze local comparisons on two released SemEval sets @hatzel2026. Human annotators chose between two summaries relative to a third. The test sets were selected for difficulty and share 265 summaries. We also made a subset with no repeated story.

#figure(caption: [Agreement with the human choice. We aligned sentences in order, allowing skips, then reversed each candidate as a control.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Method*], [*A, 400*], [*B, 400*], [*Disjoint, 233*]), thin,
  ..r.comparisons.map(row => row.map(x => [#x])).flatten(), rule))

The gain over reversed order on disjoint triples was 0.4 points (−3.9 to +4.7). When at least two annotators marked the outcome as important, the last third of the summary beat the opening in both sets. Relative to cases with no such marks, the gain was 18.2 points in A but 3.0 in B. Both had to reach five. E68 remains unscored.
