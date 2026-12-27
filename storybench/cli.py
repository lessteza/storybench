"""Command line: storybench plan | generate | models."""

from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

import httpx
import typer

from storybench.config import DATA, api_key, load_manifest, load_prompts, load_registry
from storybench.llm.cache import Cache
from storybench.llm.client import LLMClient
from storybench.stages.generate import plan_jobs, run_generation
from storybench.stages.judge import run_judging
from storybench.stages.read import run_reading
from storybench import report as report_mod
from storybench.runs import run_dir

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.command()
def plan(manifest: Path) -> None:
    """Show what a manifest would generate, without calling any model."""
    m = load_manifest(manifest)
    jobs = plan_jobs(m)
    by_track = Counter(j.track.name for j in jobs)
    typer.echo(f"{m.run_id}: {len(jobs)} stories, {len(m.writers)} writers")
    for track, n in by_track.items():
        typer.echo(f"  {track}: {n}")


@app.command()
def generate(manifest: Path) -> None:
    """Generate stories. Safe to re-run: cached calls are replayed, failures retried."""
    m = load_manifest(manifest)

    async def main() -> Path:
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key(), concurrency=m.concurrency)
        try:
            return await run_generation(m, client)
        finally:
            await client.aclose()

    out = asyncio.run(main())
    typer.echo(f"wrote {out}")


def _run_stage(manifest: Path, stage) -> None:
    m = load_manifest(manifest)

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key(), concurrency=m.concurrency)
        try:
            return await stage(m, client)
        finally:
            await client.aclose()

    asyncio.run(main())


@app.command()
def judge(manifest: Path) -> None:
    """Pairwise judging with the manifest's judge panel."""
    _run_stage(manifest, run_judging)


@app.command()
def read(manifest: Path) -> None:
    """Chunked reading of every story plus negative controls."""
    _run_stage(manifest, run_reading)


@app.command()
def transform(manifest: Path) -> None:
    """Build a run of rewrites of another run's stories (style-swap test)."""
    from storybench.stages.transform import run_transform
    _run_stage(manifest, run_transform)


@app.command()
def mind(manifest: Path) -> None:
    """Belief-tracking reader on a run's stories plus negative controls."""
    from storybench.stages.mind import run_mind
    _run_stage(manifest, run_mind)


@app.command("mind-hanna")
def mind_hanna(reader: str = typer.Option("claude-sonnet-5.5-cli"), grader: str = typer.Option("claude-haiku-5.5-cli"),
               human: int = typer.Option(96)) -> None:
    """Belief-tracking reader on HANNA human-written stories (for correlation with human ratings)."""
    from storybench.stages.mind import run_hanna

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            await run_hanna(reader, grader, client, human=human)
        finally:
            await client.aclose()

    asyncio.run(main())


@app.command("mind-report")
def mind_report(run_id: str = typer.Option("cross-test"), reader: str = typer.Option("claude-sonnet-5.5-cli")) -> None:
    """Report for the belief-tracking reader: run metrics, controls, HANNA correlations."""
    from storybench.stages.mind import report as mreport
    text = mreport(run_id, DATA / "validation" / f"hanna_mind_{reader}.jsonl")
    (DATA / "validation" / f"mind_report_{run_id}_{reader}.md").write_text(text)
    typer.echo(text)


@app.command()
def continuity(manifest: Path) -> None:
    """Look for contradictions in every story with the manifest's continuity checkers."""
    from storybench.stages.continuity import run_continuity
    _run_stage(manifest, run_continuity)


@app.command()
def originality(manifest: Path) -> None:
    """Which writers tell stories the others do not? (needs at least three writers)"""
    from storybench.stages.originality import run_originality
    _run_stage(manifest, run_originality)


@app.command()
def novelty(manifest: Path) -> None:
    """Novelty v0: abstracts, fidelity check, idea clusters, hit rate."""
    from storybench.stages.novelty import run_novelty
    _run_stage(manifest, run_novelty)


@app.command()
def report(manifest: Path) -> None:
    """Write data/runs/<run_id>/report.md from whatever stages have run."""
    m = load_manifest(manifest)
    text = report_mod.build(m.run_id, load_prompts(m.prompt_set))
    path = run_dir(m.run_id) / "report.md"
    path.write_text(text)
    typer.echo(text)


