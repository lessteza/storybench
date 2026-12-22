#let r = yaml("results.yaml")
#block(fill: rgb("#f3f6fb"), inset: 12pt, radius: 4pt, width: 100%)[
*Summary.* Story benchmarks for language models tend to reward polished prose. story-bench tries to measure what readers actually come for: interest, earned surprise and fresh ideas. It compares stories head to head with judges from different model families, simulates a reader's experience, and measures how rare each story's idea is. Every metric must first pass tests with known answers.

*What holds up.* On unused human-labelled pairs, our revised judge prompt agrees with readers 0.76 of the time, against 0.66 for our first prompt. It prefers intact stories to broken copies 0.97 of the time. Rankings survive rewriting every story in plain prose.

*What does not.* A theory-based measure of surprise failed: it rewards nonsense. The judge still falls for a polished cliché about one time in three.

*What is missing.* Nobody has yet checked these judgments against human readers of current models' stories. Until then, the model ranking here (GPT-6.2 Astra and Sol ahead of the Claude 5.5 models, on six prompts) is a statement about what current judges prefer.
]
