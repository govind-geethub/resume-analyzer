from pathlib import Path

from resume_analyzer.checks import check_format
from resume_analyzer.readers import read_resume, ResumeFile


def show(label, resume_file):
    report, score = check_format(resume_file)
    print(f"\n=== {label} ===")
    print("score   :", f"{score.points}/{score.max_points}")
    print("sections:", report.sections_found)
    print("contact : email", report.has_email, "| phone", report.has_phone,
          "| linkedin", report.has_linkedin, "| github", report.has_github)
    print("words   :", report.word_count, "| pages:", report.page_count)
    print("issues  :", report.issues)


# 1. your real resume
show("my resume", read_resume("resumes/my_resume.pdf"))

# 2. a scanned file: no text at all
show("scanned", ResumeFile(
    path=Path("scan.pdf"), file_type="pdf", text="",
    page_count=1, has_tables=False,
))

# 3. a resume built to fail in specific ways
messy_text = (
    "Rahul Sharma\n"
    "rahul@example.com | +91 98765 43210\n"
    "EDUCATION\n"
    "B.Tech Computer Science, 2025\n"
    "SKILLS\n"
    "Python, SQL\n"
    "EXPERIENCE\n"
    "Intern at Acme, Jan 2023 - 06/2024\n"
    "\ue000 Built an API\n"
)
show("messy", ResumeFile(
    path=Path("messy.pdf"), file_type="pdf", text=messy_text,
    page_count=4, has_tables=True,
))