@app.command("all")
def run_all(manifest: Path) -> None:
    """generate -> judge -> read -> report."""
    generate(manifest)
    judge(manifest)
    read(manifest)
    report(manifest)


@app.command("validate-hanna")
def validate_hanna(reader: str = typer.Option("claude-sonnet-5.5-cli"),
                   per_system: int = typer.Option(12), human: int = typer.Option(36),
                   tag: str = typer.Option("")) -> None:
    """Correlate reader metrics with HANNA human ratings on a stratified sample."""
    from storybench.validate import hanna

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await hanna.run(reader, client, per_system=per_system, human=human,
                                   out_dir=DATA / "validation", tag=tag)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-litbench")
def validate_litbench(judge: str = typer.Option("claude-sonnet-5.5-cli"),
                      n: int = typer.Option(100), start: int = typer.Option(0),
                      prompt: str = typer.Option("v2", help="judge prompt: v1, v2 or v3")) -> None:
    """Pairwise-judge accuracy on LitBench human preference pairs (both orders)."""
    from storybench.validate import litbench

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await litbench.run(judge, client, n=n, out_dir=DATA / "validation", start=start, judge_prompt=prompt)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("check-reinterp")
def check_reinterp(verifier: str = typer.Option("gpt-6.2-sol-codex"),
                   run_id: str = typer.Option("gpt-test"),
                   hanna_reads: str = typer.Option(str(DATA / "validation" / "hanna_reads_gpt-6.2-sol-codex_human96.jsonl"),
                                                   help='"" to skip HANNA')) -> None:
    """Experiment: order-dependent verification of reinterpretation claims."""
    from storybench.validate import reinterp_check

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await reinterp_check.run(verifier, client, run_id=run_id,
                                              hanna_reads=Path(hanna_reads) if hanna_reads else None)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("faceoff")
def faceoff_cmd(judge: str = typer.Option("gpt-6.2-sol-codex"), n: int = typer.Option(150),
                start: int = typer.Option(0, help="0-150 and 150-250 are used; start at 250 for fresh pairs"),
                methods: str = typer.Option("ours,generic,rubric")) -> None:
    """LitBench: our judge vs generic pairwise vs rubric, same model, same pairs."""
    from storybench.validate import faceoff

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await faceoff.run(judge, client, n=n, out_dir=DATA / "validation", start=start,
                                     methods=tuple(methods.split(",")))
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("polish-trap")
def polish_trap_cmd(writers: str = typer.Option("claude-opus-5.5-cli,gpt-6.2-astra-codex"),
                    judges: str = typer.Option("gpt-6.2-sol-codex,claude-sonnet-5.5-cli"),
                    plain_run: str = typer.Option("style-swap"),
                    methods: str = typer.Option("ours,generic,rubric"),
                    both_orders: bool = typer.Option(True)) -> None:
    """Fresh idea in plain prose vs polished cliché, judged three ways."""
    from storybench.validate import polish_trap

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await polish_trap.run(client, cliche_writers=writers.split(","),
                                         judges=judges.split(","), plain_run=plain_run,
                                         methods=tuple(methods.split(",")), both_orders=both_orders)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("sabotage")
def sabotage_cmd(judge: str = typer.Option("claude-sonnet-5.5-cli"), n: int = typer.Option(20),
                 methods: str = typer.Option("ours,v2")) -> None:
    """Does the judge prefer a story to its own shuffled, end-swapped or cut-off copy?"""
    from storybench.validate import sabotage

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await sabotage.run(judge, client, n=n, methods=tuple(methods.split(",")), out_dir=DATA / "validation")
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-pairs")
def validate_pairs(dataset: str = typer.Argument(help="wpb, plotholes or plothole-heads"),
                   judge: str = typer.Option("claude-sonnet-5.5-cli"),
                   methods: str = typer.Option("v2,generic", help="plotholes also takes 'direct'"),
                   n: int | None = typer.Option(None, help="first n pairs only")) -> None:
    """Judge accuracy on pairs with a known answer: human choices on model-written stories, or plot holes."""
    from storybench.validate import pairsets

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await pairsets.run(dataset, judge, client, methods=tuple(methods.split(",")),
                                      out_dir=DATA / "validation", n=n)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-convergent")
