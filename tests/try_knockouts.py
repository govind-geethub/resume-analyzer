from datetime import date

from resume_analyzer.knockouts import check_knockouts
from resume_analyzer.quality import check_quality
from resume_analyzer.schemas import Education, Experience, JobDescription, Resume

TODAY = date(2026, 12, 15)   # fixed, so the results are always the same

job = JobDescription(
    minimum_experience_years=2,
    education_requirements=["Currently has, or is in the process of obtaining, a bachelor's degree in Computer Science"],
    required_certifications=["AWS Certified Developer"],
)

# Jobs: Jun-Aug 2024 and Aug-Oct 2024 overlap, then Jun 2025 to now
resume = Resume(
    experiences=[
        Experience(company="A", start_date="2024-06", end_date="2024-08"),
        Experience(company="B", start_date="2024-08", end_date="2024-10"),
        Experience(company="C", start_date="2025-06", end_date="present"),
    ],
    education=[Education(degree="B.Tech", field_of_study="Mathematics and Computing",
                         graduation_year=2028)],
)


def show_knockouts(label, job, resume):
    report = check_knockouts(job, resume, TODAY)
    print(f"\n=== {label} ===")
    print("years     :", report.experience_years, "| eligible:", report.eligible)
    print("failures  :", report.failures)
    print("unverified:", report.unverified)
    print("passed    :", report.passed)


show_knockouts("overlap, in-progress degree, missing certification", job, resume)

# No jobs at all, needs 1 year
show_knockouts("no experience", JobDescription(minimum_experience_years=1),
               Resume(education=[Education(degree="B.Tech", graduation_year=2028)]))

# Job needs a master's, candidate has a bachelor's
show_knockouts("education too low",
               JobDescription(education_requirements=["Master's degree required"]),
               Resume(education=[Education(degree="B.Tech", graduation_year=2025)]))

# The degree can't be read at all: should be 'unverified', not a failure
show_knockouts("unreadable degree",
               JobDescription(education_requirements=["Bachelor's degree"]),
               Resume(education=[Education(degree="Some Programme")]))

# Quality
quality_resume = Resume(experiences=[Experience(bullets=[
    "Built a REST API handling 5000 requests per second",
    "Reduced query latency by 40%",
    "Responsible for writing backend code",
    "Worked on the team's database layer",
    "Passionate team player who loves Go 1.21",
])])
score = check_quality(quality_resume, TODAY)
print("\n=== quality ===")
print(f"{score.points}/{score.max_points}")
for note in score.notes:
    print("-", note)

# The gap note: jobs 7 months apart
gap_resume = Resume(experiences=[
    Experience(start_date="2024-01", end_date="2024-03", bullets=["Built a service serving 100 users"]),
    Experience(start_date="2024-11", end_date="2025-01", bullets=["Cut build time by 30%"]),
])
print("\ngap notes:", check_quality(gap_resume, TODAY).notes)

# Nothing to judge
print("empty:", check_quality(Resume(), TODAY).points)