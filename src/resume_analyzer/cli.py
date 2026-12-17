from pathlib import Path

import typer

from .pipeline import (
    EXPECTED_ERRORS, PipelineError, analyze_file, run_batch, save_results,
)
from .parsers import parse_job

app = typer.Typer(help="ATS-style resume screening tool.", no_args_is_help=True)

# Errors that mean "this run can't continue", shown as a message, not a traceback
RUN_ERRORS = EXPECTED_ERRORS + (PipelineError,)


def yes_no(value: bool) -> str:
    return "yes" if value else "NO"


@app.command()
def rank(
    job: Path = typer.Option(..., "--job", exists=True, dir_okay=False,
                             help="Text file containing the job description."),
    resumes: Path = typer.Option(..., "--resumes", exists=True, file_okay=False,
                                 help="Folder of PDF/DOCX resumes."),
    top: int = typer.Option(5, "--top", min=1, help="How many candidates to show."),
    out: Path = typer.Option(Path("output"), "--out", help="Folder for results.csv / results.json."),
):
    """Recruiter mode: score and rank every resume in a folder."""
    job_text = job.read_text(encoding="utf-8")

    def show_progress(number: int, total: int, name: str):
        typer.echo(f"[{number}/{total}] {name}")

    try:
        result = run_batch(job_text, resumes, on_progress=show_progress)
    except RUN_ERRORS as error:
        typer.echo(f"Error: {error}")
        raise typer.Exit(code=1)

    if not result.ranked:
        typer.echo("\nNo resume could be analyzed.")
    else:
        typer.echo(f"\nTop {min(top, len(result.ranked))} candidates")
        typer.echo(f"{'#':>3}  {'Score':>6}  {'Eligible':8}  {'Name':24}  File")
        for position, item in enumerate(result.ranked[:top], start=1):
            report = item.report
            name = (report.candidate_name or "-")[:24]
            typer.echo(
                f"{position:>3}  {report.total_score:>6}  "
                f"{yes_no(report.eligible):8}  {name:24}  {item.filename}"
            )

    if result.failed:
        typer.echo(f"\n{len(result.failed)} file(s) skipped:")
        for failed in result.failed:
            typer.echo(f"  - {failed.filename}: {failed.reason}")

    if result.ranked:
        json_path, csv_path = save_results(result, out)
        typer.echo(f"\nFull results saved to {csv_path} and {json_path}")


@app.command()
def check(
    job: Path = typer.Option(..., "--job", exists=True, dir_okay=False,
                             help="Text file containing the job description."),
    resume: Path = typer.Option(..., "--resume", exists=True, dir_okay=False,
                                help="Your resume (PDF or DOCX)."),
):
    """Candidate mode: detailed feedback on ONE resume."""
    try:
        parsed_job = parse_job(job.read_text(encoding="utf-8"))
        analysis = analyze_file(parsed_job, resume)
    except RUN_ERRORS as error:
        typer.echo(f"Error: {error}")
        raise typer.Exit(code=1)

    report = analysis.report
    typer.echo(f"\n{analysis.filename}  |  {report.candidate_name or 'name not found'}")
    typer.echo(f"Total score: {report.total_score}/100   Eligible: {yes_no(report.eligible)}")

    typer.echo("\nBreakdown")
    for category in report.categories:
        typer.echo(f"  {category.name:24} {category.points:>6}/{category.max_points}")

    if report.knockout_failures:
        typer.echo("\nRequirements not met")
        for item in report.knockout_failures:
            typer.echo(f"  - {item}")
    if report.knockout_unverified:
        typer.echo("\nCould not verify")
        for item in report.knockout_unverified:
            typer.echo(f"  - {item}")
    if report.strengths:
        typer.echo("\nStrengths")
        for item in report.strengths:
            typer.echo(f"  - {item}")
    if report.suggestions:
        typer.echo("\nWhat to improve (biggest gains first)")
        for item in report.suggestions:
            typer.echo(f"  - {item}")
    if report.verdict:
        typer.echo(f"\nVerdict: {report.verdict}")


if __name__ == "__main__":
    app()