def validate_convergent(reader: str = typer.Option("claude-sonnet-5.5-cli"),
                        verifier: str = typer.Option("claude-opus-5.5-cli"),
                        per_stratum: int = typer.Option(20)) -> None:
    """Does our reinterpretation score agree with StoryScope's independent label?"""
    from storybench.validate import convergent

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await convergent.run(reader, verifier, client, per_stratum=per_stratum, out_dir=DATA / "validation")
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-endings")
def validate_endings(reader: str = typer.Option("claude-sonnet-5.5-cli"),
                     verifier: str = typer.Option("claude-opus-5.5-cli"),
                     n: int | None = typer.Option(None, help="first n endings and controls only")) -> None:
    """Reader v1 and v2 against human ratings of story endings, plus shuffled controls."""
    from storybench.validate import endings

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await endings.run(reader, verifier, client, out_dir=DATA / "validation", n=n)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-continuity")
def validate_continuity(model: str = typer.Option("claude-sonnet-5.5-cli"),
                        n: int | None = typer.Option(None, help="first n pairs only")) -> None:
    """Does the single-story continuity check find planted plot holes?"""
    from storybench.validate import continuity_check

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await continuity_check.run(model, client, out_dir=DATA / "validation", n=n)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-whole")
def validate_whole(arm: str = typer.Argument(help="own (each writes a whole story) or retold (same plot)"),
                   n: int = typer.Option(30, help="pairs"), writer: str = typer.Option("claude-opus-5.5-cli"),
                   reader: str = typer.Option("claude-sonnet-5.5-cli"),
                   checker: str = typer.Option("claude-opus-5.5-cli")) -> None:
    """Earned surprise in human against AI stories when neither has a head start."""
    from storybench.validate import whole_stories
    if arm not in ("own", "retold"):
        raise typer.BadParameter("choose own or retold")

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await whole_stories.run(arm, writer, reader, checker, client, n=n, out_dir=DATA / "validation")
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-closeness")
def validate_closeness(judge: str = typer.Option("claude-sonnet-5.5-cli"),
                       dry_run: bool = typer.Option(False, help="count the calls and score the dumb rules only")) -> None:
    """Can a model tell which of two stories is closer to a third? (the question originality rests on)"""
    from storybench.validate import closeness

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await closeness.run(judge, client, out_dir=DATA / "validation", dry_run=dry_run)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-meaning")
def validate_meaning(part: str = typer.Argument(help="write | judge | people"), kind: str = typer.Argument(help="arc | symbol | takeaway"),
                     judge: str = typer.Option("claude-sonnet-5.5-cli"), writer: str = typer.Option("claude-opus-5.5-cli"),
                     start: int = typer.Option(0, help="people: first pair"), pairs: int = typer.Option(48, help="people, takeaway")) -> None:
    """Character arcs, symbols, takeaways: do they work?"""
    from storybench.validate import meaning
    if part not in ("write", "judge", "people") or kind not in ("arc", "symbol", "takeaway") or (part, kind) == ("write", "takeaway"):
        raise typer.BadParameter("write | judge | people, with arc | symbol | takeaway; takeaway needs no write")
    out = DATA / "validation" / "meaning"

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            if part == "write":
                return await meaning.write(kind, client, out_dir=out, writer_id=writer)
            if kind == "takeaway":
                return await meaning.takeaway(client, out_dir=out, judge_id=judge, pairs=pairs if part == "people" else 0)
            if part == "judge":
                return await meaning.judge(kind, client, out_dir=out, judge_id=judge)
            return await meaning.people(kind, client, out_dir=out, judge_id=judge, start=start)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-professional")
