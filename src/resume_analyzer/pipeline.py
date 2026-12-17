import csv
import json

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .llm import LLMError
from .parsers import ParseError, parse_job, parse_resume
from .readers import ReaderError, read_resume
from .schemas import JobDescription, ScoreReport
from .scoring import score_resume

SUPPORTED = {".pdf", ".docx"}

# Only errors allowed
EXPECTED_ERRORS = (ReaderError, ParseError, LLMError)

class PipelineError(Exception):
    """Raised for problems with the whole run, such as an empty folder."""

@dataclass
class Analysis:
    """One successfully analyzed resume"""
    filename: str 
    report: ScoreReport

@dataclass
class FailedFile:
    """One resume we had to skip, why?"""
    filename: str 
    reason: str

@dataclass
class BatchResult:
    ranked: list[Analysis] = field(default_factory = list)
    failed: list[Analysis] = field(default_factory = list)


def list_resume_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        raise PipelineError(f"Not a folder: {folder}")
    files = [
        p for p in folder.iterdir()
        if p.is_file()
        and p.suffix.lower() in SUPPORTED
        and not p.name.startswith("~$")     # word's temporary lock files
    ]
    if not files:
        raise PipelineError(f"No PDF or DOCX files found in {folder}")
    return sorted(files)

def analyze_file(job: JobDescription, path: Path) -> Analysis:
    """the whole chain for one resume: read -> parse -> score"""
    resume_file = read_resume(path)
    resume = parse_resume(resume_file)
    report = score_resume(job, resume, resume_file)
    return Analysis(filename = path.name, report = report)

def run_batch(job_text: str, folder: Path, on_progress: Callable[[int, int, str], None] | None = None) -> BatchResult:
    job = parse_job(job_text)
    files = list_resume_files(folder)
    result = BatchResult()

    for num, path in enumerate(files, start = 1):
        if on_progress:
            on_progress(num, len(files), path.name)
        try: 
            result.ranked.append(analyze_file(job, path))
        except EXPECTED_ERRORS as error:
            result.failed.append(FailedFile(path.name, str(error)))

    # Elgible candidates first
    # failed will not be ignored but will be flagged
    result.ranked.sort(key = lambda a : (not a.report.eligible, -a.report.total_score))
    return result

# Saving the results
def safe_cell(value):
    """Stop spreadsheet formulas: text from a resume must never run as one"""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value

def save_results(result: BatchResult, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents = True, exist_ok = True)

    # 1. JSON
    json_path = out_dir / "results.json"
    payload = {
        "ranked": [
            {
                "rank": position,
                "file": a.filename,
                "eligible": a.report.eligible,
                "report": a.report.model_dump(mode = "json"),
            }
            for position, a in enumerate(result.ranked, start = 1)
        ],
        "failed" : [{"file": f.filename, "reason": f.reason} for f in result.failed], 
    }
    json_path.write_text(json.dumps(payload, indent = 2, ensure_ascii=False), encoding = "utf-8")

    # 2. CSV: one row one candidate
    rows = []
    for position, a in enumerate(result.ranked, start = 1):
        row = {
        "rank": position,
        "file": a.filename,
        "name": a.report.candidate_name or "",
        "total_score": a.report.total_score,
        "eligible": "yes" if a.report.eligible else "no",
        }
        for category in a.report.categories:
            row[category.name] = category.points
        row["knockout_failures"] = "; ".join(a.report.knockout_failures)
        row["top_suggestions"] = " | ".join(a.report.suggestions[:3])
        rows.append({key: safe_cell(value) for key, value in row.items()})

    # column order: the fixed columns first, then whatever the rows contain
    fieldnames = ["rank", "file", "name", "total_score", "eligible"]
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    csv_path = out_dir / "results.csv"
    # utf-8-sig adds a marker so Excel on Windows reads the characters correctly
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return json_path, csv_path