= Reproducing this

Code, prompts and result summaries are in the repository. See `research/leads.md` for E63–78. Run `bash scripts/replay_leads.sh public` with the public data. Blind tests also need private packets. The repository excludes raw stories and judgments.

#block(fill: luma(246), inset: 9pt, radius: 3pt, width: 100%)[
#set text(8.8pt)
```
storybench all runs/cross-test.yaml          # write, judge, read, report
storybench faceoff --start 250 --n 100 --methods ours,v2,generic
storybench sabotage --methods ours,v2        # broken-story test for the judge
storybench validate-pairs plotholes --methods v2,generic,direct
storybench judge-test run --cached-only      # every judge test, one page
storybench validate-continuity               # plot holes in single stories
storybench validate-grid judge --pool main   # one factor weakened at a time
storybench validate-planted judge hint       # hints, twists and decoys in plain stories
storybench validate-meaning judge arc        # is a character's change earned?
storybench validate-arena report             # against 295 public votes
storybench validate-current CLONE            # current models against people's scores
storybench validate-table CLONE              # holds together, originality and its placebo
scripts/fetch_data.sh passages               # public files for E42–46
storybench validate-passages interest        # order, reader preferences and engagement
storybench validate-passages repetition      # repeat samples and different-prompt control
storybench validate-passages plot-style      # when plot and style labels disagree
storybench validate-passages reader-link     # three different human readers
storybench validate-passages plot-fit        # hold out prompts across both releases
storybench validate-turns report             # E47–48 from saved blind packets
storybench validate-turns report --implicit  # E49–50 from a separate set
python -m storybench.validate.trajectory report   # E51–53 from saved packets and LitBench
python -m storybench.validate.routes report       # E54–56, including simulated continuation
storybench vote-humans                       # blind page: human or model story?
storybench vote-page runs/cross-test.yaml    # blind page for human readers
python paper/build.py                        # this document
```
]

#bibliography("refs.bib", title: "References", style: "harvard-cite-them-right")

#heading(numbering: none)[Change log]

- *Version 1, 22 December 2026.* First version. Covers the experiments of 5–6 December (validation, style swap, polish trap, readers, novelty, model comparison) and of 22 December (judge prompts on unused LitBench pairs, broken-story test for the judge).
- *Version 2, 22 December 2026.* Second literature survey and positioning. New tests on public data: model-written pairs, plot holes, a single-story continuity check, earned surprise in human and model stories, agreement with StoryScope's labels, and two reader versions against human ratings of endings. H3 lowered from supported to partly; H8 from untested to open; H9 and H10 added.
- *Version 2.1, 22 December 2026.* No new model calls. Judge tests packaged as one command. Length checked as a cause of the human-against-AI gap on endings: it may explain part of it. Ranking on StoryScope stories cancelled because of unequal lengths.
- *Version 3, 23 December 2026.* Earned surprise retested on whole stories and dropped as a headline measure. H4 lowered from partly to rejected, H9 from supported to mixed.
- *Version 4, 23 December 2026.* Originality: the question it rests on passes its first test and becomes a measure of its own. H11 added.
- *Version 5, 23 December 2026.* Pull and Payoff tested and dropped. The factor grid: goal and humor pass. The judge compared with people on human and model stories, and with corrected and reworded copies. A small overlap between LitBench test sets corrected; no conclusion changes. H12 to H14 added.
- *Version 6, 23 December 2026.* Five tests from the theory of cognitive and experiential interest: threat and oddity, hint and twist, solvable uncertainty, life themes, personal interest. A payoff question looked good on 100 pairs and failed its confirmation. H15 to H17 added.
- *Version 7, 23 December 2026.* Character arcs, symbols and takeaways. Earned change passes every test of the instrument but does not predict votes. First trial of learned weights. H18 added.
- *Version 8, 24 December 2026.* 295 public votes on stories by models of 2025: no measure surely beats length, no sign of favouring Claude, learned weights do not help. Arcs fail on literary stories; takeaways do not predict votes and are dropped. The New Yorker comparison repeated without paragraph breaks. H19 and H20 added.
- *Version 9, 24 December 2026.* Our judge against a simple question and a rubric on the same votes: no difference shown. H21 added.
- *Version 10, 24 December 2026.* The judge ranks models of 2024 much as people do at equal length (371 new pairs). The pilot ranking of current models contradicts people's scores and is withdrawn as a result. H22 added.
- *Version 11, 24 December 2026.* 23 current models judged on public stories: the judge follows people's scores (0.75), as does another benchmark. Both underrate Google's models.
- *Version 12, 26 December 2026.* Two more scores on 23 current models. Holds together passes on 920 fresh stories, narrowly. Originality fails a placebo and is withdrawn; H11 rejected, H23 added.
- *Version 13, 27 December 2026.* E42–46 test subject order, surprise across readers and repeated material across samples. A repetition signal survives in summaries, but style confounds plot similarity. H24 and H25 added.
- *Version 14, 27 December 2026.* E47–50 test decisions, motives, consequences and open questions in new microfiction. Separate writing and reading sessions use a single model family.
- *Version 15, 27 December 2026.* E51–53 separate writers from readers across model families, distinguish an immediate hurdle from a larger goal and check two predictions against Reddit votes.
- *Version 16, 27 December 2026.* E54–56 test lasting consequences, deadlines and the choices of two simulated readers at four points in a story.
- *Version 17, 27 December 2026.* E56G–62 add a third reader, shared puzzles, conflicting accounts and two fresh checks against votes.
- *Version 18, 27 December 2026.* Cliffhangers, implied costs, plot search and 800 human comparisons. E67–68 remain open.
