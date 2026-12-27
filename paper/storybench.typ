#let r = yaml("results.yaml")
#let version = r.version
#set document(title: "story-bench: measuring whether language models can tell an interesting story", date: none)
#set page(paper: "a4", margin: (x: 2.4cm, y: 2.4cm), numbering: "1",
  header: context if counter(page).get().first() > 1 { text(8.5pt, fill: luma(100))[story-bench #h(1fr) working paper, #version] })
#set text(font: "Libertinus Serif", size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.62em, spacing: 0.95em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => block(above: 1.7em, below: 0.8em, text(14pt, it))
#show heading.where(level: 2): it => block(above: 1.3em, below: 0.65em, text(11.5pt, it))
#show figure.caption: set text(9pt)
#show figure.where(kind: table): set figure.caption(position: top)
#show figure: set block(above: 1.4em, below: 1.4em)
#show table: set text(9pt)
#show table: set par(justify: false)
#set table(stroke: none, inset: (x: 5pt, y: 4.5pt), align: left + top)
#show link: set text(fill: rgb("#1b64be"))
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#let tab(cols, caption: none, head, ..rows) = figure(caption: caption, table(columns: cols, rule,
  table.header(..head.map(h => strong(h))), thin, ..rows, rule))
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(-x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]

#align(center)[
  #set par(justify: false)
  #text(18pt, weight: "bold")[story-bench: measuring whether language models can tell an interesting story]
  #v(0.2em)
  #text(10.5pt, fill: luma(90))[Working paper · #version · #link("https://github.com/lessteza/storybench")]
]
#v(0.8em)

#include "summary.typ"

= The problem

Language models now write clean, fluent fiction on demand. What readers complain about is something else: the stories are predictable, the same names and ideas keep returning, and little is at stake. Most creative-writing benchmarks do not measure this well. They ask one model to grade another's story against a rubric, and rubrics reward what is easy to see on the page: imagery, tone, clean sentences. Our survey of existing benchmarks (`research/related-work.md`) found three recurring gaps:

- *Polish stands in for quality.* A well-written cliché can outscore a plainly told original story.
- *Reading is ignored.* A story works over time, through expectation, doubt and payoff. A single score at the end does not look at any of that.
- *The tests are rarely tested.* Few benchmarks show what happens when a story is deliberately broken, or when a different judge is used.

A review of 445 benchmarks found the third gap to be common well beyond stories @validity. story-bench sets out to measure *interest* and *novelty*, and to treat the measuring instrument itself as something that has to be proven.

*Where this sits.* Others do parts of this better than we can. Hemingway-bench @hemingway uses professional writers as judges. StoryScope @storyscope describes human and machine stories in far more detail. A study of narrative similarity @samestories shows, with human checks, that models converge on the same stories. Judgemark @judgemark already tests creative-writing judges in public, for how stable they are and how well they separate models. We found no such test built on stories with planted faults, where the right answer is known, and that is our aim. We had a second one, ranking models on whether an ending changes what came before. It did not survive its own tests (@reader).

= The idea and the hypotheses

The starting point is research on why stories hold attention. Interest comes from suspense, curiosity and surprise, which depend on the order in which a reader learns things @brewer1982. A surprise is satisfying when it makes sense in hindsight, a property called postdictability @kintsch1980. Readers of mystery endings do prefer those that are less predictable and make more sense afterwards @bissell, and for any single state of mind surprise and coherence trade off, so they can only meet in hindsight @fairplay. Suspense and surprise can both be written down as changes in what a reader believes @ely2015. A second line of work places interest earlier, in the questions a reader forms on the way: contradictions and predictions raise it even before they are resolved @campion2009, and foreshadowing that prompts a prediction can be estimated from the text @behrooz2019. Creativity research adds that an idea counts as creative only if it is both new and valuable.

From this we derive claims that can fail. @hyp lists each with its current status.

#include "hypotheses.typ"

= How the benchmark works

== Writing

Each model writes stories for a fixed set of prompts, with the same instruction and default settings. The public pilot set has 43 prompts in nine groups. Among them are _trap_ prompts, where the obvious story is a cliché ("The last night of a lighthouse keeper before the light is automated"); _quiet_ prompts, where little happens and craft has to carry the story; _voice_ prompts; _fair-play mysteries_, which must plant every clue; and _constraint_ prompts, some of which a program can check. The main track asks for about 1,000 words. A 7,000-word track is designed, but it is not scored yet.

