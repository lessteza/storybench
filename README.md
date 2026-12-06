# story-bench

A benchmark for interest and novelty in LLM-written stories. See [DESIGN.md](DESIGN.md).

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
cp .env.example .env   # then add your OPENROUTER_API_KEY
```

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
