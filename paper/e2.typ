#let r = yaml("results.yaml")
A judge of storytelling must notice when a story stops working. We took 20 human-written stories and broke each one without using a model: we shuffled its paragraphs, replaced its last third with the end of an unrelated story, or cut the last third off. The judge then compared each story with its own broken copy. In shuffled and cut copies every sentence is the author's own, so prose cannot decide it. We predicted in advance that the intact story should win at least 0.90 of the time.

#figure(image("figures/sabotage.svg", width: 84%), caption: [How often the intact story beats its broken copy†. 20 stories, both orders, Claude Sonnet 5.5.]) <sab>

Both prompts met the prediction on every test, and both average 0.97. The misses are informative. All the failures on replaced endings come from three of the 20 stories, where the unrelated ending happened to read as a twist. In one, a lost heir's panic gives way to a stranger's joke about paperwork. The judge noted that the ending "abandons the premise", then still preferred it for its comic voice. An accidental twist can pass for an earned one. This is the same weakness, in a milder form, that sank the belief-tracking measure below.

The test has limits. These breaks are crude, a removed ending also makes a story shorter, and passing shows that the judge sees gross damage, not that it can rank two good stories.
