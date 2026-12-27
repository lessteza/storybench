# E54–56 · How to replay the route, consequence and continuation tests

[Plan and thresholds](plan-2026-12-27g.md). Reading uses the same anonymous packet format and
medium-effort CLI backends as [E51–53](trajectory.md). No user voting is involved.

The first public panel digest is
`09228983b7e707d6e197432d76e965391de4737aeae52c7e1a4259c7ea8281e7`.
The digest of the 128 sets of predictions from the stored probability estimates, committed
before requesting either reader's continuation decisions, is
`1074ebd23dac716d279a47f6a6f352daacda7448864bfe74752162b1e9ad6131`.

## Replay

Use the project's Python environment with the validate extra. Keep the private model cache and
packets in `data/validation/routes/` and both checked LitBench files in
`data/external/litbench/`. The report phase runs locally without either model. It reassembles
the anonymous packets, validates IDs and request digests, checks the public sample and probability
estimates and compares the report to the saved result. On first reporting it writes the result.
The tests need neither saved fiction nor downloaded files.

```bash
.venv/bin/python -m storybench.validate.routes report
.venv/bin/python -m pytest -q tests/test_routes.py
```

## New run

Use a clean checkout for independent generation. The writer and four live phases consume
subscription quota, send text to the signed-in services and resume previously saved requests.
Do not replace the original data. CLI sampling can give a new result from the same instructions.

```bash
scripts/fetch_data.sh trajectory
.venv/bin/python -m storybench.validate.routes_writer
.venv/bin/python -m storybench.validate.routes routes
.venv/bin/python -m storybench.validate.routes plots
.venv/bin/python -m storybench.validate.routes public
.venv/bin/python -m storybench.validate.routes readers
.venv/bin/python -m storybench.validate.routes report
```

- **Writer.** Opus gets two E55 settings per call and one E54 family per call. The new
  [writing prompts](../storybench/validate/routes_writer.py) contain no older stories.
- **Routes.** The first goal question is elicited from the opening alone. Reuse each time
  sentence across options and each alternate route across both time sentences. Send the
  two sets of goal questions to separate contexts. The first attempt is always passage two.
- **Plots.** Compare the [E51 prompts](../storybench/validate/trajectory.py) with the
  five-element description on the same stories. Only the descriptions travel into comparison
  prompts. An absent decision makes a comparison unscorable. An unknown element cannot
  establish a match. Report retellings and rejections together to expose over-rejection.
- **Public.** The [sampler and prompts](../storybench/validate/routes.py) recover the E53
  exclusions without reading vote columns. The panel comes from the same pinned
  [LitBench-Train release](https://huggingface.co/datasets/SAA-Lab/LitBench-Train).
  Hashes select the prompt, matched-length pair, eight more stories and the focal story.
  The first two comparisons are included among the nine. No model sees ten versions at once.
  This phase also reads the matched pair one story at a time, withholding future passages.
- **Readers.** Opus and Codex each see 128 pairs of prefixes, in independent shuffled batches.
  A batch contains one stop per prompt. Readers choose A, B or neither. No goal questions,
  previous choices or model probabilities enter these prompts. Neither reader sees the final
  fifth. Each stop is a fresh decision, so choosing to stop does not remove later trials.
- **Scoring.** [Code](../storybench/validate/routes_report.py) uses integer arithmetic to
  compare unrounded scores. A tied prediction or a reader passing scores half a point. The
  same convention applies to agreement between the two readers if either passes. Average
  four stops within a prompt before resampling. An agreement rate estimates how well the
  rule anticipates these particular models' choices. No one had to spend real reading time.
