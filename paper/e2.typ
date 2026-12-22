#let r = yaml("results.yaml")
#let f2(x) = { let s = str(calc.round(x, digits: 2)); if not s.contains(".") { s += "." }; let d = s.split(".").at(1).len(); s + "0" * (2 - d) }
#let ci(v) = [#f2(v.at(0)) (#f2(v.at(1))–#f2(v.at(2)))]
#let sd(x) = if x < 0 [−#f2(-x)] else [+#f2(x)]
#let sci(v) = [#sd(v.at(0)) (#sd(v.at(1)) to #sd(v.at(2)))]
A judge of storytelling must notice when a story stops working. We took 20 human-written stories and broke each one without using a model: we shuffled its paragraphs, replaced its last third with the end of an unrelated story, or cut the last third off. The judge then compared each story with its own broken copy. In shuffled and cut copies every sentence is the author's own, so prose cannot decide it. We predicted in advance that the intact story should win at least 0.90 of the time.

#figure(image("figures/sabotage.svg", width: 84%), caption: [How often the intact story beats its broken copy†. 20 stories, both orders, Claude Sonnet 5.5.]) <sab>

Both prompts met the prediction on every test, and both average 0.97. The misses are informative. All the failures on replaced endings come from three of the 20 stories, where the unrelated ending happened to read as a twist. In one, a lost heir's panic gives way to a stranger's joke about paperwork. The judge noted that the ending "abandons the premise", then still preferred it for its comic voice. An accidental twist can pass for an earned one. This is the same weakness, in a milder form, that sank the belief-tracking measure below.

The test has limits. These breaks are crude, a removed ending also makes a story shorter, and passing shows that the judge sees gross damage, not that it can rank two good stories.

*A harder break: one plot hole.* FlawedFictions @flawed has pairs of near-identical stories in which one copy contradicts itself. In one pair, two lovers agree to meet an hour before sunset, and later she asks why he failed to come at dawn; in the other copy they agreed on dawn. We ran 46 such pairs.

#figure(image("figures/plotholes.svg", width: 84%), caption: [The judge can find a plot hole but does not choose by it. 46 pairs, both orders, Claude Sonnet 5.5.]) <holes>

Told that one copy has a contradiction, the judge finds it #f2(r.plotholes.direct.at(0)) of the time. Asked which story is better, it is at chance with our prompt and below chance with the generic one (@holes). Its reasons often name the contradiction and then choose that copy for its prose.

Wording explains much of this. The flawed copy usually keeps the author's sentences, where the intact copy has a model's rewrite. On 13 pairs we could cut both copies off before the contradiction shows. The intact copy then won even less often, so revealing the hole moved the choice in the right direction, by #sci(r.plotholes.hole_effect.v2) for v2 and #sci(r.plotholes.hole_effect.generic) for the generic question. The judge weighs story logic, but wording weighs more. Whether human readers would choose differently on these pairs is not known.

*A separate check does better.* We then asked a different question, one story at a time: does this story contradict itself, and can you quote both passages? Only contradictions with both quotes in the text count. The flawed copy scored worse than its twin #ci(r.continuity.flawed_worse) of the time, with ties counted as half. A serious contradiction was reported in #f2(r.continuity.serious_flawed.at(0)) of flawed stories and #f2(r.continuity.serious_intact.at(0)) of intact ones. It misses many holes but rarely accuses a sound story, so it suits comparing models over many stories. Continuity therefore becomes a measure of its own.
