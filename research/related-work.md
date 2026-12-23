# Related work, second survey (2026-12-22)

This part replaces the first survey where they disagree. "Read" means I read the paper's text; "abstract" means only
its abstract; "secondary" means a search summary or another site.

## What the field now has

| Work | What it gives | What it means for us | Basis |
|---|---|---|---|
| [StoryScope](https://arxiv.org/abs/2604.03136) (COLM 2026) | 61,608 stories, one human and five models per prompt, 304 labelled story features; features without style find AI stories at 93.2% F1 | People's stories rework earlier scenes more, jump in time more and state their theme less. "Depth of recontextualization after surprise" is one of 13 human markers: independent support for our main axis. Stories and labels are MIT | read |
| [Do LLMs Always Tell The Same Stories?](https://arxiv.org/abs/2606.17350) | "Which of A or B is closer to this story?" judged by people and by three automatic methods (81%, 82%, 77% agreement) | A human-checked way to measure originality. Model stories are closer to other models' stories; temperature and "be different" prompts do not fix it | read |
| [Residual convergence](https://arxiv.org/abs/2611.34015) (Nov 2026) | Stories on one prompt are alike partly because of the prompt; compares against matched other prompts | Our rarity score needs this correction | abstract, intro |
| [Fair play in detective stories](https://arxiv.org/abs/2507.13841) | Surprise and coherence trade off for any one reader, and coexist only through hindsight; checked with 20 readers | The theory behind our axis: measure before and after the ending, never surprise alone | read |
| [Narrative surprise](https://aclanthology.org/2025.wnu-1.7/) (WNU 2025) | 120 endings rated by four annotators. Readers preferred endings that were less predictable **and** made sense afterwards | Direct human support for "earned surprise", and a dataset to test on (its host is blocked here) | read |
| [FlawedFictions](https://arxiv.org/abs/2504.11900) (COLM 2025) | Plot holes made by changing one fact; models find them poorly, and model stories contain more of them | A much harder sabotage test than ours | read in part |
| [Suspense, LMs and people](https://arxiv.org/abs/2508.15794) (COLM 2025) | Models recognise suspenseful text but do not follow its rise and fall as people do | Do not publish a suspense or curiosity curve as if it were a reader's | abstract, intro |
| [Human and LLM creativity ratings](https://github.com/ku-nlp/creativity-evaluation-artifact) (AACL 2026) | 115 people, 25 LLM judges: people disagree widely (alpha 0.07), judges agree with each other (0.55) but only weakly with people's order (rho 0.31, 12 stories) | Agreement among LLM judges is not evidence of being right | read |
| [StoryAlign](https://arxiv.org/abs/2605.04831) (ICLR 2026) | 1,133 checked story preferences; best existing judge 66.3%; judges favour model stories over human ones | The most relevant human data, but its repository holds only a README as of today | read |
| [WritingPreferenceBench](https://arxiv.org/abs/2510.14616) | 1,200 English pairs, both by models, chosen by trained annotators | Usable now, with care: described as length-matched, yet in the 345 fiction pairs we counted, the longer story wins 81% | data read, paper secondary |
| [Hemingway-bench](https://surgehq.ai/blog/hemingway-bench-ai-writing-leaderboard) (Surge AI) | Professional writers, 5,000+ blind comparisons; reports that EQ-Bench's judge agrees with experts as little as 43% | The human standard, commercial and closed. We cannot beat it on human votes; we can on openness and on what is measured | read |
| [Readers prefer...](https://arxiv.org/abs/2510.13939) and [The reader is the metric](https://arxiv.org/abs/2506.03310) | Trained writers and general readers prefer different texts | "Preference" needs a named reader. Never report one human number | read in part; abstract |
| [Judgemark](https://github.com/EQ-bench/Judgemark-v2) (EQ-Bench's author) | A public, rerunnable test of creative-writing judges: how stable their scores are and how well they separate strong writers from weak ones | The closest thing to our judge tests. It must be credited and compared against, and ours should be offered as the missing half | its README read; metrics secondary |
| [Construct validity in 445 benchmarks](https://arxiv.org/abs/2511.04703) (NeurIPS 2025) | Eight recommendations; most benchmarks do not show that they measure what they claim | Our opening: publish the instrument's own test results | read in part |
| [How model builders pick benchmarks](https://arxiv.org/abs/2605.14164) (2026) | 231 benchmarks in 139 releases: 63.2% are used by a single builder | Adoption is rare; needs a clear claim and a cheap run | abstract |

## Interest, reread on 2026-12-23

| Work | What it gives | What it means for us | Basis |
|---|---|---|---|
| [100-Endings](https://arxiv.org/abs/2604.09854) (COLM 2026) | At each sentence a model guesses the ending 100 times; tension is how often it is wrong. New Yorker 0.77, amateurs 0.66-0.69, top models 0.63; near the end 0.61 against 0.22 | The closest work to our belief tracking, and it separates professionals from models where a rubric judge ranks them the wrong way round. Its human check has six stories, and it does not test broken ones: "a story can be unpredictable and incoherent". That test is what we can add | read |
| [Story Expectations](https://arxiv.org/abs/2412.15239) | Imagined continuations relate to reader interest and to votes on 30,000 Wattpad chapters, beyond the chapter itself. Model spread does not match human uncertainty | Interest lies partly in what the reader still expects. Do not read a model's uncertainty as a person's | read in part |
| [Narrative reversals](https://doi.org/10.1126/sciadv.adl2013) (Science Advances 2024) | More and larger changes of fortune go with better ratings and more downloads | Tested on LitBench in E12 | press reports |
| [Speed of Stories](https://faculty.wharton.upenn.edu/wp-content/uploads/2016/11/Speed-of-Stories-1.pdf) and [28,606 books](https://arxiv.org/abs/2602.20647) | Pace and spread of meaning go with success; some of the effect in books is length | Tested on LitBench in E12, with length held near | summaries |
| [Psychological Depth](https://github.com/PlusLabNLP/psychdepth) (EMNLP 2024) | 97 short stories, five readers each, with engagement scores | Second human target. We find two readers correlate only 0.18 on engagement | data read |
| [Nonlinear storytelling](https://arxiv.org/abs/2610.21468) | Readers and judges prefer the chronological version | More structure is not more interest | abstract |

### Cognitive interest: the research line we had skipped

Our measures were built on surprise and postdictability (Kintsch). A second line of work says something else matters more.

| Work | What it found | What it means for us | Basis |
|---|---|---|---|
| Frick 1992, [Interestingness](https://doi.org/10.1111/j.2044-8295.1992.tb02427.x) | How unlikely an event is did not predict interest well; how much it changed the reader's beliefs did | Our belief tracking scored unlikeliness. That is the half that does not work | abstract, secondary |
| Kim 1999, [Causal bridging inference](https://doi.org/10.1348/000712699161260) | Stories that leave a cause implicit are more interesting than explicit ones, but only if readers have time to work it out | What a story leaves for the reader matters. AI stories state their theme in 77% of cases, people's in 52% ([StoryScope](https://arxiv.org/abs/2604.03136)) | abstract, secondary |
| Campion, Martins and Wilhelm 2009, [Contradictions and predictions](https://doi.org/10.1080/01638530802629125) | Three experiments: interest rises when an outcome contradicts what came before and calls for an explanation, or when readers form a prediction that calls for confirmation. It rises *before* understanding, so it does not rest on postdictability | Measure interest in the middle, not at the end. Also a warning: an unexplained contradiction may interest people for a while, which could be part of why a flawed story still wins | abstract, secondary |
| Behrooz, Robertson and Jhala 2019, [Story quality as a matter of perception](https://ojs.aaai.org/index.php/AIIDE/article/view/5217) | A score from word embeddings (M) finds a hint and its later twist in 83% of 108 stories to which people had added both. High-M versions were rated more interesting than low-M ones for two of three stories (2.7 against 2.3; 3.81 against 3.58), and not for the third (2.7 against 2.9). The bank robbery was rated highest whatever its M | The closest earlier work to ours: an automatic measure of interest, tied to a theory and checked with people. Gives us a *planted strength* to set beside planted faults. Topic alone moves ratings, so topic needs its own baseline. Open in the paper: no false-alarm rate on edited stories without a hint, and one story per cell in the ratings | read |
| Behrooz 2019, [Curating interest in open story generation](https://escholarship.org/uc/item/3sm8s1zd) (dissertation), ch. 3: theory | Two kinds of interest. *Cognitive*: from the reading itself. *Experiential*: from who the reader is, in five types from universal to private: instinctive (danger, death), common life themes (being bullied, the underdog), topics, reminiscence, implicit familiarity. After Campion: uncertainty causes interest only if it has a clear source and seems solvable (p. 27) | The condition our belief tracking lacked: a shuffled story is uncertain, but the uncertainty has no source and no solution. Types 3-5 differ by reader, which is one reason readers disagree and why one interest score cannot fit everyone | read |
| The same, ch. 3 ([CogSci 2018](https://escholarship.org/uc/item/1wd1c6mh)): animations of moving shapes, eight comparisons, 60 people each, "which was a more interesting story?" | Threat alone beat plain movement 72%; odd events alone only 55% (not significant); both together 77%. Both beat threat alone 72% and odd events alone 87%. More threat was not better than less (42%) | Oddity needs someone it matters to. A pull measure must be tested on both and on their combination. A forced choice worked where scales are weak | read |
| The same, ch. 5 ([ICIDS 2015](https://doi.org/10.1007/978-3-319-27036-4_9)) | Rare event sequences in a card-game log were chosen as more interesting than random ones in 62 of 88 choices (11 people, agreement 0.32); one of eight items went clearly the other way | Rarity helps when the baseline is random. Weak evidence for prose | read |
| Behrooz et al. 2019 ([CogSci](https://escholarship.org/uc/item/4hz904z3)) | First embedding study, with GloVe | Superseded by the AIIDE paper | abstract only |
| Purdy et al. 2018, [Quantitative measures](https://ojs.aaai.org/index.php/AIIDE/article/view/13021) | Four text measures go with rated quality and enjoyment | Surface and coherence, not interest | read in part |
| Bae et al. 2021, [Survey on story interestingness](https://doi.org/10.1007/978-3-030-92300-6_45) | Cognitive (goal, novelty, inference, schema violation) and emotional (empathy, external emotion, humour, outcome) | A checklist of what a set of measures leaves out. Ours has nothing on emotion | abstract |
| [Codified foreshadowing and payoff](https://arxiv.org/abs/2601.07033) (2026) | Models often leave a setup without its payoff | Supports testing hints and payoffs in model stories | abstract |

## What is still open

1. Judges of creative writing are tested in public, by Judgemark, for consistency and for telling models apart. We found no
   test with planted faults, where the right answer is known. A judge that always prefers polish could be consistent too.
2. StoryScope describes reinterpretation in finished stories; nobody ranks models on it with checked quotes.
3. Originality against other writers and storytelling quality are measured in separate papers, never on the same stories.

---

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
