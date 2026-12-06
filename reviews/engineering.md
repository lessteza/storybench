# Engineering and feasibility review of DESIGN.md (draft 1)

## Verdict

Buildable. Money is not the problem: the reader-process pipeline is. It accounts for about half of all calls, has to run in sequence, and its scoring (semantic surprise, postdictability) is not yet defined well enough to code. Build the harness so every call is content-addressed and replayable. Generate pilot stories in week 2, before validation, not after it. HANNA is GPT-2-era text and won't tell you how the metrics behave on frontier prose.

## Call volume and cost estimate

**Assumptions:**
- A flash story is about 1,400 output tokens.
- Judges and readers are frontier models at roughly $3/M input and $15/M output, with reasoning capped at 2k tokens.
- 3 judges and 3 reader families.
- Bradley-Terry (BT) comparisons are made within a prompt only, each story appears in about 4 comparisons, and both orders are run.
- The reader sees about 5 chunks and makes 2 calls after the ending, so about 7 calls per story, with the history kept.
- Unguessability guesses are generated once per prompt (3 guessers × K=20), not once per story. Only the match step runs per story.

| Stage | Pilot (60 prompts × 8 models × 10 = 4,800 stories) | Full release (25 flash prompts × 20 models × 10 = 5,000 stories; long 25×20×3 = 1,500; length curve about 3,000) |
|---|---|---|
| Generation | 4.8k calls | about 9.5k calls (long stories about 10k tokens each) |
| Pairwise judging | about 9.6k pairs × 2 orders × 3 judges = **58k** (about 4k input tokens each) | flash 60k + long 18k (about 20k input each) |
| Reader passes | 4.8k × 3 × 7 = **100k** | flash 105k + long 1.5k × 3 × 14 = 63k |
| Abstraction, tropes, guess matching | about 15k | about 30k |
| Validation (HANNA 22k, LitBench 15k, TTCW) | about 40k | rerun only when a judge or reader version changes |
| Human corpus abstraction (one time) | about 80k summaries on a cheaper model | incremental only |
| **Total** | **about 300k calls, about 0.7B input and 0.13B output tokens** | **about 300-350k calls, about 1.2B input tokens** |

**Cost.**
- Pilot: about $4-6k at mid-tier frontier prices, and $15-25k if the judges and readers are top-tier reasoning models.
- Full release: $8-35k.
- Prompt caching of the reader's growing context cuts reader input cost by about 60-80%.

**Wall-clock time.** Rate limits set the pace: about 10 calls/s across 6 providers, so plan 2-3 days per full release. Judges can use batch APIs (50% off, up to 24h). Readers can't, because each chunk depends on the previous turn.

**Make releases incremental.** Adding a model should cost about 5% of a full run: its generations plus comparisons against frozen anchor stories.

## Proposed architecture

**Stack:**
- Python 3.12 and `uv`.
- `pydantic` v2 for every schema.
- `httpx` async under thin adapters: OpenAI-compatible (OpenRouter, OpenAI) plus native Anthropic and Gemini for batch and caching.
- `aiolimiter` and `tenacity` for retries.
- `duckdb` + Parquet for analysis, `typer` for the CLI.
- `hnswlib` or a brute-force numpy index.
- `sentence-transformers`, pinned, for local embeddings.
- No LiteLLM (you need the exact request bytes) and no Airflow.

```
storybench/
  registry/models.yaml        # route, snapshot slug, pinned provider, params, family
  prompts/{public,private}/   # private set in a separate private repo
  templates/                  # judge/reader/abstractor prompts; hash = version
  storybench/
    llm/        client.py cache.py limiter.py adapters/
    stages/     generate.py judge.py read.py abstract.py guess.py tropes.py variety.py
    metrics/    bt.py surprise.py novelty.py aggregate.py bootstrap.py
    corpus/     ingest_*.py index.py
    validate/   hanna.py litbench.py ttcw.py
  runs/<run_id>/manifest.yaml, manifest.lock.json
  data/cache.sqlite + blobs/ (zstd), data/tables/*.parquet
  site/        static leaderboard + viewer
  tests/       offline replay fixtures
```

**Cache and resumability.** Key = sha256 of the canonical request (route, slug, provider, params, messages, `sample_idx`). The cache is the resume mechanism: each stage is a pure function from manifest plus cache to Parquet. Entries are never overwritten; a re-roll gets a new `attempt` field.

**Run manifest.** Input YAML: models, prompt-set and template hashes, panels, pairing seed. Output `manifest.lock.json`: git SHA, the provider that actually served each call, OpenRouter generation ids, cost from `/generation`, dates.

**OpenRouter.**
- Pin the provider with `provider.order`, `allow_fallbacks: false` and `require_parameters: true`. Without these, OpenRouter can silently drop parameters it can't pass on, or route the request to a different provider.
- Never use floating aliases (`-latest`).
- A daily canary call per model catches silent version changes.

**Determinism.** Judges and readers run at temperature 0 with a seed where supported, but treat them as stochastic: re-run 5% and report self-agreement. A judge's version is (snapshot, provider, template hash, parser version); changing any of them is a new major version and means re-judging.