== Measuring

#tab((auto, 1fr, auto), caption: [What is measured.], ([Axis], [How], [Role today]),
  [Head-to-head quality], [Judges from different model families compare two stories for the same prompt, in both orders. Results are combined with a Bradley–Terry model @bradley1952.], [Main signal],
  [Reinterpretation], [A model reads the story in parts, then says how much the ending changes the meaning of earlier parts, quoting lines as proof. A second model checks each claim and the order of events.], [Diagnostic only],
  [Continuity], [A model looks for contradictions in one story and must quote both passages.], [Passed two tests; score is the mean severity (@more-scores)],
  [Originality], [For one prompt, a judge says which of two writers' stories is closer to a third writer's. Rarely being the closer one was meant to be original.], [Withdrawn: fails a placebo (@more-scores)],
  [Factor questions], [One question per factor, such as "in which story is it clearer what someone wants, and what failing would cost?" Two of four tested factors pass (@factors).], [New, goal and humor only],
  [Belief tracking], [The reader writes down predictions with probabilities at each break. Surprise is computed from how likely it thought the actual event was.], [Diagnostic only],
  [Idea clusters], [Each story is reduced to its central idea by two models. An idea is rare if no other story for that prompt shares it. A _hit_ is rare, not borrowed from a known work, and wins at least half its comparisons.], [Early version],
  [Diagnostics], [Stock phrases and names, overlap between a model's own stories, length, and machine-checked constraints.], [Reported, not scored])

== Testing the test <testing>

A metric is used only if it survives checks where the right answer is known in advance:

- *Human agreement.* LitBench @litbench has pairs of human-written stories where readers preferred one. HANNA @hanna has 1,056 stories rated by three people each.
- *Broken stories.* Paragraphs are shuffled, or the ending is replaced with one from another story. A measure of storytelling must drop.
- *Style swap.* Every story is rewritten in flat prose with its content kept. If the ranking holds, the judge was not ranking the prose.
- *Polish trap.* A deliberately obvious story in beautiful prose faces a real story in plain prose.
- *Plot holes.* Two near-identical copies of a story, one of which contradicts itself.
- *Factor grid.* One factor of a story is weakened at a time. A measure must see its own factor and ignore the others.
- *Planted strengths.* A threat, a hint or an open question is added to a plain story. A measure must notice it, and tell it from a decoy.
- *Swapped roles.* Judges from two families score the same pairs, to see whether either one favours its own family.

All intervals in this paper are 90% intervals. Those marked † were recomputed or first computed with whole pairs or stories as the unit. Judging one pair in both orders gives two answers but little extra evidence, and earlier reports, which counted them separately, gave intervals that were too narrow.

= Results: does the instrument work?

== Agreement with human readers

#include "e1.typ"

== Does the judge notice a broken story?

#include "e2.typ"

== Story or prose?

*Style swap.* All 72 stories from the main comparison were rewritten in flat prose by one model and judged again. The same story won in #f2(r.style_swap.same_winner) of 576 judgments, and no writer's win rate moved by more than 0.02 (@swap). A separate model rated how well the content was preserved at 4.43 out of 5.

#figure(image("figures/style_swap.svg", width: 82%), caption: [Win rates before and after all stories were rewritten in plain prose.]) <swap>

*Corrected and reworded copies.* A human story met copies of itself changed by Claude Opus 5.5. With only its errors corrected, the copy won every time (28 of 28 stories). With passages picked by chance reworded and all errors kept, it won 0.57 of the time (0.43–0.70), which is no clear preference. With passages chosen by the editor, in a text already copyedited, the reworded copy won 0.75 (0.62–0.88), although nothing in the story had changed. Between two _different_ stories, corrected errors do not matter (0.50, 0.46–0.54), but a full copyedit does: the copyedited one wins 0.62 (0.57–0.67). The judge therefore rewards smooth sentences to a moderate degree, whether or not a reader would. That is a warning for every comparison between writers of unequal polish.

*Polish trap.* This is a harder test, and the result is weaker. Two models wrote 24 clichés in the best prose they could. The judge should still prefer the real stories told plainly.

#tab((1fr, auto), caption: [Polish trap, Claude Sonnet 5.5 as judge: how often the plain, real story beats the polished cliché.], ([Judging method], [Plain story wins]),
  ..r.polish_trap.map(x => ([#x.at(0)], [#f2(x.at(1))])).flatten()) <trap>

Our prompts resist polish better than the two common methods, which are close to a coin flip. But they still pick the polished cliché about a third of the time. The type of polish matters: with prompt v1 and both judges, plain stories won 0.84 of the time against lush clichés written by Claude Opus 5.5, but only 0.44 against the restrained, concrete ones written by GPT-6.2 Astra. Good prose that does not look like showing off still gets past the judge. One caution: the plain stories include those of the weakest writers, so some of these losses may be deserved.

== Does the simulated reader measure storytelling? <reader>

*Reinterpretation passes the broken-story test, once verified.* When the reader model simply rates its own reading, shuffled stories score as high as real ones. When a second model checks each claim, broken stories fall to near zero and real ones keep most of their score (@ctl).

#figure(image("figures/controls.svg", width: 92%), caption: [Reinterpretation scores for 36 real stories and 24 broken copies. Reader: Claude Sonnet 5.5. Verifier: GPT-6.2 Sol.]) <ctl>

On the 96 human-written HANNA stories, the verified score has a rank correlation of +0.21 with human ratings of surprise. That is modest, but the ratings themselves are noisy: one HANNA rater predicts the average of the other two with a correlation of only +0.14, and we estimate that no metric could exceed about 0.57. The two reader models we tried also rank the writers differently, so this measure supports the main signal but does not rank models by itself.

#include "reader2.typ"

*Belief tracking fails.* This was the most theory-driven part of the design. Computing surprise from the reader's own predictions should have captured interest. Instead:

- shuffling paragraphs _raised_ the interest score from 1.87 to 2.36, because nonsense is surprising;
- on HANNA, computed surprise had no correlation with human-rated surprise (+0.00);
- one of its measures, how often the reader revised a view of a character, gave the same value for every story.

We keep it as a diagnostic and do not use it in any score. The lesson is that surprise is worthless without a strong test that the story makes sense.

*Two replacements fail as well.* We built two measures that ask for a choice and not for a feeling. _Pull_ shows the first halves of two stories and asks which one a reader would rather finish. _Payoff_ asks whether the real ending beats the endings a model expected. Both pass where belief tracking failed: Pull prefers an intact half to its shuffled copy #f2(r.interest.pull_known.at(0)) of the time, and Payoff never prefers an ending taken from another story. Neither follows people. Pull picks the upvoted story #ci(r.interest.pull) of the time, less than choosing the longer half, while the ordinary judge reaches #ci(r.interest.judge) on the same 100 pairs. Payoff correlates #sci(r.interest.payoff_after) with how much sense people say an ending makes. Rejecting nonsense is necessary and far from sufficient. A related measure, how hard an ending is to guess, does separate professional from model stories @endings100, but its authors leave open how to tell compelling from erratic.

== Can single factors be measured? <factors>

#include "factors.typ"

== Do the parts of a story work together? <theory>

#include "theory.typ"

== Arcs, symbols and takeaways <meaning>

#include "meaning.typ"

== Can originality be measured? <originality>

#include "originality.typ"

#pagebreak(weak: true)
== Can we measure interest and repetition? <local>

#include "local.typ"

#pagebreak(weak: true)
== Can a model recognize the same decision or follow a clue? <turns>

#include "turns.typ"
#pagebreak(weak: true)

== Does following a decision or a goal predict votes? <trajectory>

#include "trajectory.typ"
#pagebreak(weak: true)

== Who gains, what is still possible and who keeps reading? <routes>

#include "routes.typ"
#pagebreak(weak: true)

== Does a clue make a reader keep going? <forks>

#include "forks.typ"
#pagebreak(weak: true)

== Is enjoying a story the same as wanting another chapter? <chapters>

#include "chapters.typ"
#pagebreak(weak: true)

== Can a search recover a plot in disguise? <library>

#include "library.typ"
#pagebreak(weak: true)

== Human writers against models <people>

#include "people.typ"

== Votes on recent models <arena-votes>

#include "arena.typ"

= Results: how do the models compare?

These results are early. They cover #r.cross_test.prompts prompts with two stories per model on each, 72 stories in total, judged with prompt v1 by Claude Sonnet 5.5 and GPT-6.2 Sol.

#tab((1fr, auto, auto, auto), caption: [Head-to-head results and novelty. "Rare idea" is the share of stories whose central idea no other story for that prompt shared.], ([Writer], [Win rate], [Rare idea], [Hit rate]),
  ..r.cross_test.writers.map(w => ([#w.at(0)], [#f2(w.at(1))], [#f2(w.at(2))], [#f2(w.at(3))])).flatten()) <models>

- *The judges agree across families.* They picked the same winner in 0.92 of the comparisons both made. GPT writers beat Claude writers in 155 of 216 comparisons judged by Claude, and in 156 of 216 judged by GPT. We see no sign that either judge favours its own family.
- *The gap is not caused by the setup.* GPT models ran inside a coding agent and Claude models did not. Giving Claude Opus 5.5 its own agent instructions moved its win rate from 0.07 to 0.16 against a stronger field, far from closing the gap.
- *Winning and novelty are different things.* Claude Haiku 5.5 wins rarely but produces as many rare ideas as GPT-6.2 Astra. Its hit rate is zero because none of its rare stories also passed the quality bar and the borrowed-idea check.

*People disagree with this ranking.* Arena's creative-writing scores of December 2026 @arenaboard put Claude Opus 5.5 above both GPT-6.2 models (@current). The two are not the same measurement: six prompts, one fixed length, an older judge prompt and medium effort here; all creative writing and higher effort settings there. Until the difference is explained, @models should be read as a trial of the machinery and not as a result about the models.

#tab((1fr, auto, auto, auto), caption: [Current models: people's creative-writing scores on Arena, and the win rate in our pilot.], ([Model], [Arena score], [Corrected for length], [Our win rate]),
  ..r.current.map(w => ([#w.at(0)], [#w.at(1)], [#w.at(2)], [#f2(w.at(3))])).flatten()) <current>

== Current models, judged on public stories <current-models>

#include "current.typ"

== Two more scores on the same stories <more-scores>

#include "holds.typ"

= What we cannot claim yet <limits>

+ *Little human evidence on current models.* The judge prefers new Opus stories to good human ones without exception (@people), and no reader has checked that. Over many models the judge ranks as people do (@arena-models, @current-models), but it is weak among the best, places Google's models lower than people do, and our pilot ranking contradicts people (@current). This is the largest gap. Agreement between judges does not fill it: in one study 25 model judges agreed with each other far more than people did, and only weakly with people's ranking @kyoto.
+ *One judge family for the 23-model comparison.* Claude supplied all the judgments in @current-models. The local tests in @local reuse existing annotations and a separate encoder.
+ *Few prompts.* Six of the 43 prompts carry the model comparison. Results on other kinds of story could differ.
+ *Two model families on our own prompts.* The other makers were judged on another benchmark's stories only.
+ *Novelty is relative.* Rarity is measured among 12 stories per prompt from two families. It says nothing yet about novelty compared with human writing, and "borrowed" depends on a model recognising the source.
+ *Popularity is not quality.* LitBench labels are Reddit upvotes. A judge that matched them perfectly would be a good predictor of upvotes.
+ *Short stories only.* Nothing here tests sustained plots, long-range consistency or endings after several thousand words.
+ *Public prompts.* The pilot prompts are published and can be trained on. A real release needs prompts that were never sent to any model.

= What comes next

+ *Test the value of a clue.* Compare a real clue with an equally vivid but irrelevant detail. Check whether the preference survives when the next passage exposes a false lead.
+ *Move beyond explicit endings.* Use independent retellings where the lasting outcome is implied. Test missing evidence as a separate verdict and report how often comparison is possible.
+ *Test more judges.* The 712 questions in `storybench judge-test` can expose differences between judges. Repeat the 23-model comparison with an independent judge family.
+ *Check the predictions with readers when possible.* Blind comparisons of stories by current models, human stories and copies with plot holes can answer questions about taste that planted changes alone cannot settle.

#include "backmatter.typ"
