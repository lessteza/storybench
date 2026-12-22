# Judge card: claude-sonnet-5.5-cli, generic

Judge test version 1. Scores are shares of answers that are right, with 90% intervals; 0.50 is guessing.

| Test | Score | Passes | Always picking the longer story | Pairs |
|---|---|---|---|---|
| Agrees with people on human stories | 0.77 (0.70 to 0.83) | yes | 0.55 | 100 |
| Agrees with people on model stories | 0.66 (0.57 to 0.73) | not shown | 0.57 | 91 |
| Prefers intact to broken stories | not run | | | |
| Prefers the copy without a plot hole | 0.39 (0.28 to 0.50) | not shown | 0.53 | 46 |
| Finds the plot hole when told to look | 0.88 (0.80 to 0.95) | yes | 0.53 | 46 |
| Control: same pairs, hole not visible | 0.08 (0.00 to 0.15) | control | 0.65 | 13 |

- Telling it to look for the plot hole changes its score by +0.49 (+0.37 to +0.60).
- Letting it read on to the plot hole changes its choice by +0.19 (+0.04 to +0.39) toward the sound copy (13 pairs). The rest of its choice is about wording.
- Picks the same story when the order is swapped: 0.88.
- Picks the story shown first: 0.54.
- Picks the longer story where people's choice is known: 0.62.

Passes means: beats both guessing and the longer-story rule (people's choices), above 0.90 (broken stories), or above 0.50 (plot holes), with the whole interval. Test sets: people_human 995af6fae24b, people_model 85c2d1a31132, plotholes 81481b49737d, plotholes_told f4d8cf4bb38b, wording 230eb17af431.
