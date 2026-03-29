import asyncio
from pathlib import Path
import click
from repo_analyser.analyser import Analyser
from repo_analyser.cloner import clone_repo, is_github_url, is_github_shorthand, expand_github_shorthand


@click.group()
def cli():
    pass


@cli.command()
@click.argument("source")
@click.option("--output", "-o", default="./reports")
@click.option("--reports", "-r", default=None)
@click.option("--org", default=None)
@click.option("--repo", default=None)
@click.option("--config", "-c", default=None, type=click.Path(exists=True))
def analyse(source, output, reports, org, repo, config):
    exit_code = asyncio.run(_analyse(source, output, reports, org, repo, config))
    if exit_code:
        raise SystemExit(exit_code)


async def _analyse(source, output, reports, org, repo, config) -> int:
    """Returns 0 on success, 1 on error."""
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)

    repo_path = _resolve_repo_path(source)
    if repo_path is None:
        return 1

    report_config = _load_config(config)
    report_names = [r.strip() for r in reports.split(",")] if reports else None

    click.echo(f"Analysing {repo_path}...")
    analyser = Analyser()
    results = await analyser.analyse(
        repo_path, org=org, repo=repo, reports=report_names, report_config=report_config,
    )

    first = results[0] if results else None
    org_name = first.org or "unknown" if first else "unknown"
    repo_name = first.repo or "unknown" if first else "unknown"
    report_dir = output_dir / org_name / repo_name
    report_dir.mkdir(parents=True, exist_ok=True)

    for envelope in results:
        out_file = report_dir / f"{envelope.report_name}.json"
        out_file.write_text(envelope.model_dump_json(indent=2))
        click.echo(f"  Wrote {out_file}")
    click.echo(f"Done. {len(results)} reports written to {report_dir}")
    return 0


def _resolve_repo_path(source: str) -> Path | None:
    if is_github_shorthand(source):
        source = expand_github_shorthand(source)

    if is_github_url(source):
        click.echo(f"Cloning {source}...")
        try:
            return clone_repo(source, Path("repos"))
        except Exception as e:
            click.echo(f"Error cloning repo: {e}", err=True)
            return None

    repo_path = Path(source)
    if not repo_path.exists():
        click.echo(f"Error: path {source} does not exist", err=True)
        return None
    return repo_path


def _load_config(config_path: str | None) -> dict:
    if not config_path:
        return {}
    import yaml
    with open(config_path) as f:
        return yaml.safe_load(f) or {}


def main():
    cli()
