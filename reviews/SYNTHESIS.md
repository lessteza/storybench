# Review synthesis (5 Opus reviewers, 2026-12-05)

Full reviews in this folder: methodology.md, narrative-science.md, novelty.md, red-team.md, engineering.md.

## Where they agree (4-5 reviewers)

1. **Whether an LLM reader stands in for a human reader is the central unproven assumption.**
   HANNA has GPT-2-era stories and noisy "surprise" labels, LitBench compares human stories with human stories, and TTCW rewards anything that tells human from AI writing.
   None of them can show that the benchmark separates *frontier* models.
   -> A small human calibration on frontier stories, early: ~40 stories x ~15 readers at the same chunk breaks, or ~200 pairs.
   -> Negative controls that must score near zero: shuffled paragraphs, swapped endings, template stories.
   -> A one-pass reader first; the chunked reader (~6x cost) must beat it.
2. **The headline score double-counts and shifts with the model pool.**
   Earned surprise appears in B, in the value gate and in insight novelty; quality is in the gate too, so A and B each carry about 40%.
   -> Lead with the per-axis profile, no product of percentiles, scale against a frozen reference set, and publish how the axes correlate.
3. **Choosing prompts by how well they separate the pilot models is circular.**
   -> Choose with half the pilot data and score with the other half (IRT), and keep some prompts every model fails as headroom.
4. **Novelty, section 6, needs rework.**
   - The LLM abstraction step homogenizes stories -> a fidelity check (the summary must pick out its own story among 10 others) and 2+ summarizers from different families.
   - "Unguessability" rewards vagueness and duplicates surprise -> replace it with **idea rarity**: how rare a story's central idea is among a large frozen pool of stories for the same prompt.
   - Human nearest-neighbor -> a **"borrowed" flag**, not a continuous score; check it with planted retellings.
   - Value gate -> **hit rate**: the share of samples that are both novel and above a value bar, also reported for each model's best 10%.
   - Trope rarity, transformational novelty and insight novelty -> diagnostics only.
5. **Gaming the AI readers.** A model tuned against stand-ins for the readers can beat surprise and novelty.
   -> A secret reader family for each release (including a base model), and flag models whose score drops sharply on it.
6. **Contamination.** Prompts sent to an API are effectively public.
   -> Treat a prompt as burned once sent; score mainly on never-sent prompts, and report each model's gap between fresh and reused prompts.

## Narrative-science additions
- Separate **suspense** (outcome uncertainty × stakes), **curiosity** (open questions about what already happened) and **surprise**, following Brewer & Lichtenstein and Sternberg. Report three curves.
- The headline should be **reinterpretation**, not twist-surprise, so quiet, well-built stories aren't penalized and the benchmark doesn't push models toward twists.
- Missing: emotional interest (it isn't "borrowed"), character interiority, subtext (what the reader infers but the text never states), over-explained endings, voice, humor.
- Prompt gaps: quiet, voice-driven, fair-play mystery and comic prompts; cap far-combination prompts, which reward whimsy.

## Statistics
- Bootstrap that resamples prompts, samples and judges, or a mixed-effects Bradley-Terry model; a power calculation (~800+ comparisons to tell a 55/45 win rate apart).
- A fixed judge panel, so every model is scored on the same scale; length and style as terms in the Bradley-Terry model.

## Engineering
- Pilot: ~4,800 stories, ~300k calls, roughly $4-25k depending on judge tier, ~2-3 days because of rate limits.
- Stack: uv, pydantic, httpx adapters, DuckDB and Parquet, a request-hash cache (which also makes runs resumable), run manifests and lock files, and a static leaderboard and story viewer.
- OpenRouter: pin one provider, turn fallbacks off, and require it to honour every parameter.
- Data caveats: LitBench's test set is only Reddit ids to re-fetch; TTCW only links its New Yorker stories; HANNA and LitBench licenses are unclear.
- Generate the pilot stories early (weeks 2-3), because HANNA can't show how the metrics behave on frontier prose.

## Where they disagree, and my call
- **Judge panel from vendors not under test** (methodology) vs. testing all frontier vendors. That's impossible if every frontier vendor is tested.
  My call: a fixed panel across families, with each judge as a random effect, self-family judgments dropped, and their effect estimated and reported.
- **Cut the long track** (methodology) vs. length being a question you care about. My call: defer it until the main track gives the same results on a re-run; don't cut it.
- **Belief change:** narrative science says diagnostic only; my draft made it a metric. I agree with demoting it.
