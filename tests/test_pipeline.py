import csv
import json

import pytest

from resume_analyzer import pipeline
from resume_analyzer.pipeline import (
    Analysis, BatchResult, FailedFile, PipelineError,
    list_resume_files, run_batch, safe_cell, save_results,
)
from resume_analyzer.readers import ReaderError
from resume_analyzer.schemas import CategoryScore, JobDescription, ScoreReport


def make_report(name, score, failures=()):
    return ScoreReport(candidate_name=name, total_score=score,
                       knockout_failures=list(failures))


def test_only_pdf_and_docx_files_are_collected(tmp_path):
    for name in ["b.docx", "a.pdf", "notes.txt", "~$lock.docx"]:
        (tmp_path / name).write_text("x")
    files = list_resume_files(tmp_path)
    assert [f.name for f in files] == ["a.pdf", "b.docx"]     # sorted, no lock file


def test_empty_or_wrong_folders_raise_a_pipeline_error(tmp_path):
    with pytest.raises(PipelineError):
        list_resume_files(tmp_path)                           # no resumes inside
    with pytest.raises(PipelineError):
        list_resume_files(tmp_path / "does_not_exist")


def test_batch_ranks_eligible_first_and_survives_a_bad_file(monkeypatch, tmp_path):
    for name in ["high.pdf", "low.pdf", "failing.pdf", "bad.pdf"]:
        (tmp_path / name).write_text("x")

    scores = {
        "high.pdf": make_report("High", 90),
        "low.pdf": make_report("Low", 40),
        "failing.pdf": make_report("Failing", 95, ["Experience: needs 5 years, found 0"]),
    }

    def fake_analyze(job, path):
        if path.name == "bad.pdf":
            raise ReaderError("boom")
        return Analysis(filename=path.name, report=scores[path.name])

    monkeypatch.setattr(pipeline, "parse_job", lambda text: JobDescription())
    monkeypatch.setattr(pipeline, "analyze_file", fake_analyze)

    progress = []
    result = run_batch("job text", tmp_path, on_progress=lambda n, total, name: progress.append(name))

    # 'failing' has the best score but a knockout failure, so it goes last
    assert [a.filename for a in result.ranked] == ["high.pdf", "low.pdf", "failing.pdf"]
    assert [(f.filename, f.reason) for f in result.failed] == [("bad.pdf", "boom")]
    assert len(progress) == 4                       # every file was reported, even the bad one


def test_real_bugs_are_not_hidden(monkeypatch, tmp_path):
    (tmp_path / "a.pdf").write_text("x")

    def buggy(job, path):
        raise TypeError("a real bug")

    monkeypatch.setattr(pipeline, "parse_job", lambda text: JobDescription())
    monkeypatch.setattr(pipeline, "analyze_file", buggy)
    with pytest.raises(TypeError):                  # it crashes loudly, as designed
        run_batch("job text", tmp_path)


@pytest.mark.parametrize("value, expected", [
    ("=1+1", "'=1+1"),
    ("+5", "'+5"),
    ("-2", "'-2"),
    ("@cmd", "'@cmd"),
    ("normal text", "normal text"),
    (42, 42),
])
def test_safe_cell_blocks_spreadsheet_formulas(value, expected):
    assert safe_cell(value) == expected


def test_saved_files_are_safe_and_complete(tmp_path):
    report = ScoreReport(
        candidate_name='=HYPERLINK("http://evil.example")',    # a hostile name
        total_score=80,
        categories=[CategoryScore(name="Required skills", points=30, max_points=35)],
        suggestions=["Add numbers"],
    )
    result = BatchResult(ranked=[Analysis("a.pdf", report)],
                         failed=[FailedFile("b.pdf", "boom")])

    json_path, csv_path = save_results(result, tmp_path / "out")

    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["name"].startswith("'=")           # defused
    assert rows[0]["Required skills"] == "30.0"
    assert rows[0]["eligible"] == "yes"

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["ranked"][0]["rank"] == 1
    assert data["ranked"][0]["eligible"] is True
    assert data["failed"][0]["reason"] == "boom"