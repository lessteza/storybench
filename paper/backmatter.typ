= Reproducing this

Code, prompts and result summaries are in the repository. Every model call is cached by its exact request, so a finished run can be replayed for free. Stories and raw judgments are not published.

#block(fill: luma(246), inset: 9pt, radius: 3pt, width: 100%)[
#set text(8.8pt)
```
storybench all runs/cross-test.yaml          # write, judge, read, report
storybench faceoff --start 250 --n 100 --methods ours,v2,generic
storybench sabotage --methods ours,v2        # broken-story test for the judge
storybench vote-page runs/cross-test.yaml    # blind page for human readers
python paper/build.py                        # this document
```
]

#bibliography("refs.bib", title: "References", style: "harvard-cite-them-right")

#heading(numbering: none)[Change log]

- *Version 1, 22 December 2026.* First version. Covers the experiments of 5–6 December (validation, style swap, polish trap, readers, novelty, model comparison) and of 22 December (judge prompts on unused LitBench pairs, broken-story test for the judge).
