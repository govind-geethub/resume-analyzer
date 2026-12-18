import pytest
from pydantic import ValidationError

from resume_analyzer.schemas import LLMJudgement, Resume


def test_nulls_become_defaults_even_in_nested_objects():
    # Regression test: nested Experience must inherit from LLMModel
    resume = Resume(
        name="Rahul",
        email=None,
        skills=None,
        experiences=[{"company": "Acme", "bullets": None}],
    )
    assert resume.skills == []
    assert resume.experiences[0].bullets == []


def test_out_of_range_score_is_rejected():
    with pytest.raises(ValidationError):
        LLMJudgement(experience_relevance=15, verdict="ok")