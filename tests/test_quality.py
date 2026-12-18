from datetime import date

import pytest

from resume_analyzer.quality import METRIC, WEAK_OPENER, check_quality
from resume_analyzer.schemas import Experience, Resume

TODAY = date(2026, 12, 15)


@pytest.mark.parametrize("text, expected", [
    ("Cut latency by 40%", True),
    ("Served 10k users", True),
    ("Saved $500 per month", True),
    ("Improved throughput 3x", True),
    ("Wrote 100 tests", True),
    ("Built with Go 1.21", False),      # a version number is not a measurement
    ("Used Python 3", False),
    ("Handled 2 services", False),
    ("Built a REST API", False),
])
def test_metric_detection(text, expected):
    assert bool(METRIC.search(text)) is expected


@pytest.mark.parametrize("text, expected", [
    ("Responsible for backend code", True),
    ("• Worked on APIs", True),         # a leading bullet symbol is ignored
    ("Helped the team ship", True),
    ("Developed a cache", False),
    ("Helpful tooling built", False),   # 'Helpful' is not 'Helped'
])
def test_weak_opener_detection(text, expected):
    assert bool(WEAK_OPENER.search(text)) is expected


def test_known_score_for_a_mixed_resume():
    resume = Resume(experiences=[Experience(bullets=[
        "Built a REST API handling 5000 requests per second",   # has a number
        "Reduced query latency by 40%",                         # has a number
        "Responsible for writing backend code",                 # weak opener
        "Worked on the team's database layer",                  # weak opener
        "Passionate team player who loves Go 1.21",             # two buzzwords
    ])])
    score = check_quality(resume, TODAY)
    # numbers: 2 of 5 -> 6.4 | weak openers: 2 of 5 -> 2.4 | buzzwords: 2 -> 1.0
    assert score.points == pytest.approx(9.8)
    assert score.max_points == 15
    assert any("Only 2 of 5" in note for note in score.notes)


def test_nothing_to_judge_scores_zero():
    assert check_quality(Resume(), TODAY).points == 0


def test_a_gap_is_noted_but_not_penalized():
    resume = Resume(experiences=[
        Experience(start_date="2024-01", end_date="2024-03",
                   bullets=["Built a service serving 100 users"]),
        Experience(start_date="2024-11", end_date="2025-01",
                   bullets=["Cut build time by 30%"]),
    ])
    score = check_quality(resume, TODAY)
    assert score.points == 15                                   # full marks
    assert any("7-month gap" in note for note in score.notes)   # but it is mentioned