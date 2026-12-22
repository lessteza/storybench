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
