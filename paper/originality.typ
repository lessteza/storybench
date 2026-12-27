#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let rule = table.hline(stroke: 0.6pt)
#let thin = table.hline(stroke: 0.3pt + luma(180))
#let c = r.closeness
We first tried to define originality by how rarely other writers tell a similar story on the same prompt. This rests on one question, borrowed from work on narrative similarity @samestories: which of two stories is closer to a third? Before using it we tested it, with the pass rule fixed first. A free rule, picking the candidate that shares more words, was the bar to beat.

#figure(caption: [Share of right answers by Claude Sonnet 5.5 and by the shared-words rule.], table(columns: (1fr, auto, auto, auto), rule,
  table.header([*Test*], [*Judge*], [*Shared words*], [*Questions*]), thin,
  [Closer story chosen by two people who agree @samestories], ci(c.people.at(0)), ci(c.people.at(1)), [35 × 2],
  [A person's retelling over another story by the same AI @twicetold], f2(c.same_prose.at(0).at(0)), ci(c.same_prose.at(1)), [50],
  [The AI story retold over another story by the same person @twicetold], f2(c.same_author.at(0).at(0)), ci(c.same_author.at(1)), [37],
  [A story over its own shuffled copy], ci(c.broken.at(0)), f2(c.broken.at(1).at(0)), [44],
  [Same answer as GPT-5 @samestories], ci(c.gpt5.at(0)), ci(c.gpt5.at(1)), [100], rule)) <closeness>

The judge passed this test. It was right on all 87 retellings, #ci(c.lead) better than counting words. On people's choices its lead over counting words is not established, because 35 triplets are too few. The rival stories in the retelling tests come from other genres, so those tests are easy.

*Damage looks original.* A shuffled copy is almost never the closer one. A writer of broken stories would therefore look highly original, so we also looked at stories that hold together and win at least half their comparisons.

#figure(caption: [How often a writer's story is the closer one, 44 prompts, stories of about 280 words. Our count from GPT-5 judgments released with @samestories. Lower means less often selected as similar.], table(columns: (1fr, auto, auto), rule,
  table.header([*Writer*], [*To another writer's story*], [*To its own other story*]), thin,
  ..c.sameness.map(s => ([#s.at(0)], ci(s.at(1)), ci(s.at(2)))).flatten(), rule)) <sameness>

In @sameness the judge rarely selected a human story as the closer one. It most often matched GPT-5.2 to another sample from that model. Three cautions: GPT-5 was asked about tone and style as well as plot, so some of the human distance may be prose; the models are an older generation; and nobody checked these stories for soundness.

*Later result.* The question works for finding a retold plot, as tested here. It failed when used to rank 23 writers whose stories all differ (@more-scores), so the numbers in @sameness should not be read as originality either until they pass the same placebo.
