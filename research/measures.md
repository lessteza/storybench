# The list of measures (2026-12-23)

Every factor that taxonomies of story interest name, merged into one list, each with a test it can fail. A factor enters the
benchmark only after it passes. "Described" means we may report it but never count more as better.

## Taxonomies merged

| Short name | Source | What it lists | Read |
|---|---|---|---|
| S79 | Schank 1979 | Unexpectedness, personal relatedness, absolute interests (death, danger, sex) | through B19 |
| B19 | Behrooz 2019, [dissertation](https://escholarship.org/uc/item/3sm8s1zd) ch. 3 | Cognitive interest; five experiential types: instinctive, common life themes, topics, reminiscence, implicit familiarity | chapter |
| K21 | Bae, Jang, Kim and Park 2021, [ICIDS](https://link.springer.com/chapter/10.1007/978-3-030-92300-6_45) | Cognitive: goal, novelty, inference, schema violation. Emotional: empathy, external emotions, humor, outcome valence | **abstract only**; definitions below are ours |
| H22 | Chhun et al. 2022, [HANNA](https://arxiv.org/abs/2208.11646) | Relevance, coherence, empathy, surprise, engagement, complexity | yes |
| Y24 | Yang and Jin 2024, [survey](https://arxiv.org/abs/2408.14622) | 17 aspects used in papers, from grammar to character development and ending | table 3 |
| N25 | [Narrative surprise](https://aclanthology.org/2025.wnu-1.7/) 2025 | Six criteria for endings: starts something new, predictability, sense afterwards, importance, breaks a rule of the world, valence | yes |
| F26 | Mire et al., [Social Story Frames](https://arxiv.org/abs/2512.15925) | Ten reader responses, among them explanation, prediction, character judgement, moral, feeling for characters, suspense, curiosity, surprise, absorption | taxonomy section |
| A14 | Reader absorption scales ([Busselle and Bilandzic 2009](https://opus.bibliothek.uni-augsburg.de/opus4/frontdoor/index/index/docId/39512); Kuijpers et al. 2014) | Understanding, attention, emotional engagement, imagery, presence | search summary |

## The list

Reader agreement *r* is the correlation between two readers of the same story after removing each reader's harshness
(`scripts/reader_agreement.py`). E = 120 endings, four readers. P = Psychological Depth, five readers.
C = [the 65 stories](https://github.com/grmarco/the-reader-is-the-metric) written to one comic prompt.

| # | Measure | In | One-sentence question | Edit that should lower it | Human data | Status |
|---|---|---|---|---|---|---|
| | **Cognitive** | | | | | |
| 1 | Open question (Pull) | K21 inference, B19, F26 | Which unfinished story would you read on, because of a line that raises a question? | Answer the question where it is raised | 100 LitBench pairs: 0.55 | **dropped** (E13): rejects nonsense, does not follow people |
| 2 | Hint and payoff | B19, F26 | Does something early turn out to matter later? | Remove the hint, keep the twist | LitBench 0.69, then 0.65 | **not scored** (E23, E27): near perfect on planted hints, fooled by shuffled stories, no sure lead over length. A second model as checker helps, not enough (E31) |
| 3 | Surprise that makes sense | S79, H22, N25 | Was the ending hard to guess, and does it fit afterwards? | Replace with the obvious ending; with a random one | E: sense afterwards *r* 0.53, predictable 0.33 | **dropped** twice: self-rated version, and Payoff (E14) |
| 4 | Broken expectation | S79, K21 schema violation, N25 | Does an event break how such situations normally go? | Replace the odd event with the usual one | E: *r* 0.37; 2018 animations 0.55 | sees its factor, but the judge overrates oddity for itself (E22) |
| 5 | Original idea | K21 novelty | Which two stories share an idea? | (compared across stories) | people 0.80 | passed E11, **fails its placebo** when ranking writers (E38); repair untested |
| 6 | Goal and stakes | K21 goal, N25 importance | What does someone want, and what do they lose if they fail? | Delete the want and the cost, keep the events | E: importance *r* 0.50; LitBench 0.52 | **passes the grid; description only** (E19); Arena 0.55, below length (E33) |
| 7 | Makes sense | H22, Y24, A14, B19 (coping) | Which two lines contradict each other? | Insert a contradiction | planted | **in use** (continuity 0.78; mean severity on 23 models, E38) |
| 8 | Depth of detail | H22 complexity, Y24 | Do details do work in the story? | Replace specific details with general words | P: *r* 0.19 | new |
| | **Emotional** | | | | | |
| 9 | Inner life (empathy) | K21, H22, F26, A14 | Which line lets you feel what a character feels? | Delete thoughts and feelings, keep the events | P: *r* 0.22 | sees its factor, but answers to humor too (E19) |
| 10 | Threat and suspense | S79, B19 instinctive, F26 | Is something bad possible, and is it undecided? | Say early that all ends well | 2018 animations: threat over plain 72% | sees its factor, narrowly misses the control (E19) |
| 11 | Humor | K21 | Which line is meant to be funny, and does it work? | Rewrite the joke as a plain statement | C: *r* 0.63; LitBench 0.61 | **passes the grid**, 0.61 on LitBench, 0.63 on Arena, never surely above length (E19, E33): description |
| 12 | Emotional movement | K21 external emotions | Does the feeling at the end differ from the start? | Flatten the middle | P: evoked emotion *r* 0.12 | word-count version failed (E12) |
| 13 | Distinct characters | Y24, F26 | Could you tell who is speaking without the names? | Make everyone speak alike | C: *r* 0.70, but for keeping to given characters | new |
| 14 | Imagery | A14, Y24 | Which line can you picture? | Replace the image with a summary | none | new |
| 15 | Meaning | F26 moral, Y24 | What is it about beyond its events, unstated? | State the moral outright at the end | none | **stopped**: a takeaway is nearly always there and does not predict votes, 0.46 (E30) |
| 16 | Earned change | requested 23 December | Does an event act on who the character is, and the ending follow? | Replace the cause with an unrelated event | LitBench 0.54 | **short plain stories only, description**: fails against experts on literary stories, 0.43 (E28, E32); Arena 0.52 |
| 17 | Symbol that changes | requested 23 December | Does a thing return meaning more? | Let it return unchanged | none | silent on short stories (E29); passes a weak test on professional ones, 0.64 with experts (E32) |
| | **Described, never scored** | | | | | |
| 18 | Outcome valence | K21, N25 | Does it end well? | | E: *r* 0.71, link with liking -0.09 | described |
| 19 | Common life themes | B19 | Which themes does a model keep choosing? | | StoryScope, 10,000 prompts | **described** (E25): models prefer growth, repair and identity |
| | **Not measurable without knowing the reader** | | | | | |
| 20 | Topic, reminiscence, implicit familiarity | S79, B19 | | HANNA +0.01 | no trace in existing ratings (E26); voting page ready |

Left out: relevance, grammar and fluency (they check obedience and language, not interest), and overall engagement, which is
what the list is meant to explain.

## What the human ratings can and cannot tell us

- **In endings, three criteria go with liking and three do not.** Across *different* readers, the link with "winner" is 0.38 for
  starting something new, 0.33 for sense afterwards, 0.30 for importance; -0.07 for predictable, -0.09 for breaking a
  rule and -0.09 for a happy or sad outcome (90% intervals of the last three reach zero). Oddity by itself does not please,
  as in the 2018 animations.
- **Ratings on a scale barely separate the factors.** In HANNA each factor's link with engagement, corrected for noise, is
  0.74 to 1.00. That looks like one impression under five names. Much of it is the writer: HANNA mixes weak and strong
  systems. Among stories by the same writer, two readers agree at only 0.03 to 0.11 on every factor except relevance (0.27),
  too little to say whether the factors differ.
- So a correlation with such ratings cannot validate a factor. A judge that only knows "good writer or bad" would pass.

## The common test: the factor grid

The same stories, each in several versions: one factor lowered at a time (the edit in the table), plus a control edit of
the same size that lowers none. The same model makes all versions, so traces of editing cannot give the answer away.

1. **Sees its own edit:** the measure prefers the original at least 75% of the time.
2. **Ignores the control:** 40-60%.
3. **Ignores the other factors' edits:** its own edit moves it clearly more than any other does (interval of the difference
   above zero). *This is the step rating scales cannot do, and we know of no story benchmark that reports it.*
4. **People care:** where human choices exist, it agrees with them above chance and above length and topic words.

Passing 1-3 makes it a diagnostic ("this model's stories lack stakes"). Only 4 lets it count towards a score. Measures that
fail 3 together are merged. Before use, a person checks a sample of edits, because an edit may lower two things at once.

**Pilot (run on 23 December, see `plan-2026-12-23c.md` and the results; the final design differs in its control):** goal and stakes, inner life, humor, threat. 10 human-written stories that contain each factor; 4 lowered
versions plus 1 control = 50 edits; 4 questions x 5 comparisons x 10 stories x 2 orders = 400 judgments; 450 calls. Ten
stories only show whether the edits work and whether large effects exist.
**Predictions:** own edit seen: inner life 0.90, humor 0.85, goal 0.75, threat 0.75. Step 3 is the risk: goal and threat
will be confused with each other, since a threat is a stake.
