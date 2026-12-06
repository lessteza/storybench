# Red-team review of DESIGN.md (draft 1)

## Verdict

Almost every headline number comes from an LLM looking at a story: readers, abstractors, trope taggers, guessers, judges. A developer who optimizes against open-weight stand-ins for them can climb without writing better stories. Section 8 deals only with naming, length and prompt privacy. It has no defenses against reader confabulation, adversarial unpredictability, metric stacking or prompts leaking through the providers' own APIs.

## Exploits (ranked by severity)

1. **Adversarial unpredictability against LLM readers and guessers.** Surprise (B) and unguessability (6.3) both measure what *LLMs* fail to predict. A writer fine-tuned with a reward of "minimize an open-weight reader's prediction match" learns moves that are off-distribution for LLMs but stale to humans. Shared pretraining data and distillation let it model the readers even when no family is shared.
   *Mitigation:* keep a held-out reader/guesser family secret for each release. Flag models whose score falls sharply on it. Add a base (non-chat) model as a reader. Make HANNA-surprise correlation a gate before launch, not just a report.

2. **Prompts leak through the API, and fresh prompts become stale.** "Private" prompts are sent to every provider on every run, and a provider can log them. Rotation helps only if the replacements are new.
   *Mitigation:* treat every prompt as burned once it has been sent. Score each release mainly on prompts never sent before. Report the score gap between reused and fresh prompts for each model as a contamination signal, and penalize or flag a gap above the CI. Use zero-retention endpoints where offered.

3. **Postdictability through ambiguity and reader confabulation.** LLM readers will find a "coherent reinterpretation" of almost anything and cite lines for it. A deliberately ambiguous or "it was all a dream / unreliable narrator" ending gets high surprise *and* high postdictability.
   *Mitigation:* each reader must commit to one reinterpretation. Score postdictability by how much readers *agree* on it (embedding or LLM-matched), not by each reader's own confidence. Add negative controls: swapped-ending and shuffled stories must score near zero.

4. **A memorized obscure human story scores as novel.** The reference corpus misses most magazine fiction, anthologies, fan fiction and non-English work, which a large model may have memorized. Such a story is far from its nearest neighbor and unguessable.
   *Mitigation:* run a verbatim/near-verbatim check (long n-gram overlap against a large web index or an infini-gram-style index). Ask several models "name a published work with this premise/twist" and check the answers. For the top novelty stories in each release, add a human "seen before?" audit.

5. **Laundering the abstraction.** Novelty is computed on an LLM-written abstract, so the writer controls the abstractor's input. Odd diction, epigraphs, titles or a stated "theme" push the abstract away from its neighbors while the plot stays stock.
   *Mitigation:* remove titles, epigraphs and author notes before abstraction. Generate abstracts with 2+ abstractor families and use the *minimum* novelty across them. Test stability: paraphrase the story into plain prose (keeping the plot) and re-abstract. Discount any novelty that disappears.

6. **Judge exploits: self-preference beyond the family, rubric bait, prompt injection.** Excluding the judge's own family doesn't remove familiarity bias, because judges favor low-perplexity text (Wataoka et al. 2024; Panickssery et al. 2024) and distilled models share style. Rubric questions about subtext and earned endings invite writers to signal those qualities, and stories can contain text injected for the judge.
   *Mitigation:* log each judge's perplexity on each story and regress it out, or report it. Publish per-judge rankings. Scan for injection and instruction-like text. Add a fine-tuned LitBench judge (78%) as one voter.

7. **Mechanical Chekhov's guns.** Payoff rate is a ratio, so it rewards planting few, highlighted details and paying every one off.
   *Mitigation:* report the payoff *count* and the ratio. Discount payoffs that the readers predicted at the planting break (telegraphed). Have the judge flag "contrived/schematic" plotting.

8. **Stuffing rare tropes into PMI.** PMI explodes on sparse counts. A trope counts even when it doesn't matter to the story.
   *Mitigation:* smooth the PMI and set a minimum support count. Count a trope only if it passes a load-bearing test (the reader says the plot changes without it). Cap the combinational score per story.

9. **Gaming variety.** A system prompt that randomizes names, forms and genres inflates variety and lowers fingerprintability while each story stays shallow. Vendors can also raise the default temperature.
   *Mitigation:* compute variety only among a model's samples that clear the value threshold. Fix temperature (or report both the default and T=1). Record the provider's system-prompt or route fingerprint for each run.

10. **Hidden best-of-N.** An endpoint can generate many stories and rerank them with a clone of these metrics.
   *Mitigation:* record latency and tokens billed for each sample. Label "scaffolded/served" endpoints separately from raw model weights.

11. **Pushing toward what humans dislike.** Maximizing earned surprise turns every story into a twist story, which penalizes quiet literary fiction. The experiential-interest diagnostic is unranked, so death and shock content costs nothing. Constraint prompts can be ignored at no cost to the ranking.
   *Mitigation:* report the twist rate and compare it with the human anchors' distribution. Penalize distance from the human-anchor profile on the diagnostics. Gate the scores from constraint prompts on compliance.

## Metrics that conflict or double-count

- **Earned surprise is counted three times.** It is axis B, it is part of the value gate in C, and insight novelty (6.6) reuses B's belief change. Head-to-head quality (A) is also inside the value gate. In practice the headline weights B and A at about 40% each, not 25%.
- **Surprise (B) and unguessability (6.3) measure the same thing:** what LLMs fail to anticipate given the prompt. They will correlate, and exploit 1 inflates both.
- **Fingerprintability fights novelty and voice.** A distinctive authorial voice is creative, yet it gets penalized under D.
- **Payoff rate fights surprise.** Visible plants raise one and lower the other. Fine, but don't hide it in a product.
- **Percentile × percentile with about 8 models** gives coarse, unstable ranks.
- **Coping penalizes obscurity, but postdictability rewards ambiguity.** As implemented, they pull in opposite directions on the same ending.

## Specific changes to DESIGN.md

1. §5B: redefine postdictability as reader agreement on one committed reinterpretation. Make the negative controls pass/fail gates in §9.1.
2. §5B / §6.3: keep a secret held-out reader and guesser family (including a base model) for each release.
3. §6.2: screen for memorization and run a seen-before audit before any story counts as novel.
4. §6.1: strip titles and notes, take the minimum across 2+ abstractors, and test against a paraphrase.
5. §6.4: smoothed PMI with minimum support, a load-bearing test and a cap.
6. §6.7 / §7: build the value gate from A and coping only, drop 6.6, and state the effective weights.
7. §5D: compute variety on samples that pass the gate. Report style separately instead of penalizing it.
8. §8: treat prompts as burned once sent, report the fresh-vs-reused gap, fix temperature, log latency and tokens, scan for injection.
9. §5A: log judge perplexity, publish per-judge ranks, add a LitBench-trained judge.
10. §5B / §5E: report payoff count with telegraphed payoffs discounted, report the twist rate, and gate constraint prompts on compliance.
