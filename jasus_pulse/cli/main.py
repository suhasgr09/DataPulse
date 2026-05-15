from __future__ import annotations

import shutil
from datetime import timedelta
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table

from ..config import JasusPulseConfig

console = Console()


@click.group()
def cli():
    pass


@cli.command()
@click.option("--config", "config_path", default=None, help="Path to config file")
def init(config_path):
    """Initialise jasus-pulse in the current directory."""
    target = Path("jasus-pulse.yaml")
    if target.exists():
        if not click.confirm("jasus-pulse.yaml already exists. Overwrite?", default=False):
            console.print("[yellow]Aborted.[/yellow]")
            return

    src = Path(__file__).resolve().parents[3] / "config" / "jasus-pulse.yaml"
    if src.exists():
        shutil.copy(src, target)
    else:
        target.write_text(
            "storage:\n  backend: sqlite\n  path: ./jasus-pulse.db\n"
            "detection:\n  warmup_runs: 20\n  sensitivity: normal\n"
            "ai:\n  provider: claude\n  model: claude-sonnet-4-6\n  fallback_to_template: true\n"
            "alerting:\n  channels: []\npipelines: {}\n"
        )

    # Create the database / tables by instantiating storage
    try:
        cfg = JasusPulseConfig.load(str(target))
        from ..storage.sqlite import SQLiteStorage
        SQLiteStorage(cfg.storage_path)
    except Exception:
        pass

    env_example = Path(".env.example")
    if not env_example.exists():
        env_example.write_text(
            "ANTHROPIC_API_KEY=your_api_key_here\n"
            "JASUS_PULSE_AI_PROVIDER=claude\n"
            "JASUS_PULSE_DB_PATH=./jasus-pulse.db\n"
        )

    console.print(Panel.fit(
        "[bold green]Jasus-Pulse initialised[/bold green]\n\n"
        "Next steps:\n"
        "  1. Set [bold]ANTHROPIC_API_KEY[/bold] in your environment (or .env)\n"
        "  2. Edit [bold]jasus-pulse.yaml[/bold] to configure alerting channels\n"
        "  3. Wrap your pipeline function with [bold]@JasusPulse().monitor()[/bold]",
        title="jasus-pulse init",
    ))


@cli.command()
@click.option("--config", "config_path", default=None)
def status(config_path):
    """Show monitoring status for all tracked pipelines."""
    cfg = JasusPulseConfig.load(config_path)
    from ..storage.sqlite import SQLiteStorage
    from ..core.baseline import BaselineEngine

    storage = SQLiteStorage(cfg.storage_path)
    baseline_engine = BaselineEngine(storage, cfg)
    names = storage.get_pipeline_names()

    if not names:
        console.print("[dim]No pipelines tracked yet. Run your pipeline with Jasus-Pulse to start monitoring.[/dim]")
        return

    table = Table(title="Pipeline Status", show_lines=True)
    table.add_column("Pipeline", style="cyan")
    table.add_column("Total Runs", justify="right")
    table.add_column("Last Run")
    table.add_column("Warm?", justify="center")
    table.add_column("Warmup", justify="right")
    table.add_column("Anomalies (24h)", justify="right")
    table.add_column("Sensitivity")

    for name in names:
        stats = storage.get_pipeline_stats(name)
        recent = storage.get_recent_anomalies(name, hours_back=24)
        is_warm = baseline_engine.is_warm(name)
        progress = baseline_engine.get_warmup_progress(name)
        sensitivity = cfg.get_pipeline_sensitivity(name)

        last_run = stats.get("last_run_timestamp")
        last_run_str = last_run.strftime("%Y-%m-%d %H:%M") if last_run else "-"
        warm_str = "[green]Yes[/green]" if is_warm else "[yellow]No[/yellow]"
        anomaly_count = len(recent)
        anomaly_str = f"[red]{anomaly_count}[/red]" if anomaly_count else "0"

        table.add_row(
            name,
            str(stats.get("total_runs", 0)),
            last_run_str,
            warm_str,
            f"{progress * 100:.0f}%",
            anomaly_str,
            sensitivity,
        )

    console.print(table)

    not_warm = [n for n in names if not baseline_engine.is_warm(n)]
    if not_warm:
        console.print()
        with Progress(TextColumn("[progress.description]{task.description}"), BarColumn(), TextColumn("{task.percentage:.0f}%")) as bar:
            for name in not_warm:
                p = baseline_engine.get_warmup_progress(name)
                task = bar.add_task(f"[cyan]{name}[/cyan] warmup", total=100, completed=int(p * 100))


@cli.command()
@click.argument("pipeline_name")
@click.option("--config", "config_path", default=None)
def baseline(pipeline_name, config_path):
    """Show baseline statistics for a pipeline."""
    cfg = JasusPulseConfig.load(config_path)
    from ..storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(cfg.storage_path)

    # Fetch all strata for this pipeline
    strata_found = False
    for stage in ["full", "extract", "transform", "load"]:
        for stratum_row in _iter_strata(storage, pipeline_name, stage):
            bl = storage.get_baseline(pipeline_name, stage, stratum_row)
            if bl is None:
                continue
            strata_found = True
            drift_label = " [red](DRIFT DETECTED)[/red]" if bl.drift_detected else ""
            console.print(f"\n[bold]Stratum:[/bold] {stratum_row}  |  stage: {stage}  |  runs: {bl.training_count}  |  reliable: {bl.is_reliable}{drift_label}")

            t = Table(show_lines=False, box=None)
            t.add_column("Metric", style="cyan")
            t.add_column("Mean", justify="right")
            t.add_column("Std", justify="right")
            t.add_column("P5", justify="right")
            t.add_column("P95", justify="right")
            t.add_column("Trend", justify="right")
            t.add_column("N", justify="right")
            for metric, stats in bl.per_metric_stats.items():
                t.add_row(
                    metric,
                    f"{stats.mean:.4f}",
                    f"{stats.std:.4f}",
                    f"{stats.p5:.4f}",
                    f"{stats.p95:.4f}",
                    f"{stats.trend_slope:+.4f}",
                    str(stats.observation_count),
                )
            console.print(t)

    if not strata_found:
        console.print(f"[yellow]No baseline data found for pipeline '{pipeline_name}'.[/yellow]")