def validate_professional(kind: str = typer.Argument(help="arc | symbol"),
                          reader_root: Path = typer.Argument(help="0_1_datasets_preparation of a clone of grmarco/the-reader-is-the-metric"),
                          judge: str = typer.Option("claude-sonnet-5.5-cli"), writer: str = typer.Option("claude-opus-5.5-cli"),
                          flat: bool = typer.Option(False, help="arc: remove paragraph breaks on both sides")) -> None:
    """Arcs and symbols in New Yorker and model stories, against expert writers' answers."""
    from storybench.validate import meaning
    if kind not in ("arc", "symbol"):
        raise typer.BadParameter("arc | symbol")

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await meaning.professional(kind, client, out_dir=DATA / "validation" / "meaning", judge_id=judge, writer_id=writer, root=reader_root, flat=flat)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-payoff-checked")
def validate_payoff_checked(part: str = typer.Argument(help="known | people"), judge: str = typer.Option("claude-sonnet-5.5-cli"),
                            checker: str = typer.Option("claude-opus-5.5-cli")) -> None:
    """The payoff question, each claimed pair of lines checked by another model. people needs: validate-planted people payoff --start 300"""
    from storybench.validate import checked
    if part not in ("known", "people"):
        raise typer.BadParameter("known | people")

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await checked.run(part, client, out_dir=DATA / "validation", judge_id=judge, checker_id=checker)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-arena")
def validate_arena(measure: str = typer.Argument(help="judge | humor | goal | payoff | arc | simple | rubric | report | compare | models"), judge: str = typer.Option("claude-sonnet-5.5-cli"),
                   year: str = typer.Option("", help="2024 for the older release, else 2025")) -> None:
    """Judge and separate measures against Arena votes on stories by recent models."""
    from storybench.validate import arena
    if measure not in (*arena.MEASURES, *arena.OTHERS, "report", "compare", "models"):
        raise typer.BadParameter(f"choose from {', '.join((*arena.MEASURES, *arena.OTHERS))}, report, compare, models")
    out = DATA / "validation" / "arena"
    if measure == "models":
        return typer.echo(arena.models_report(out, DATA / "external" / "arena-board", judge, year))
    if measure in ("report", "compare"):
        return typer.echo((arena.report if measure == "report" else arena.compare_judges)(out, judge))

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await arena.run(measure, client, root=DATA / "external" / ("arena100k" if year == "2024" else "arena140k"), out_dir=out,
                                   judge_id=judge, year=year)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-current")
def validate_current(root: Path = typer.Argument(help="clone of lechmazur/writing"), part: str = typer.Option("ours", help="theirs | ours | report"),
                     judge: str = typer.Option("claude-sonnet-5.5-cli")) -> None:
    """Do model judges rank current models as people do? Another benchmark's stories and ranking, Arena's scores."""
    from storybench.validate import current
    board, out = DATA / "external" / "arena-board", DATA / "validation" / "current"
    if part == "theirs":
        return typer.echo(current.theirs_report(root, board))
    if part == "report":
        return typer.echo(current.report(root, board, out, judge))

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await current.run(client, root=root, board_root=board, out_dir=out, judge_id=judge)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-table")
def validate_table(root: Path = typer.Argument(help="clone of lechmazur/writing"), part: str = typer.Option("all", help="continuity | originality | all | report | placebo | fresh"),
                   judge: str = typer.Option("claude-sonnet-5.5-cli"), verifier: str = typer.Option("claude-opus-5.5-cli")) -> None:
    """Holds together and originality for the models of validate-current: do they add to the overall judge?"""
    from storybench.validate import current, table
    board, out = DATA / "external" / "arena-board", DATA / "validation" / "current"
    models = sorted(current.STORIES)

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            if part in ("continuity", "all"):
                await table.run_continuity(client, root=root, models=models, out_dir=out, checker=judge, verifier=verifier)
            if part in ("originality", "all"):
                await table.run_originality(client, root=root, models=models, out_dir=out, judge=judge)
            if part == "placebo":
                await table.run_placebo(client, root=root, out_dir=out, judge=judge)
            if part == "fresh":
                await table.run_continuity(client, root=root, models=models, out_dir=out, checker=judge, verifier=None,
                                           start=table.BRIEFS, name="table_continuity_fresh")
        finally:
            await client.aclose()

    if part != "report":
        asyncio.run(main())
    if part in ("all", "report"):
        typer.echo(table.report(root, board, out, judge))
    if part == "placebo":
        typer.echo(table.placebo_report(out, judge))
    if part == "fresh":
        typer.echo(table.fresh_report(out, judge))


@app.command("validate-planted")
def validate_planted(part: str = typer.Argument(help="write | judge | guess | people"),
                     exp: str = typer.Argument("threat", help="threat | hint | payoff | uncertainty"),
                     judge: str = typer.Option("claude-sonnet-5.5-cli"),
                     writer: str = typer.Option("claude-opus-5.5-cli"),
                     start: int = typer.Option(0, help="people: first pair; -1 = broken copies instead")) -> None:
    """Planted strengths: do the parts of a story work together?"""
    from storybench.validate import planted
    if part not in ("write", "judge", "guess", "people") or exp not in planted.PLAN or {"guess": "hint", "people": "payoff"}.get(part, exp) != exp:
        raise typer.BadParameter("write | judge with threat | hint | payoff | uncertainty; guess with hint; people with payoff")

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            if part == "people":
                return await planted.people(client, out_dir=DATA / "validation", judge_id=judge, start=start)
            return await planted.run(part, exp, client, out_dir=DATA / "validation", judge_id=judge, writer_id=writer, progress=typer.echo)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-grid")