**Formats.** Raw responses in the cache; Parquet tables `stories`, `judgments`, `reader_steps`, `abstracts`, `guesses`, `neighbors`, `scores`. Stories are stored with numbered lines so readers can cite them.

**Human reference corpus.** One download per source, licenses recorded in `SOURCES.md`: Wikipedia Movie Plots and CMU Book Summaries (CC BY-SA), WritingPrompts (Reddit-derived; sample about 20k), Gutenberg short fiction (US public domain), TV Tropes (site CC BY-NC-SA; PicTropes film-trope links CC BY-SA 3.0). Run every item and every LLM story through **the same** abstractor, embed each schema level separately, and index per level (about 100k × 1024 floats, so brute force works). Publish neighbor ids and links only, never corpus text, to avoid share-alike and NC redistribution problems.

**Leaderboard and viewer.** `aggregate.py` writes JSON for a static site (Astro or Observable Framework, GitHub Pages): per-axis tables with confidence intervals and a novelty × value scatter. Per story, the viewer shows the text, judge rationales, reader predictions overlaid with the curiosity curve, top-3 human and LLM neighbors, and which guess matched. Private prompts are never exported.

## Riskiest steps and mitigations

1. **Scoring the reader process.** Comparing "predicted vs actual" on meaning needs a judge call per prediction. Errors compound through surprise × postdictability.
   Stub it first with a one-pass reader that rates surprise and engagement, and get its HANNA correlation and the inter-rater ceiling. The chunked reader must beat the stub to justify roughly 6× the cost.
2. **Validation data.**
   LitBench-Test ships Reddit comment ids that must be rehydrated through the Reddit API; deletions shrink the 2,480 pairs and Reddit's terms apply, so rehydrate in week 1. TTCW (BSD-3) links its 12 New Yorker stories rather than including them. HANNA's repo license is unverified.
3. **Mismatch between the corpus and the stories.** A 700-word plot summary of a novel and a 1,000-word story abstract differently.
   Plant 30 retellings of known works and require the source in the top 5 at 80% or better before trusting any novelty number.
4. **Unguessability.**
   The guessers are also contestants, so exclude their own family. Validate the match judge on about 200 hand labels.
5. **BT pairing.** Comparisons within a prompt, with adaptive pairing (choosing the next pairs from current results), keep the count near 4n.
   Fix the pairing seed and anchor each release on frozen reference stories.
6. **Reasoning-token blowup and refusals.**
   Set a reasoning budget per model; score truncations and refusals as failures, not retries.
7. **Provider drift on OpenRouter.** Pinning, canaries and per-call provider logging (above).

## Milestones

- **M0, harness (week 1).** Done: 3 prompts × 3 models × 2 samples, killed midway, resume with zero duplicate calls; replay from cache reproduces Parquet byte-for-byte; tests run offline.
- **M1, pilot generation and judge (weeks 2-3).** Done: all 4,800 pilot stories; LitBench accuracy per judge and panel with CIs, position-bias rate, cost per pair; panel at 73% or better, or the gap explained.
- **M2, reader pipeline (weeks 3-5).** Done: HANNA Spearman for stub and chunked reader against the inter-rater ceiling; written go/no-go on the chunked reader.
- **M3, pilot scoring and prompt selection (weeks 5-6).** Done: BT with bootstrap CIs, per-prompt discrimination, 25 prompts frozen, split-half stability (select on half the samples, evaluate on the other half).
- **M4, novelty (weeks 6-9).** Done: corpus ingested with licenses recorded, planted-derivative test passed, unguessability, trope PMI and value gate computed, TTCW originality correlation reported.
- **M5, aggregation and site (weeks 9-10).** Done: public static leaderboard and viewer; a release reproduces from `manifest.lock.json`.
- **M6, long track and length curve (weeks 10-13).** Done: a new model added in under a day at about 5% of full cost.

## Underspecified parts of DESIGN.md

- **Pairing:** within-prompt only? Comparisons per story? How human anchors enter BT? What "length controlled" means mechanically (covariate, truncation, or length-matched pairs)?
- **Reader protocol:** chunking rule and count, whether history is kept, output schema, how "semantic departure" is computed and on what scale, and how surprise and postdictability are normalized before multiplying.
- **Abstraction schema:** free text or controlled vocabulary, which extractor, how many runs, distance metric per level.
- **Unguessability:** K, guesses per prompt or per story, and who decides a match.
- **Tropes:** which inventory and tagger. PMI needs one tagger on both the human and LLM sides; TV Tropes tags cover only some works.
- **Percentiles and gates:** percentiles of which population? Within-release percentiles shift as models are added, so headlines are not comparable across releases. Value-gate thresholds are unset.
- **Generation settings:** "default temperature" across providers, reasoning effort, `max_tokens`, system prompt, and scoring of refusals, truncations and off-length stories.
- **Rotating prompts:** how fresh prompts are made and how scores stay comparable when the set changes.
- **Human anchors:** trap and far-combination prompts have no human story, so anchors need commissioning or WritingPrompts-style prompts only.
- **Undefined metrics:** fingerprintability (features, split, prompt-content control), slop rate, constraint checkers, the "experiential-interest mix".
- **Versioning:** what triggers a major version and when old judges retire.
