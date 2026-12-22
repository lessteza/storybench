# The judge test

Most story benchmarks use a language model as the judge. This tests the judge, on 712 questions with known answers:

| Test | Question behind it |
|---|---|
| People, human stories | Does it choose what readers chose? (100 LitBench pairs) |
| People, model stories | The same, when both stories are by models of similar length (91 WritingPreferenceBench pairs) |
| Broken stories | Does it prefer a story to its shuffled, end-swapped or cut-off copy? (60 pairs) |
| Plot holes | Does it prefer the copy that does not contradict itself? (46 FlawedFictions pairs) |
| Plot holes, told to look | Can it find the contradiction at all? |
| Control | The same pairs cut off before the contradiction shows. What is left is taste in wording (13 pairs) |

[Judgemark](https://github.com/EQ-bench/Judgemark-v2) asks whether a judge is stable and can tell models apart. This asks
whether it is right.

## Test your own judge

```bash
pip install -e '.[validate]' && scripts/fetch_data.sh judge     # three public datasets
storybench judge-test export questions.jsonl                    # no answers inside
# answer each question with {"id": "...", "winner": "A"} (or "B" or "tie"), one per line
storybench judge-test score answers.jsonl --name "my judge"
```

Each line has `prompt`, `a`, `b` and `task`. For `"task": "find_contradiction"` send the ready-made `instruction` instead
of your own question.

Or test a prompt on a model from `registry/`:

```bash
storybench judge-test run --judge claude-sonnet-5.5-cli --template my_prompt.txt --dry-run   # counts calls, makes none
storybench judge-test run --judge claude-sonnet-5.5-cli --suites plotholes,plotholes_told    # a smaller run
storybench judge-test compare judge-cards/*.json
```

A set with fewer than 95% of its questions answered shows no score. Scores weigh each prompt or story equally, and
intervals (90%) resample them. There is no single overall number: a judge can fail one test and pass the rest, and which one
matters depends on what it is used for.

## Results so far

| Judge | Agrees with people on human stories | Agrees with people on model stories | Prefers intact to broken stories | Prefers the copy without a plot hole | Finds the plot hole when told to look |
|---|---|---|---|---|---|
| always the longer story | 0.55 (0.47 to 0.62) | 0.57 (0.48 to 0.67) | 0.69 (0.63 to 0.75) | 0.53 (0.41 to 0.65) | 0.53 (0.41 to 0.65) |
| claude-sonnet-5.5-cli, generic | 0.77 (0.70 to 0.83) | 0.66 (0.57 to 0.73) | not run | 0.39 (0.28 to 0.50) | 0.88 (0.80 to 0.95) |
| claude-sonnet-5.5-cli, v1 | 0.66 (0.58 to 0.73) | not run | 0.97 (0.93 to 0.99) | not run | 0.88 (0.80 to 0.95) |
| claude-sonnet-5.5-cli, v2 | 0.76 (0.69 to 0.82) | 0.68 (0.60 to 0.76) | 0.97 (0.94 to 0.99) | 0.52 (0.42 to 0.62) | 0.88 (0.80 to 0.95) |

All from saved answers of 2026-12-22. "not run" means those questions were never asked.

## Limits

- One judge model so far. Do not read these cards as a ranking of judges.
- We wrote v2 and this test. v2 was not chosen on any of these pairs, but it was chosen on other LitBench pairs.
- In the plot-hole pairs the sound copy has more rewritten sentences, which is why the control exists. No one has yet asked
  people which copy they prefer.
- The datasets are public, so a future model may have seen them.