def validate_grid(part: str = typer.Argument(help="screen | edit | judge | across | people"),
                  factors: str = typer.Option("goal,inner,humor,threat"),
                  judge: str = typer.Option("claude-sonnet-5.5-cli"),
                  editor: str = typer.Option("claude-opus-5.5-cli"),
                  n: int = typer.Option(14, help="stories"),
                  pool: str = typer.Option("pilot", help="pilot | main: which candidate stories")) -> None:
    """The factor grid: does each measure see its own factor weakened, and only that?"""
    from storybench.validate import grid
    chosen = tuple(factors.split(","))
    if part not in grid.PARTS or not set(chosen) <= set(grid.FACTORS):
        raise typer.BadParameter(f"parts: {', '.join(grid.PARTS)}; factors: {', '.join(grid.FACTORS)}")

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await grid.run(part, client, out_dir=DATA / "validation", judge_id=judge, editor_id=editor,
                                  factors=chosen, n=n, pool=pool)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-polish")
def validate_polish(judge: str = typer.Option("claude-sonnet-5.5-cli"), editor: str = typer.Option("claude-opus-5.5-cli"),
                    n: int = typer.Option(30, help="stories"),
                    fair: bool = typer.Option(False, help="instead: do typos decide comparisons between different stories?"),
                    writer: str = typer.Option("claude-opus-5.5-cli", help="model writer, with --fair")) -> None:
    """Does the judge prefer a human story once a model has reworded a little of it?"""
    from storybench.validate import polish

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            if fair:
                return await polish.run_fair(client, out_dir=DATA / "validation", judge_id=judge, editor_id=editor,
                                             writer_id=writer, n=n)
            return await polish.run(client, out_dir=DATA / "validation", judge_id=judge, editor_id=editor, n=n)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-humans")
def validate_humans(reader_root: Path = typer.Argument(help="0_1_datasets_preparation of a clone of grmarco/the-reader-is-the-metric"),
                    depth_root: Path = typer.Argument(help="clone of PlusLabNLP/psychdepth"),
                    judge: str = typer.Option("claude-sonnet-5.5-cli"), writer: str = typer.Option("claude-opus-5.5-cli")) -> None:
    """Does the judge give human writers as many wins against models as people do?"""
    from storybench.validate import humans

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await humans.run(client, out_dir=DATA / "validation", judge_id=judge, writer_id=writer,
                                    reader_root=reader_root, depth_root=depth_root)
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("validate-turns")
def validate_turns(stage: str = typer.Argument(help="prepare | deal | report"),
                   root: Path | None = typer.Option(None, help="Private study directory"),
                   implicit: bool = typer.Option(False, "--implicit", help="Single match and implicit openings (E49–50)")) -> None:
    """Prepare or score blind plot and payoff tests. Never contacts a model."""
    import json

    from storybench.validate import turns

    root = root or DATA / "validation" / ("implicit" if implicit else "turns")
    typer.echo(json.dumps(turns.run(stage, root, implicit=implicit), indent=2))


@app.command("validate-passages")
def validate_passages(study: str = typer.Argument(help="interest | repetition | plot-style | reader-link | plot-fit"),
                      pilot: bool = typer.Option(False, "--pilot", help="Include saved pilot data in the similarity tests.")) -> None:
    """Run local validation (E42–46). Prints JSON totals. No generation or remote judge."""
    import json

    if study == "repetition":
        from storybench.validate import repetition
        result = repetition.run(pilot=pilot)
    elif study == "plot-style":
        from storybench.validate import plot_style
        result = plot_style.run(pilot=pilot)
    elif study == "plot-fit":
        from storybench.validate import plot_fit
        result = plot_fit.run(pilot=pilot)
    elif study == "reader-link" and not pilot:
        from storybench.validate import reader_link
        result = reader_link.run()
    elif study == "interest" and not pilot:
        from storybench.validate import engagement
        result = engagement.run()
    else:
        raise typer.BadParameter("choose interest, reader-link, repetition, plot-style or plot-fit. Only the last three take --pilot.")
    typer.echo(json.dumps(result, indent=2, allow_nan=False))


