#let r = yaml("results.yaml").passages
#let num(x, d: 3) = {
  let parts = str(calc.round(calc.abs(x), digits: d)).split(".")
  let frac = parts.at(1, default: "")
  parts.first() + "." + frac + "0" * (d - frac.len())
}
#let signed(x, d: 3) = (if x < 0 { "−" } else if x > 0 { "+" } else { "" }) + num(x, d: d)
#let ci(v, d: 3) = [#signed(v.first(), d: d) (#signed(v.at(1), d: d) to #signed(v.last(), d: d))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))

Our five local tests used existing ratings and a fixed sentence encoder (all-MiniLM-L6-v2).

*Order and attention.* We measured how subjects return across eight sections of a story. We fitted the weights on 2,336 pairs of human stories from LitBench @litbench in five folds, holding out entire prompts. Adding order to length, paragraphing, sentence length, dialogue, vocabulary and average similarity raised agreement from #num(r.preference.first()) to #num(r.preference.last()). The change in log loss was inconclusive at #ci(r.loss_change, d: 4). The order component favored intact stories over shuffled middles #num(r.intact.first()) of the time and over borrowed endings #num(r.intact.last()) of the time. We required 0.75 on each.

On 1,023 eligible HANNA stories @hanna, order barely correlated with mean engagement after controlling for writer, prompt and log length. The partial correlation was #ci(r.engagement).

*Whose surprise?* Each of the 1,056 HANNA stories had three readers. Each rated surprise, coherence and engagement. We took one rating from each. We used all six assignments and the same controls, then compared this to one reader rating all three.

#figure(caption: [Change in engagement per standard deviation of surprise. Ratings are centered within each reader. High coherence is one standard deviation above the mean. Intervals resample prompts.], table(columns: (1fr, auto, auto), rule,
  table.header([], [*Three readers*], [*One reader*]), thin,
  ..r.surprise.map(x => ([#x.first()], ci(x.at(1)), ci(x.last()))).flatten(), rule)) <who>

At high coherence the relation nearly vanishes across readers. The interaction, #ci(r.interaction), runs opposite to our prediction. Personal taste, a general impression affecting several ratings or noisy ratings could explain the difference. These associations do not establish causation.

*Does a writer repeat itself?* Four models wrote two stories each for 44 prompts @samestories. We compared each model's two samples with stories by the other three models. Similarity is the cosine between mean sentence vectors.

The same writer's advantage was #signed(r.same, d: 4) on the same brief and #signed(r.placebo, d: 4) across briefs. The difference, #ci(r.gap, d: 4), exceeded all 2,000 random pairings. In our six-brief pilot the gap was #signed(r.pilot, d: 4) before a plain rewrite and #signed(r.plain, d: 4) after. Comparing Claude's summary of one story's central idea with GPT's of another, then reversing the summarizers, gave #ci(r.summaries, d: 4).

*What repeats remains open.* On 332 comparisons where the released GPT-5 plot and style choices differed, the encoder more often matched style. A second rule learned to predict plot using ten features, including changes between story quarters and overlap in wording. It improved on those conflicts but lost ground on retellings.

#figure(caption: [Agreement with the plot choice, the two readers or the known source @twicetold. The first two rows hold out writing prompts. The last two transfer to a separate collection.], table(columns: (1fr, auto, auto, auto, auto), rule,
  table.header([*Test*], [*Items*], [*Encoder*], [*Learned*], [*Change*]), thin,
  ..r.comparison.map(x => ([#x.first()], [#x.at(1)], num(x.at(2)), num(x.at(3)), ci(x.last()))).flatten(), rule)) <local-comparisons>

The encoder missed the 0.90 requirement on same-author rivals by one item (33 of 37). The learned rule missed both retelling requirements. For the human comparison, 36 of 37 prompt groups linked by identical model texts had different identifiers across releases. We excluded both identifiers from training and all unassigned groups for three unresolved items. No exact stories crossed folds. We keep repetition as a research question and leave originality out of the ranking.
