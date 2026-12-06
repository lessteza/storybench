# Review: narrative science and literary craft

## Verdict

Section B rests on the right theories, but it measures only the cognitive, plot-level half of story interest and makes a twist mechanism its headline. As written it will favour O. Henry-style puzzle stories over Chekhov, Munro or Carver. The bigger problem is that the LLM reader has not been shown to behave like a human reader. Planned validation (HANNA, synopsis annotations) is too weak to show that, so the reader metrics risk being well-theorised numbers about how LLMs read.

## Biggest risks (ranked)

1. **Suspense, curiosity and surprise are merged, and suspense is missing entirely.** Brewer & Lichtenstein and Sternberg treat these as three separate mechanisms. Suspense looks forward: the reader is uncertain about an outcome they care about. Curiosity looks back at a gap about something already past or hidden. Surprise is a sudden recognition that an expectation was wrong. B records predictions and questions but never asks how uncertain the reader is or whether they care, so suspense cannot be measured. The "curiosity curve" will mix forward and backward questions together.
   *Fix:* at each break, ask the reader for a probability distribution over 2-4 outcomes plus a stakes rating, and score suspense as entropy × stakes (Gerrig; Ely et al.). Tag each open question as *what will happen* or *what happened / what is hidden*. Report the three curves separately.

2. **"Earned surprise" as the headline biases the benchmark toward twists.** Many excellent stories have low event surprise. Their interest comes from character revelation, accumulation or an epiphany. Multiplying surprise by postdictability gives a quiet, perfectly built story a score near zero.
   *Fix:* make the B headline "reinterpretation": the size and coherence of the reader's revision of earlier material, whether or not a twist caused it. Keep earned surprise as a sub-score. Run Brewer & Lichtenstein's surprise, suspense and curiosity versions of the same story to confirm the metric can tell them apart.

3. **An LLM reader is not shown to stand in for a human reader.** (a) Its expectations are LLM expectations. A story that departs from LLM defaults will "surprise" it even when a human reader would find the move familiar from human fiction. (b) It forgets nothing, so it overrates how well clues are remembered. (c) Asking for predictions changes reading: human readers draw few predictive inferences online unless the text strongly constrains them (McKoon & Ratcliff; Campion). (d) It has probably read the canonical anchor stories.
   *Fix:* collect a small human calibration set before scale: ~40 stories × ~15 readers giving predictions, open questions and ratings at the same chunk breaks, about $3-5k on Prolific. Report reader-human agreement per metric and drop any metric below a set threshold. Add surprisal from a base model's token log-probabilities over chunk summaries as a second, prompt-free signal.

4. **Coping and postdictability will sit at the ceiling.** LLMs will find coherence in almost anything and will cite lines to justify it. Silvia's coping is a *subjective* appraisal that depends on the reader's expertise, and an LLM reader is effectively an expert on everything.
   *Fix:* add negative controls to every validation run: paragraph-shuffled stories, stories with endings swapped in from other stories, and generic stories built from templates. Postdictability and coping must fall clearly on these, or the metric is broken.

5. **The validation targets are weak.** HANNA's stories come from 2022-era models, and its surprise and engagement ratings have low agreement between raters. Tian et al. annotate film synopses, not prose. A good correlation with either proves little.
   *Fix:* treat the human calibration set in risk 3 as the main validation.

## What's missing

- **Emotional interest.** Kintsch separated emotional interest from cognitive interest. E calls it "borrowed", yet empathy and caring about a character drive suspense and most lay preference, and HANNA's empathy column goes unused. Measure character attachment and stakes directly. Reword the "borrowed" diagnostic so it flags only *unearned* stakes (death or danger with no buildup).
- **Character interiority and theory of mind.** Ask readers to infer each main character's wants and beliefs at each break. Score how specific and changeable those inferences are.
- **Subtext.** A judge question is not enough. Operationalise it as the gap between what readers infer and what the text states: count inferences about feelings or motives that readers agree on but that no line states.
- **Over-explained endings.** This is the most common LLM craft failure editors flag: a closing paragraph that states the theme, or a "she realized that..." coda. Add an automatic diagnostic and a judge question.
- **Voice and the sentence level.** Nothing measures foregrounding or defamiliarisation (Shklovsky; Miall & Kuiken). Have readers mark "striking" passages, then check whether those passages are rare in the corpus or just mannered.
- **Closure as answered questions** (Carroll). The open-question log already allows this: at the end, measure the share of salient questions answered versus deliberately left open.
- **Humor and tonal range.** No prompt asks for comedy, and comedy is a sharp discriminator between models. Add a few comic prompts and a judge question on humor.

## What to cut or simplify

- **Payoff rate as currently defined.** It applies Chekhov's gun to every detail and so penalises realist texture, Barthes' reality effect. Count only details the reader flagged as *promises*.
- **Belief change (B) and insight novelty (6.6).** LLM readers will produce stated themes, and "excluding platitudes" is another judge impression in disguise. Much literary insight isn't a proposition at all. Downgrade both to diagnostics until human calibration shows they track something real.
- **Transformational novelty (6.5).** Too rare to detect reliably at v0; report examples.
- **Far-combination prompts.** "Actuarial tables + grief + octopus" invites quirky whimsy, which is itself an LLM house style. Cap these at 3-4 prompts.

## Specific changes to DESIGN.md

1. §5B: split into **Suspense** (entropy × stakes), **Curiosity** (questions about the past or hidden information), **Surprise**, and **Reinterpretation**. Replace the earned-surprise headline with Reinterpretation.
2. §5B: add character-state inference (interiority and subtext) and a **closure** score from the question log.
3. §5B: restrict payoff rate to flagged promises. Move belief change to §5E.
4. §5E: rename the experiential-interest mix to "unearned-stakes rate". Add an "explained-ending rate".
5. §5A: add humor, interiority and "trusts the reader" to the judge's forced questions.
6. §3: add **Quiet prompts**, where nothing dramatic may happen (for example, siblings clearing out a parent's flat). Add **Voice prompts** (a child narrator, an unreliable first-person narrator, a second-person narrator). Add **Fair-play mystery** prompts, which test postdictability directly, and **Comic** prompts.
7. §3: choose prompts on one split of samples and confirm the separation holds on a held-out split, so the selection doesn't fit noise.
8. §9: add step 0, the human calibration study (risk 3), and step 0b, the negative controls (risk 4). Mark HANNA as a sanity check and remove Tian et al.
9. §4: state the readers' context. Each break should show the reader only the text so far, plus a running memory written in the reader's own words rather than the full text, to approximate human memory limits.
10. Open questions: until the calibration study answers it, show each reader metric's reader-human agreement beside it.