@app.command("validate-interest")
def validate_interest(part: str = typer.Argument(help="pull-known | pull-people | payoff-known | payoff-people"),
                      model: str = typer.Option("claude-sonnet-5.5-cli"),
                      dry_run: bool = typer.Option(False, help="only count the calls")) -> None:
    """Test two new measures of interest: pull (which half would you finish?) and payoff (does the ending beat the obvious?)"""
    from storybench.validate import interest
    if part not in interest.PARTS:
        raise typer.BadParameter(f"choose from {', '.join(interest.PARTS)}")
    if dry_run:
        typer.echo(f"{part}: up to {interest.count_calls(part)} calls to {model}")
        return

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            return await interest.run(part, model, client, out_dir=DATA / "validation")
        finally:
            await client.aclose()

    typer.echo(asyncio.run(main()))


@app.command("sameness")
def sameness_cmd() -> None:
    """How alike four labs' stories are, from GPT-5 judgments released by Thennal and Hatzel. No model calls."""
    from storybench.validate.closeness import load_triplets, sameness_report
    typer.echo(sameness_report(load_triplets()))


judge_app = typer.Typer(no_args_is_help=True, help="Test any story judge on pairs with a known answer.")
app.add_typer(judge_app, name="judge-test")


def _suites(text: str) -> tuple[str, ...]:
    from storybench.judgetest import SUITES
    chosen = SUITES if text == "all" else tuple(text.split(","))
    if bad := set(chosen) - set(SUITES):
        raise typer.BadParameter(f"unknown test {', '.join(sorted(bad))}; choose from {', '.join(SUITES)}")
    return chosen


def _write_card(card: dict, out: Path) -> None:
    import json
    import re
    from storybench.judgetest import card_markdown
    out.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9.]+", "-", card["judge"]).strip("-")
    (out / f"{stem}.json").write_text(json.dumps(card, indent=1) + "\n")
    (out / f"{stem}.md").write_text(card_markdown(card))
    typer.echo(card_markdown(card))
    typer.echo(f"wrote {out / stem}.json and .md")


@judge_app.command("export")
def judge_export(out: Path, suites: str = typer.Option("all")) -> None:
    """Write the questions (no answers) as JSON lines, for a judge that runs elsewhere."""
    from storybench.judgetest import export
    n = export(out, _suites(suites))
    typer.echo(f'wrote {n} questions to {out}. Answer each with {{"id": "...", "winner": "A" | "B" | "tie"}}, one per line.')


@judge_app.command("score")
def judge_score(answers: Path, name: str = typer.Option(..., help="what to call this judge"),
                suites: str = typer.Option("all"), out: Path = typer.Option(DATA / "judge-cards")) -> None:
    """Score a file of answers and write the judge's card."""
    from storybench.judgetest import build_items, make_card, read_answers
    _write_card(make_card(name, build_items(_suites(suites)), read_answers(answers)), out)


@judge_app.command("run")
def judge_run(judge: str = typer.Option("claude-sonnet-5.5-cli"),
              method: str = typer.Option("v2", help="v1, v2, v3 or generic"),
              template: Path | None = typer.Option(None, help="your own prompt, with {prompt}, {a} and {b}, "
                                                              'asking for a last line "WINNER: A" or "WINNER: B"'),
              suites: str = typer.Option("all"), out: Path = typer.Option(DATA / "judge-cards"),
              dry_run: bool = typer.Option(False, help="only say how many model calls it would make"),
              cached_only: bool = typer.Option(False, help="use saved answers, call no model")) -> None:
    """Ask a model from the registry every question and write its card."""
    from storybench.judgetest import ask, build_items, item_request, make_card
    spec, items = load_registry()[judge], build_items(_suites(suites))
    text = template.read_text() if template else None

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            new = sum(not client.is_cached(item_request(spec, i, method, text)) for i in items)
            typer.echo(f"{len(items)} questions, {new} need a new call to {judge}")
            return None if dry_run else await ask(client, spec, items, method, text, cached_only=cached_only)
        finally:
            await client.aclose()

    result = asyncio.run(main())
    if result is None:
        return
    answers, errors = result
    for e in errors:
        typer.echo(f"problem: {e}")
    if not answers:
        typer.echo("no answers, so no card")
        raise typer.Exit(1)
    _write_card(make_card(f"{judge}, {template.stem if template else method}", items, answers), out)


