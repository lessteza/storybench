# Handoff: cloud session to laptop agent

**Written:** 26 December 2026 (UTC), by the cloud agent. **For:** the agent on the Mac.

## What to do with this file

1. Read it, carry out "First steps", then **delete this file, commit and push**. A missing file means the work has been picked up.
2. **Before the user leaves the Mac again,** write a new `HANDOFF.md` with the same headings: put the new date and time (UTC) and your side at the top, say what is finished, running and next, and name any
   data that exists only on the Mac. Commit and push it to `main`. The cloud agent will pick it up and delete it in the same way.
3. This repository is public. Put no stories, raw judgments, keys, names or private paths in this file.

## Where things stand

- Paper version 12 (`paper/storybench.pdf`) is current. Results: `research/results-2026-12-24.md`, `research/results-2026-12-26.md`. Direction: `research/strategy.md`.
- **Works:** the overall judge (prompt v2) ranks 23 current models much as people do, r 0.75. "Holds together" (mean severity) passes, narrowly.
- **Withdrawn:** originality by closeness, which failed a placebo; the pilot ranking of current models, which contradicts people's scores.
- **Open:** why model judges place Google's models about seven ranks below people; whether readers agree with the judge on new stories.
- Nothing is running in the cloud.

## First steps

1. Commit or stash any local work first. `git switch main && git pull` (the cloud branch is merged into `main`; if the Mac has commits of its own, merge them, never reset), then `.venv/bin/pip install -e '.[dev,validate,paper]'` and `.venv/bin/pytest -q` (81 tests).
2. **Merge the cloud data.** The user has `storybench-data-2026-12-26.zip`. `data/` is not in git. **Do not unzip over the laptop's `data/`:** it would replace the laptop's own `cache.sqlite`.
   Back up `data/cache.sqlite`, unzip into a separate folder, and merge:
   ```bash
   cp data/cache.sqlite data/cache-backup.sqlite
   mkdir -p ../cloud-data && unzip -q ~/Downloads/storybench-data-2026-12-26.zip -d ../cloud-data   # adjust the path
   sqlite3 data/cache.sqlite "ATTACH '../cloud-data/data/cache.sqlite' AS o; INSERT OR IGNORE INTO responses SELECT * FROM o.responses;"
   rsync -a --ignore-existing ../cloud-data/data/validation ../cloud-data/data/votes ../cloud-data/data/external data/
   ```
   Files that exist on both sides keep the laptop's version; compare any that differ.
3. **Get the public stories** at the version we used,
   ```bash
   git clone https://github.com/lechmazur/writing ../lechmazur-writing && git -C ../lechmazur-writing checkout 294b980d70e8fff82aa15e9b48e32d0e93b1e854
   ```
   and people's scores (one file, about 60 MB; the test reads the board of 2026-12-23 from it):
   ```bash
   mkdir -p data/external/arena-board && curl -fL --retry 3 -o data/external/arena-board/text_style_control-full.parquet \
     https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset/resolve/main/text_style_control/full-00000-of-00001.parquet
   ```
   Check both: `.venv/bin/storybench validate-current ../lechmazur-writing --part report` must print r 0.75.
4. Delete this file, commit, push.

## Next, in this order (plan and rules: `research/plan-2026-12-26.md`)

1. **Ask the user for ten votes.** `data/votes/human-model/vote.html`; then `storybench vote-humans-report votes-*.json`. No reader has checked the judge on new stories, and this matters most. Do not show
   the user `vote_key.json` or which side is whose before they vote.
2. **E39, GPT judge on 23 current models** (696 calls):
   `.venv/bin/storybench validate-current ../lechmazur-writing --judge gpt-6.2-sol-codex`, then `.venv/bin/python scripts/current_looks.py ../lechmazur-writing gpt-6.2-sol-codex`
3. **E40, the pilot again with prompt v2:** `generate` (replays saved stories; stop if it starts writing new ones), `judge`, `continuity`, `report`, each on `runs/cross-test-v2.yaml`.
4. **GPT judge card:** `.venv/bin/storybench judge-test run --judge gpt-6.2-sol-codex --out judge-cards` (712 calls; `--dry-run` first).
5. E41, repaired originality. Write the rule first.

## Rules we work by

- **No paid API.** Only the Claude and ChatGPT plans, through their CLIs. Check plan limits before large runs; finished calls are cached, so an interrupted run can be started again.
- Write the prediction and the pass rule in `research/`, commit and push, **then** run. Report failures as openly as passes. Findings made afterwards need fresh data.
- Never commit stories or raw judgments. Only totals go in the repository.
- After each result: results file, `paper/results.yaml` and `paper/*.typ`, `paper/build.py`, tests, commit, push. The user wants the PDF kept up to date.
- **Trap:** `validate-table` writes the same file names whatever the judge. With another judge it would overwrite Claude's answers in `data/validation/current/table_*.jsonl`; copy them first or add the judge to the name.
