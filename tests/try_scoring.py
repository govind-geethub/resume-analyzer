from datetime import date
from pathlib import Path

from resume_analyzer.readers import ResumeFile
from resume_analyzer.schemas import Education, Experience, JobDescription, Project, Resume
from resume_analyzer.scoring import score_resume

TODAY = date(2026, 12, 15)

job = JobDescription(
    role="Backend Developer Intern",
    required_skills=["Go", "SQL"],
    preferred_skills=["Docker", "Redis"],
    education_requirements=["Pursuing a bachelor's degree in Computer Science or related field"],
    responsibilities=["Build and maintain backend services", "Write clean, tested code"],
)


def make_file(text):
    return ResumeFile(path=Path("x.pdf"), file_type="pdf", text=text,
                      page_count=1, has_tables=False)


def show(label, report):
    print(f"\n=== {label} ===")
    print("total   :", report.total_score, "| eligible:", report.eligible)
    for c in report.categories:
        print(f"  {c.name:24} {c.points}/{c.max_points}")
    print("sum of max points:", sum(c.max_points for c in report.categories))
    print("strengths  :", report.strengths)
    print("suggestions:", report.suggestions)
    print("verdict    :", report.verdict)


# A: a relevant student with one strong Go project (uses 1 LLM call)
resume_a = Resume(
    name="Rahul Sharma",
    skills=["Go", "PostgreSQL", "Docker", "Git"],
    projects=[Project(
        name="URL shortener",
        description="Built a URL shortener serving 1000 redirects per second using Go Fiber and Redis",
        technologies=["Go", "Fiber", "Redis", "Docker"],
    )],
    education=[Education(degree="B.Tech", field_of_study="Mathematics and Computing",
                         graduation_year=2028)],
)
file_a = make_file(
    "Rahul Sharma\nrahul@example.com | +91 98765 43210 | github.com/rahul-sharma\n"
    "EDUCATION\nB.Tech in Mathematics and Computing\n"
    "SKILLS\nGo, PostgreSQL, Docker, Git\n"
    "PROJECTS\nURL shortener: Built a URL shortener serving 1000 redirects per second "
    "using Go Fiber and Redis\n"
)
show("A: relevant student", score_resume(job, resume_a, file_a, TODAY))

# B: an unrelated candidate (uses 1 LLM call)
resume_b = Resume(
    name="Priya Verma",
    skills=["Excel", "Customer service"],
    experiences=[Experience(company="Store", role="Cashier", start_date="2023-01",
                            end_date="2023-12",
                            bullets=["Responsible for handling cash and helping customers"])],
    education=[Education(degree="B.A.", field_of_study="English", graduation_year=2025)],
)
file_b = make_file(
    "Priya Verma\npriya@example.com | +91 91234 56789\nEDUCATION\nB.A. English\n"
    "SKILLS\nExcel, Customer service\nEXPERIENCE\nCashier at Store, 2023: "
    "Responsible for handling cash and helping customers\n"
)
show("B: unrelated candidate", score_resume(job, resume_b, file_b, TODAY))

# C: an empty resume: no LLM call at all
show("C: empty", score_resume(job, Resume(), make_file(""), TODAY))