@judge_app.command("compare")
def judge_compare(cards: list[Path]) -> None:
    """One table from several card .json files."""
    import json
    from storybench.judgetest import compare
    typer.echo(compare([json.loads(c.read_text()) for c in cards]))


@app.command()
def view(manifest: Path) -> None:
    """Write viewer.html: browse a run's stories with their scores."""
    from storybench.viewer import build_viewer
    m = load_manifest(manifest)
    typer.echo(f"wrote {build_viewer(m.run_id, m.prompt_set)}")


@app.command("vote-page")
def vote_page(manifest: Path, n: int = typer.Option(30, help="pairs per rater"), seed: int = typer.Option(0)) -> None:
    """Write vote.html: a blind A/B page to send to human readers."""
    from storybench.viewer import build_vote_page
    m = load_manifest(manifest)
    path, k = build_vote_page(m.run_id, m.prompt_set, n, seed)
    typer.echo(f"wrote {path} ({k} pairs). Send that file; keep vote_key.json to yourself.")


@app.command("vote-humans")
def vote_humans(n: int = typer.Option(10, help="pairs, shortest first"), writer: str = typer.Option("claude-opus-5.5-cli"),
                editor: str = typer.Option("claude-opus-5.5-cli"),
                personal: bool = typer.Option(False, help="other pairs, and also ask how close each story is to the reader")) -> None:
    """Write a blind page: a human story against a current model's story for the same prompt."""
    from storybench.validate import humanvotes

    async def main():
        client = LLMClient(Cache(DATA / "cache.sqlite"), api_key())
        try:
            pairs = await humanvotes.load(client, writer, editor)
            if personal:  # the pairs after the ten of the first page
                return humanvotes.build_page(pairs, n, d=humanvotes.PERSONAL_FOLDER, skip=10, questions=humanvotes.PERSONAL, name="personal")
            return humanvotes.build_page(pairs, n)
        finally:
            await client.aclose()

    path, k = asyncio.run(main())
    typer.echo(f"wrote {path} ({k} pairs). Send that file; keep vote_key.json to yourself.")


@app.command("vote-humans-report")
def vote_humans_report(votes: list[Path], personal: bool = typer.Option(False)) -> None:
    """Do readers prefer the human stories the judge turned down?"""
    from storybench.validate import humanvotes
    typer.echo((humanvotes.personal_report if personal else humanvotes.report)(votes))


@app.command("vote-holes")
def vote_holes(n: int = typer.Option(12, help="pairs, shortest first"), seed: int = typer.Option(0)) -> None:
    """Write a blind page asking people which of two near-identical tales is better; one has a plot hole."""
    from storybench.viewer import build_hole_page
    path, k = build_hole_page(n, seed)
    typer.echo(f"wrote {path} ({k} pairs). Send that file; keep vote_key.json to yourself.")


@app.command("vote-holes-report")
def vote_holes_report(votes: list[Path]) -> None:
    """Do people avoid plot holes, and does the judge?"""
    from storybench.runs import read_jsonl
    from storybench.viewer import hole_report
    judged = read_jsonl(DATA / "validation" / "pairs_plotholes_claude-sonnet-5.5-cli_v2-generic-direct.jsonl")
    typer.echo(hole_report(votes, judged=[r for r in judged if r["method"] != "direct"]))


@app.command("human-report")
def human_report_cmd(manifest: Path, votes: list[Path]) -> None:
    """Human win rates, and how often each LLM judge agrees with people."""
    from storybench.viewer import human_report
    m = load_manifest(manifest)
    text = human_report(m.run_id, votes)
    (run_dir(m.run_id) / "human_report.md").write_text(text)
    typer.echo(text)


@app.command()
def models() -> None:
    """Check every registry slug against OpenRouter's public model list."""
    listed = {m["id"] for m in httpx.get("https://openrouter.ai/api/v1/models", timeout=60).json()["data"]}
    for spec in load_registry().values():
        mark = "ok     " if spec.slug in listed else "MISSING"
        typer.echo(f"{mark} {spec.id:18} {spec.slug}")


if __name__ == "__main__":
    app()
