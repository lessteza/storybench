# story-bench

A benchmark for interest and novelty in LLM-written stories. See [DESIGN.md](DESIGN.md).

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev,validate]'
cp .env.example .env   # then add your OPENROUTER_API_KEY (only for OpenRouter models)
scripts/fetch_data.sh  # LitBench and HANNA, for the validate-* and faceoff commands
```

Models ending in `-cli` run through the Claude Code CLI and `-codex` through the Codex CLI;
each needs that CLI installed and signed in, but no API key.

## Use

```bash
.venv/bin/storybench models                  # check registry slugs exist on OpenRouter
.venv/bin/storybench plan runs/pilot.yaml    # count what would be generated
.venv/bin/storybench generate runs/smoke.yaml
.venv/bin/pytest -q
```

Every call is cached in `data/cache.sqlite` by a hash of the exact request, so `generate`
can be re-run at any time: finished calls are replayed and only failures are retried.
Output: `data/runs/<run_id>/stories.jsonl` and `manifest.lock.json`.

`data/` is not in git. To move work between machines, copy `data/cache.sqlite` (every paid call)
and `data/runs/`; `data/external/` can be downloaded again.

## Judge prompts

Set `judge_prompt: v1 | v2 | v3` in a run manifest (default `v1`). Judging a run again with another
prompt rewrites its `judgments.jsonl`; the earlier answers stay in the cache.

LitBench pairs are a fixed random order, and some are already used:

| Pairs | Used for |
|---|---|
| 0-150 | test split; also where v1's weaknesses were diagnosed, so not a clean test of v2 |
| 150-250 | dev split; v2 was chosen here |
| 250+ | fresh |

```bash
.venv/bin/storybench faceoff --judge claude-sonnet-5.5-cli --start 250 --n 100 --methods ours,v2,generic
```
