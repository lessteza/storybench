# Review: novelty measurement (section 6)

## Verdict

Section 6 has the right theory (Boden, nearest neighbour rather than centroid, a value gate). As specified, though, most of its seven mechanisms will either measure the summarizer instead of the story, or will not tell frontier models apart. Cut it to three mechanisms, normalized per prompt and checked against people: conceit density, a borrowed-from-humans flag, and the hit rate of stories that are both novel and valuable.

## Biggest risks (ranked)

**1. The abstraction ladder homogenizes, and every later step inherits that.** An LLM asked to fill "premise / move / theme" snaps idiosyncratic stories onto canonical descriptions. All of nearest neighbour, PMI, variety (D) and insight novelty sit on these abstracts, so a single bias in the summarizer becomes the novelty score.
*Fix:* (a) Require each field to include the most specific detail that only this story has, and forbid genre or theme words in the "move" field. (b) Run a **discriminability check** on every abstract: given the abstract and 10 sibling stories from the same prompt, a model from a different family must pick the source. Abstracts that fail are rewritten or the story is flagged. (c) Use two summarizers from different families and report the variance between them.

**2. Unguessability measures vagueness and depends on the guesser panel.** A story with a fuzzy or absent conceit can't be matched, so it scores K+1. "Match" is the whole metric, and it isn't defined. The panel's prior *is* the frontier LLM prior, so the score is mostly "unlike the panel's mode". It shifts whenever the panel changes.
*Fix:* Replace K-guess unguessability with **conceit density**. For each prompt, draw a large pooled sample (e.g. 200 stories across all models at temperature 1, refreshed each release and frozen for that release). Extract the conceits, cluster them with an LLM equivalence judge (NoveltyBench-style functional equivalence, not a cosine threshold), and score each story as -log of its cluster's frequency, smoothed. To block vagueness, score a conceit only if two extractors from different families produce equivalent conceits for it (agreement gate).

**3. Nearest neighbour against human corpora has poor coverage and fails in embedding space.** Wikipedia film plots and CMU book summaries are novel- and film-length plots, a different register from 1,000-word conceit-driven flash fiction, where the relevant prior art is magazine SF, literary flash and r/WritingPrompts. Finding no neighbour means a coverage gap, not novelty. Embeddings capture topic, not structure: "the twist is reversed" or "the narrator is the door" sit right next to the stock version.
*Fix:* Retrieve with embeddings (top 50), then have a judge decide "same central conceit?" on the abstracts. Calibrate it on seeded pairs: known retellings of famous stories and shuffled pairs that don't match. Report the result as a **borrowed flag** (a binary penalty with recall measured on the seeded set), not as a continuous novelty distance. Store only abstracts and embeddings, never source texts, which mostly settles licensing; drop TV Tropes and Gutenberg full texts from the index. Add WritingPrompts and a curated list of famous short-story conceits.

**4. The LLM-pool reference makes scores unstable.** "Everything every model generated" means adding a model changes every other model's novelty, and a model is compared against its own samples.
*Fix:* Freeze the reference pool per release, leave the scored model out of the density estimate, and normalize per prompt. Novelty means very different things for trap prompts and for open prompts.

**5. The value gate is biased against novelty and double-counts.** Head-to-head LLM judges and "coping" both penalize the unfamiliar. TTCW found LLM judges at about zero correlation with experts on originality, so the gate will filter out exactly the stories you want. The headline then averages A, B and C, while C already contains A and B.
*Fix:* Follow Ritchie and report the **hit rate**: the share of a model's samples that are both above a fixed per-prompt novelty quantile and above a fixed value threshold. Set the value threshold low ("competent and coherent", checked against human anchors), not as a percentile, and keep earned surprise and A out of it. Drop novelty percentile × value percentile; the product rewards being middling on both.

**6. Trope PMI is noisy and sparse.** LLM trope tagging is itself homogenizing (everything gets "Twist Ending"), each 1k story carries about 5 tropes, and raw PMI explodes on rare counts. Uzzi relied on z-scores against a randomized null over millions of papers.
*Fix:* Cut it from scoring. If kept, use NPMI with minimum support and a shuffled-pair null, as a diagnostic only.

## What's missing

- **Human calibration of novelty before building.** TTCW originality covers 48 human stories with no LLM text, too thin to validate this. Run a small study (about 300 stories, about 3 raters each), with readers who have read the genre, asking "have you seen this idea before?" and "could you have predicted this from the prompt?". Pre-register that conceit density must correlate with it at rho ≥ 0.4 before it enters the headline.
- **Human stories written to the same prompts**, as a P-vs-H anchor. Without them you can't say whether any model reaches human-level novelty on a prompt.
- **Tail metrics.** Frontier models differ more in their best 10% than in their mean. Report the top-decile hit rate alongside the mean.
- **Sampling control.** Default temperatures differ between providers, and novelty and variety are very sensitive to them. Either fix temperature, or report both default and fixed settings.
- **Within-model distinctness** (NoveltyBench): the number of distinct conceit clusters in a model's 10 samples. It is cheap and probably the strongest single separator.
- **Memorization check:** long n-gram overlap against the human corpus.

## What to cut or simplify

- **Transformational novelty (6.5): cut as a score.** Second person, receipts or reverse chronology are exploratory at best, and constraint prompts dictate them, which confounds the score. No automatic detector of Boden-transformational work exists. Keep "form" as an abstraction-ladder field and let density handle rarity.
- **Insight novelty (6.6): merge** into the theme/insight field of the ladder and score it with the same density method. Reader belief-change extraction tends toward platitudes.
- What remains: ladder (with the discriminability check), conceit density per level, borrowed flag, distinct-cluster count, and value-conditioned hit rate.

**Most likely to separate frontier models:** distinct-cluster count within a model, conceit density on open and trap prompts, and the top-decile hit rate. Human nearest neighbour will flag a few borrowed stories for every model and separate little. PMI and transformational detection will mostly be noise.

## Specific changes to DESIGN.md

1. §6.1: add the specificity rules, the discriminability check, and two summarizers from different families.
2. §6.2: two-stage retrieval plus judge, producing a borrowed flag; index abstracts only; freeze the LLM pool per release and leave the scored model out.
3. §6.3: replace with conceit density.
4. §6.4 to 6.6: move to §5E or merge into the ladder.
5. §6.7 and §7: replace the percentile product with the hit rate, and stop counting A and B again inside C.
6. §5D: add the distinct-cluster count. §4: pin temperature.
7. §9: add the human novelty study and human stories written to the benchmark prompts.
