import pytest

from resume_analyzer import scoring
from resume_analyzer.scoring import judge_experience, score_resume
from resume_analyzer.schemas import (
    Education, JobDescription, LLMJudgement, Project, Resume,
)
from datetime import date

TODAY = date(2026, 12, 15)

JUDGMENT = LLMJudgement(
    experience_relevance=8,
    strengths=["Built a Go service"],
    gaps=["No cloud experience"],
    verdict="Strong fit",
)

FILE_TEXT = (
    "Rahul Sharma\nrahul@example.com | +91 98765 43210 | github.com/rahul-sharma\n"
    "EDUCATION\nB.Tech in Mathematics and Computing\n"
    "SKILLS\nGo, PostgreSQL, Docker, Git\n"
    "PROJECTS\nURL shortener: Built a URL shortener serving 1000 redirects per second "
    "using Go Fiber and Redis\n"
)


@pytest.fixture
def job():
    return JobDescription(
        role="Backend Developer Intern",
        required_skills=["Go", "SQL"],
        preferred_skills=["Docker", "Redis"],
        education_requirements=["Pursuing a bachelor's degree in Computer Science or related field"],
        responsibilities=["Build and maintain backend services"],
    )


@pytest.fixture
def resume():
    return Resume(
        name="Rahul Sharma",
        email="rahul@example.com",
        phone="+91 98765 43210",
        links=["https://github.com/rahul-sharma"],
        skills=["Go", "PostgreSQL", "Docker", "Git"],
        projects=[Project(
            name="URL shortener",
            description="Built a URL shortener serving 1000 redirects per second using Go Fiber and Redis",
            technologies=["Go", "Fiber", "Redis", "Docker"],
        )],
        education=[Education(degree="B.Tech", field_of_study="Mathematics and Computing",
                             graduation_year=2028)],
    )


def test_full_score_with_a_mocked_llm(monkeypatch, job, resume, make_file):
    monkeypatch.setattr(scoring, "judge_experience", lambda job, resume: JUDGMENT)
    report = score_resume(job, resume, make_file(FILE_TEXT), TODAY)

    points = {c.name: c.points for c in report.categories}
    assert points["Required skills"] == 26.25         # Go shown (1.0) + SQL listed (0.5)
    assert points["Preferred skills"] == 10
    assert points["Experience relevance"] == 16       # 8 out of 10, scaled to 20
    assert points["Education fit"] == 5
    assert points["Format & parseability"] == 14      # only "very short resume"
    assert points["Resume quality"] == 15
    assert report.total_score == 86.25
    assert sum(c.max_points for c in report.categories) == 100

    assert report.eligible is True
    assert report.candidate_name == "Rahul Sharma"    # the name is added back at the end
    assert report.strengths == ["Built a Go service"]
    assert "No cloud experience" in report.suggestions


def test_an_empty_resume_scores_almost_nothing(job, make_file):
    # No content means no LLM call (and the autouse fixture would catch one)
    report = score_resume(job, Resume(), make_file(""), TODAY)
    assert report.total_score == 2.5      # only half credit for the unverified degree
    assert report.verdict == "Not enough content to evaluate"


def test_a_knockout_failure_is_reported_separately(monkeypatch, make_file, resume):
    monkeypatch.setattr(scoring, "judge_experience", lambda job, resume: JUDGMENT)
    strict_job = JobDescription(required_skills=["Go"], minimum_experience_years=3)
    report = score_resume(strict_job, resume, make_file(FILE_TEXT), TODAY)
    assert report.eligible is False
    assert "Experience: needs 3.0 years, found 0.0" in report.knockout_failures


def test_the_llm_never_sees_personal_details(monkeypatch, job, resume):
    # The fairness test: identity must not reach the prompt
    seen = {}

    def fake_llm(system_prompt, user_prompt, schema_class):
        seen["prompt"] = user_prompt
        return JUDGMENT

    monkeypatch.setattr(scoring, "call_llm_json", fake_llm)
    judge_experience(job, resume)

    prompt = seen["prompt"]
    for secret in ["Rahul", "rahul@example.com", "98765", "github.com", "2028"]:
        assert secret not in prompt
    assert "URL shortener" in prompt       # the actual work is still there


def test_no_content_means_no_llm_call(monkeypatch, job):
    def must_not_be_called(*args, **kwargs):
        raise AssertionError("The LLM was called for an empty resume")

    monkeypatch.setattr(scoring, "call_llm_json", must_not_be_called)
    assert judge_experience(job, Resume()) is None