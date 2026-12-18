import pytest

from resume_analyzer import parsers
from resume_analyzer.parsers import ParseError, parse_job, parse_resume
from resume_analyzer.schemas import JobDescription, Resume


def test_resume_links_come_from_the_file_not_the_llm(monkeypatch, make_file):
    seen = {}

    def fake_llm(system_prompt, user_prompt, schema_class):
        seen["user_prompt"] = user_prompt
        return Resume(name="Rahul", links=["https://hallucinated.example"])

    monkeypatch.setattr(parsers, "call_llm_json", fake_llm)
    resume_file = make_file("Rahul Sharma\nSkills: Go")
    resume_file.links = ["https://github.com/real"]

    result = parse_resume(resume_file)
    assert result.links == ["https://github.com/real"]
    assert "<<<RESUME" in seen["user_prompt"]       # the text is wrapped as data


def test_an_empty_resume_cannot_be_parsed(make_file):
    with pytest.raises(ParseError):
        parse_resume(make_file("   "))


def test_an_empty_job_cannot_be_parsed():
    with pytest.raises(ParseError):
        parse_job("   ")


def test_the_job_is_parsed_once_and_then_cached(monkeypatch, tmp_path):
    monkeypatch.setattr(parsers, "CACHE_DIR", tmp_path / "jobs")   # a throwaway cache
    calls = []

    def fake_llm(system_prompt, user_prompt, schema_class):
        calls.append(1)
        return JobDescription(role="Backend Intern", required_skills=["Go"])

    monkeypatch.setattr(parsers, "call_llm_json", fake_llm)

    first = parse_job("some job text")
    second = parse_job("some job text")
    assert len(calls) == 1 and first == second        # the second came from the cache

    parse_job("some job text", use_cache=False)
    assert len(calls) == 2                            # the cache was skipped on request

    parse_job("a different job text")
    assert len(calls) == 3                            # a new text is a new cache entry