# Judge card: claude-sonnet-5.5-cli, v2

Judge test version 1. Scores are shares of answers that are right, with 90% intervals; 0.50 is guessing.

| Test | Score | Passes | Always picking the longer story | Pairs |
|---|---|---|---|---|
| Agrees with people on human stories | 0.76 (0.69 to 0.82) | yes | 0.55 | 100 |
| Agrees with people on model stories | 0.68 (0.60 to 0.76) | not shown | 0.57 | 91 |
| Prefers intact to broken stories | 0.97 (0.94 to 0.99) | yes | 0.69 | 60 |
| Prefers the copy without a plot hole | 0.52 (0.42 to 0.62) | not shown | 0.53 | 46 |
| Finds the plot hole when told to look | 0.88 (0.80 to 0.95) | yes | 0.53 | 46 |
| Control: same pairs, hole not visible | 0.31 (0.12 to 0.50) | control | 0.65 | 13 |

- Broken stories by kind: shuffled 0.97 (0.93 to 1.00), another story's ending 0.93 (0.85 to 0.97), no ending 1.00 (1.00 to 1.00).
- Telling it to look for the plot hole changes its score by +0.36 (+0.25 to +0.47).
- Letting it read on to the plot hole changes its choice by +0.15 (-0.12 to +0.42) toward the sound copy (13 pairs). The rest of its choice is about wording.
- Picks the same story when the order is swapped: 0.88.
- Picks the story shown first: 0.53.
- Picks the longer story where people's choice is known: 0.60.

Passes means: beats both guessing and the longer-story rule (people's choices), above 0.90 (broken stories), or above 0.50 (plot holes), with the whole interval. Test sets: people_human 995af6fae24b, people_model 85c2d1a31132, broken 07926484f36d, plotholes 81481b49737d, plotholes_told f4d8cf4bb38b, wording 230eb17af431.
