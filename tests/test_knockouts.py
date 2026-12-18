from datetime import date

import pytest

from resume_analyzer.knockouts import (
    check_knockouts, experience_years, month_index, work_intervals,
)
from resume_analyzer.schemas import Education, Experience, JobDescription, Resume

TODAY = date(2026, 12, 15)      # a fixed date, so results never change


@pytest.mark.parametrize("value, year_only_month, expected", [
    ("2024-06", 1, 2024 * 12 + 6),
    ("present", 1, 2026 * 12 + 12),
    ("2024", 12, 2024 * 12 + 12),       # a bare year uses the month we pass in
    (None, 1, None),
    ("abc", 1, None),
])
def test_month_index(value, year_only_month, expected):
    assert month_index(value, year_only_month, TODAY) == expected


def test_overlapping_jobs_are_merged():
    resume = Resume(experiences=[
        Experience(start_date="2024-06", end_date="2024-08"),
        Experience(start_date="2024-08", end_date="2024-10"),   # overlaps the first
        Experience(start_date="2025-06", end_date="present"),
    ])
    assert len(work_intervals(resume, TODAY)) == 2     # the first two became one
    assert experience_years(resume, TODAY) == 2.0      # 5 + 19 = 24 months


def test_a_future_end_date_is_capped_at_today():
    resume = Resume(experiences=[Experience(start_date="2026-01", end_date="2030-01")])
    assert experience_years(resume, TODAY) == 1.0      # Jan to Dec 2026 = 12 months


def test_a_job_with_no_end_date_counts_one_month():
    resume = Resume(experiences=[Experience(start_date="2024-01")])
    assert experience_years(resume, TODAY) == 0.1


def test_full_check_with_a_missing_certification():
    job = JobDescription(
        minimum_experience_years=2,
        education_requirements=[
            "Currently has, or is in the process of obtaining, a bachelor's degree in Computer Science"
        ],
        required_certifications=["AWS Certified Developer"],
    )
    resume = Resume(
        experiences=[
            Experience(start_date="2024-06", end_date="2024-08"),
            Experience(start_date="2024-08", end_date="2024-10"),
            Experience(start_date="2025-06", end_date="present"),
        ],
        education=[Education(degree="B.Tech", field_of_study="Mathematics and Computing",
                             graduation_year=2028)],
    )
    report = check_knockouts(job, resume, TODAY)
    assert report.experience_years == 2.0
    assert report.failures == ["Missing required certification: AWS Certified Developer"]
    assert any(p.startswith("Experience") for p in report.passed)
    assert "Education: meets the bachelor's requirement" in report.passed
    assert report.eligible is False


def test_no_experience_fails_the_experience_requirement():
    report = check_knockouts(JobDescription(minimum_experience_years=1), Resume(), TODAY)
    assert report.failures == ["Experience: needs 1.0 years, found 0.0"]


def test_a_degree_level_that_is_too_low_fails():
    job = JobDescription(education_requirements=["Master's degree required"])
    resume = Resume(education=[Education(degree="B.Tech", graduation_year=2025)])
    report = check_knockouts(job, resume, TODAY)
    assert report.failures == ["Education: job needs a master's degree, found bachelor's"]


def test_an_unreadable_degree_is_unverified_not_failed():
    job = JobDescription(education_requirements=["Bachelor's degree"])
    resume = Resume(education=[Education(degree="Some Programme")])
    report = check_knockouts(job, resume, TODAY)
    assert report.failures == []
    assert len(report.unverified) == 1
    assert report.eligible is True


def test_jobs_without_dates_are_unverified_not_failed():
    job = JobDescription(minimum_experience_years=2)
    resume = Resume(experiences=[Experience(company="Acme")])     # no dates at all
    report = check_knockouts(job, resume, TODAY)
    assert report.failures == []
    assert len(report.unverified) == 1


def test_certification_matching_ignores_case():
    job = JobDescription(required_certifications=["AWS Certified Developer"])
    resume = Resume(certifications=["aws certified developer - associate"])
    assert check_knockouts(job, resume, TODAY).failures == []