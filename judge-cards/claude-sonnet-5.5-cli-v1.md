# Judge card: claude-sonnet-5.5-cli, v1

Judge test version 1. Scores are shares of answers that are right, with 90% intervals; 0.50 is guessing.

| Test | Score | Passes | Always picking the longer story | Pairs |
|---|---|---|---|---|
| Agrees with people on human stories | 0.66 (0.58 to 0.73) | yes | 0.55 | 100 |
| Agrees with people on model stories | not run | | | |
| Prefers intact to broken stories | 0.97 (0.93 to 0.99) | yes | 0.69 | 60 |
| Prefers the copy without a plot hole | not run | | | |
| Finds the plot hole when told to look | 0.88 (0.80 to 0.95) | yes | 0.53 | 46 |
| Control: same pairs, hole not visible | not run | | | |

- Broken stories by kind: shuffled 1.00 (1.00 to 1.00), another story's ending 0.90 (0.80 to 0.97), no ending 1.00 (1.00 to 1.00).
- Picks the same story when the order is swapped: 0.92.
- Picks the story shown first: 0.52.
- Picks the longer story where people's choice is known: 0.59.

Passes means: beats both guessing and the longer-story rule (people's choices), above 0.90 (broken stories), or above 0.50 (plot holes), with the whole interval. Test sets: people_human 995af6fae24b, broken 07926484f36d, plotholes_told f4d8cf4bb38b.
