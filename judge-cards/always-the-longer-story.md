# Judge card: always the longer story

Judge test version 1. Scores are shares of answers that are right, with 90% intervals; 0.50 is guessing.

| Test | Score | Passes | Always picking the longer story | Pairs |
|---|---|---|---|---|
| Agrees with people on human stories | 0.55 (0.47 to 0.62) | not shown | 0.55 | 100 |
| Agrees with people on model stories | 0.57 (0.48 to 0.67) | not shown | 0.57 | 91 |
| Prefers intact to broken stories | 0.69 (0.63 to 0.75) | no | 0.69 | 60 |
| Prefers the copy without a plot hole | 0.53 (0.41 to 0.65) | not shown | 0.53 | 46 |
| Finds the plot hole when told to look | 0.53 (0.41 to 0.65) | not shown | 0.53 | 46 |
| Control: same pairs, hole not visible | 0.65 (0.46 to 0.85) | control | 0.65 | 13 |

- Broken stories by kind: shuffled 0.50 (0.50 to 0.50), another story's ending 0.57 (0.40 to 0.75), no ending 1.00 (1.00 to 1.00).
- Telling it to look for the plot hole changes its score by +0.00 (+0.00 to +0.00).
- Letting it read on to the plot hole changes its choice by +0.00 (+0.00 to +0.00) toward the sound copy (13 pairs). The rest of its choice is about wording.
- Picks the same story when the order is swapped: 1.00.
- Picks the story shown first: 0.50.
- Picks the longer story where people's choice is known: 1.00.

Passes means: beats both guessing and the longer-story rule (people's choices), above 0.90 (broken stories), or above 0.50 (plot holes), with the whole interval. Test sets: people_human 995af6fae24b, people_model 85c2d1a31132, broken 07926484f36d, plotholes 81481b49737d, plotholes_told f4d8cf4bb38b, wording 230eb17af431.