def _iter_strata(storage, pipeline_name: str, stage: str):
    from ..storage.sqlite import SnapshotTable
    from sqlalchemy.orm import Session

    with Session(storage.engine) as session:
        rows = (
            session.query(SnapshotTable.stratum)
            .filter_by(pipeline_name=pipeline_name, stage=stage)
            .distinct()
            .all()
        )
    return [r[0] for r in rows]


@cli.command()
@click.option("--pipeline", "pipeline_name", default=None, help="Filter by pipeline name")
@click.option("--last", default="24h", show_default=True, help="Time window, e.g. 24h, 7d")
@click.option("--severity", default=None, help="Filter: WARNING or CRITICAL")
@click.option("--config", "config_path", default=None)
def anomalies(pipeline_name, last, severity, config_path):
    """List recent anomalies."""
    cfg = JasusPulseConfig.load(config_path)
    from ..storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(cfg.storage_path)
    hours_back = _parse_time_window(last)
    results = storage.get_recent_anomalies(pipeline_name, hours_back=hours_back)

    if severity:
        results = [r for r in results if r.severity == severity.upper()]

    if not results:
        console.print("[dim]No anomalies found for the specified criteria.[/dim]")
        return

    table = Table(title=f"Anomalies — last {last}", show_lines=True)
    table.add_column("Time")
    table.add_column("Pipeline", style="cyan")
    table.add_column("Stage")
    table.add_column("Score", justify="right")
    table.add_column("Severity")
    table.add_column("Novel?", justify="center")
    table.add_column("Top Issue")

    for r in sorted(results, key=lambda x: x.timestamp, reverse=True):
        sev_color = "red" if r.severity == "CRITICAL" else "yellow"
        top = r.top_contributors[0].metric_name if r.top_contributors else "-"
        table.add_row(
            r.timestamp.strftime("%Y-%m-%d %H:%M"),
            r.pipeline_name,
            r.stage,
            f"{r.composite_score:.3f}",
            f"[{sev_color}]{r.severity}[/{sev_color}]",
            "Yes" if r.is_novel else "No",
            top,
        )

    console.print(table)


def _parse_time_window(s: str) -> int:
    s = s.strip().lower()
    if s.endswith("d"):
        return int(s[:-1]) * 24
    if s.endswith("h"):
        return int(s[:-1])
    return 24


@cli.command("reset-baseline")
@click.argument("pipeline_name")
@click.option("--stage", default=None, help="Limit reset to a specific stage")
@click.option("--config", "config_path", default=None)
@click.confirmation_option(prompt="This will delete all baseline and snapshot data for the pipeline. Are you sure?")
def reset_baseline(pipeline_name, stage, config_path):
    """Delete baseline and snapshot history for a pipeline."""
    cfg = JasusPulseConfig.load(config_path)
    from ..storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(cfg.storage_path)
    storage.delete_pipeline_data(pipeline_name, stage=stage)
    label = f"{pipeline_name}/{stage}" if stage else pipeline_name
    console.print(f"[green]Baseline reset for [bold]{label}[/bold].[/green]")


@cli.command("test-alert")
@click.option("--pipeline", "pipeline_name", default="test-pipeline")
@click.option("--severity", default="WARNING", show_default=True)
@click.option("--config", "config_path", default=None)
def test_alert(pipeline_name, severity, config_path):
    """Send a test alert through configured channels."""
    cfg = JasusPulseConfig.load(config_path)
    from ..models import AnomalyResult, Explanation
    from ..core.orchestrator import _route_alert

    if not cfg.alerting_channels:
        console.print("[yellow]No alerting channels configured in jasus-pulse.yaml.[/yellow]")
        return

    result = AnomalyResult(
        pipeline_name=pipeline_name,
        stage="test",
        composite_score=0.85,
        severity=severity.upper(),
    )
    explanation = Explanation(
        anomaly_result_id=result.result_id,
        summary="This is a test alert from jasus-pulse.",
        primary_issue="test",
        suggested_action="No action needed — this is a test.",
        confidence=1.0,
        source="template",
    )
    try:
        _route_alert(cfg, result, explanation)
        console.print(f"[green]Test alert sent via {len(cfg.alerting_channels)} channel(s).[/green]")
    except Exception as exc:
        console.print(f"[red]Alert failed: {exc}[/red]")


@cli.command()
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", default=8080, show_default=True)
@click.option("--config", "config_path", default=None)
def dashboard(host, port, config_path):
    """Start the Jasus-Pulse API/dashboard server."""
    try:
        import uvicorn
    except ImportError:
        console.print("[red]uvicorn is required: pip install uvicorn[/red]")
        return

    console.print(f"[bold]Starting dashboard at http://{host}:{port}[/bold]")
    uvicorn.run("jasus_pulse.api.server:app", host=host, port=port, reload=False)


def main():
    cli()


if __name__ == "__main__":
    main()
