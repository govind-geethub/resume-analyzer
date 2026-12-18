from resume_analyzer.schemas import Experience, JobDescription, Project, Resume
from resume_analyzer.skills import match_skills, normalize, text_mentions


def test_synonyms_are_normalized():
    assert normalize("Golang") == "go"
    assert normalize("  Postgres ") == "postgresql"
    assert normalize("Node.js") == "node.js"


def test_whole_words_only():
    assert not text_mentions("Wrote javascript code", {"java"})   # not 'java'
    assert text_mentions("Used C++ daily", {"c++"})


def test_ambiguous_names_are_ignored_in_free_text():
    # Regression test: "go beyond expectations" is not the Go language
    assert not text_mentions("Willing to go beyond expectations", {"go"})


def test_synonyms_categories_groups_and_evidence_levels():
    job = JobDescription(
        required_skills=["SQL", "REST APIs"],
        required_skills_groups=[["Java", "Python", "C++", "Go"]],   # your field name
        preferred_skills=["Docker", "Redis", "Cloud platforms", "Version control systems"],
    )
    resume = Resume(
        skills=["Golang", "PostgreSQL", "Git", "Docker"],
        experiences=[Experience(bullets=["Cached sessions using Redis to cut latency by 40%"])],
        projects=[Project(name="URL shortener", technologies=["Go", "Fiber"])],
    )
    match, required, preferred = match_skills(job, resume)

    by_name = {item.requirement: item for item in match.required + match.preferred}
    assert by_name["SQL"].evidence == "listed"          # only PostgreSQL in the skills list
    assert by_name["REST APIs"].evidence == "missing"
    group = by_name["any of: Java / Python / C++ / Go"]
    assert group.evidence == "demonstrated" and group.matched_by == "Go"
    assert by_name["Redis"].evidence == "demonstrated"  # found inside a bullet
    assert by_name["Version control systems"].evidence == "listed"   # via Git
    assert by_name["Cloud platforms"].evidence == "missing"

    # These two numbers depend on CREDIT["listed"] = 0.5 in skills.py
    assert required.points == 17.5       # 35 * (0.5 + 0 + 1.0) / 3
    assert preferred.points == 5.0       # 10 * (0.5 + 1.0 + 0 + 0.5) / 4


def test_the_word_go_in_a_sentence_does_not_satisfy_a_group():
    job = JobDescription(required_skills_groups=[["Java", "Go"]])
    resume = Resume(experiences=[Experience(
        bullets=["Willing to go the extra mile and go beyond expectations"])])
    _, required, _ = match_skills(job, resume)
    assert required.points == 0.0
    assert "any of: Java / Go" in required.notes[0]


def test_a_job_without_skills_gives_full_points():
    _, required, preferred = match_skills(JobDescription(), Resume())
    assert required.points == 35 and preferred.points == 10