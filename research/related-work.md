# Related work (surveyed 2026-12-05)

## Existing story / creative-writing benchmarks

| Benchmark | What it measures | How it scores | Length | Weakness we can beat |
|---|---|---|---|---|
| EQ-Bench Creative Writing v3 | General creative writing quality, 32 prompts x 3 iterations | Claude judge: rubric score, then pairwise Elo; separate "slop" word-frequency column (not in Elo) | ~1k words | Single judge family; polish-biased; slop is a side column; no diversity or reader-process metrics |
| EQ-Bench Longform | Multi-chapter story writing | Per-chapter rubric 0-20 + final full-story pass, Claude judge | ~8 chapters | Same judge bias; rubric scores bunch up at the top |
| Lech Mazur Short-Story Benchmark | Fit 10 required elements (character, object, concept, motivation...) into a short story | Several LLM graders on a rubric | ~400-500 words | Rewards meeting the constraints, not taking risks; very short |
| Arena (LMArena) Creative Writing category | Crowd preference on creative prompts | Human pairwise votes, Elo | Any | Lay preference (prefers fluent, upbeat AI text); not story-specific; prompts uncontrolled |
| WritingBench (NeurIPS 2025) | 1,000 queries over 6 writing domains | Query-specific rubrics, LLM critic | Varies | Mostly functional writing; creativity is a small slice |
| NoveltyBench (CMU 2025) | Diversity across repeated samples | Groups outputs that are functionally the same | Short | Measures diversity without quality; not story-specific |
| Echoes in AI (PNAS 2025) | Plot-element repetition across generations and models | "Sui Generis" score of how often plot elements recur | Short | An analysis tool, not a leaderboard; no quality axis |
| Elias in the Lighthouse (2026) | Repeated names, places and jobs in LLM stories | Frequency analysis over 20k stories | Short | Diagnostic only |
| TTCW / Art or Artifice (CHI 2024) | 14 binary Torrance-style creativity tests | Expert raters | ~New Yorker short story | Expensive human protocol; LLM judges showed near-zero correlation with the experts |
| Tian et al. 2024 (EMNLP) | Story arcs, turning points, suspense, arousal | Human + automatic annotation of movie synopses | Synopses | Older models; analysis, not a leaderboard |
| Vulsar Creative Writing Bench V1 | Predicted human preference | Preference model | Short | Unverified methodology |

## Human-judgment datasets we can correlate against (no humans needed yet)

| Dataset | Size | Human signal | Use for us |
|---|---|---|---|
| HANNA (COLING 2022) | 1,056 stories, 3 raters each | 1-5 ratings: relevance, coherence, empathy, **surprise**, **engagement**, complexity | Validate the reader-model surprise and engagement metrics directly |
| LitBench (EACL 2026) | 2,480 debiased test pairs + 43,827 train pairs | Reddit r/WritingPrompts preference, human-checked | Validate the pairwise judge; best off-the-shelf judge reached 73%, trained judges 78% |
| TTCW (CHI 2024) | 48 stories x 14 tests x 3 experts | Expert pass/fail with explanations | Hard test: can our creativity metrics track experts where LLM judges scored ~0? |
| StoryER | ~100k pairs | Upvotes | Noisy, large-scale preference check |
| Tian et al. 2024 | Movie synopses | Human turning-point and suspense annotations | Validate the curiosity curve and turning-point detection |
| Pron vs Prompt (EMNLP 2024) | 180 texts (60 by Pron, 120 by GPT-4) | 6 literary experts, multiple dimensions | Expert-level anchor; check whether the data is released |
| Arena creative writing | Model-level Elo | Crowd votes | Rank correlation at the model level; expect only moderate agreement (lay vs expert taste) |

Caveat from the literature: lay readers often prefer AI fiction in blind tests, while experts prefer strong human writing.
We should decide that our target is closer to expert judgment and report correlation with both kinds separately.
