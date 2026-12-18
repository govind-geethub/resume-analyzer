from resume_analyzer.checks import check_format, has_phone

# A clean one-page resume: more than 150 words, all the standard parts present
CLEAN = (
    "Rahul Sharma\n"
    "rahul@example.com | +91 98765 43210 | github.com/rahul-sharma\n"
    "EDUCATION\nB.Tech in Computer Science\n"
    "SKILLS\nGo, Python, SQL\n"
    "PROJECTS\n" + "Built services using Go and PostgreSQL. " * 30
)

# A resume built to fail in six known ways
MESSY = (
    "Rahul Sharma\n"
    "rahul@example.com | +91 98765 43210\n"
    "EDUCATION\nB.Tech Computer Science, 2025\n"
    "SKILLS\nPython, SQL\n"
    "EXPERIENCE\nIntern at Acme, Jan 2023 - 06/2024\n"
    "\ue000 Built an API\n"
)


def test_clean_resume_gets_full_points(make_file):
    report, score = check_format(make_file(CLEAN))
    assert score.points == 15
    assert report.issues == []
    assert set(report.sections_found) == {"education", "skills", "projects"}
    assert report.has_github is True


def test_messy_resume_loses_exactly_eight_points(make_file):
    report, score = check_format(make_file(MESSY, pages=4, tables=True))
    assert score.points == 7
    assert len(report.issues) == 6
    joined = " ".join(report.issues)
    for expected in ["LinkedIn or GitHub", "Very short", "4 pages", "tables",
                     "Mixed date formats", "unreadable symbols"]:
        assert expected in joined


def test_a_missing_email_costs_four_points(make_file):
    text = CLEAN.replace("rahul@example.com | ", "")
    report, score = check_format(make_file(text))
    assert report.has_email is False
    assert score.points == 11


def test_no_text_scores_zero(make_file):
    report, score = check_format(make_file(""))
    assert score.points == 0
    assert report.text_extractable is False


def test_phone_detection():
    assert has_phone("Call +91-8002282123 anytime")
    assert not has_phone("Version 1.2.3.4567 released")