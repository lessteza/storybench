#let r = yaml("results.yaml")
#block(fill: rgb("#f3f6fb"), inset: 12pt, radius: 4pt, width: 100%)[
*Summary.* Story benchmarks for language models tend to reward polished prose. story-bench tries to measure what readers actually come for: interest, earned surprise and fresh ideas. It compares stories head to head with judges from different model families, simulates a reader's experience, and measures how rare each story's idea is. Every metric must first pass tests with known answers.

*Main finding.* The judge can find a plot hole 0.88 of the time when told to look. Asked only which story is better, it picks the sound copy 0.52 of the time, and 0.39 with the usual question. Wording outweighs story logic. A separate check that must quote both sides of a contradiction does better (0.78), so story logic should be measured on its own.

*What holds up.* On unused human-labelled pairs of human stories, our judge prompt agrees with readers 0.76 of the time. It prefers intact stories to badly broken ones 0.97 of the time. Rankings survive rewriting every story in plain prose. The judge can also tell which of two stories has a plot closer to a third, right on all 87 retellings we tried, which gives us a way to measure originality.

*What does not.* The judge falls for a polished cliché about one time in three. Surprise computed from a reader's predictions rewards nonsense. Our measure of earned surprise is never fooled by shuffled stories, but it does not follow people's ratings of endings, and human stories do not score above a model's when each writes the whole story. We dropped it as a headline measure.

*What is missing.* On stories written by models, agreement with people is 0.68, against 0.59 for always picking the longer story, and that lead could be chance. The model ranking here (GPT-6.2 Astra and Sol ahead of the Claude 5.5 models, on six prompts) shows what current judges prefer, not what readers do.
]
