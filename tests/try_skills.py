from resume_analyzer.schemas import JobDescription, Resume, Experience, Project
from resume_analyzer.skills import match_skills


def show(label, job, resume):
    match, required, preferred = match_skills(job, resume)
    print(f"\n=== {label} ===")
    for item in match.required + match.preferred:
        print(f"{item.requirement:38} {item.evidence:13} credit {item.credit}  via {item.matched_by}")
    print("required :", f"{required.points}/{required.max_points}", required.notes)
    print("preferred:", f"{preferred.points}/{preferred.max_points}", preferred.notes)


# 1. synonyms, categories, any-of groups and evidence levels
job = JobDescription(
    required_skills=["SQL", "REST APIs"],
    required_skills_groups=[["Java", "Python", "C++", "Go"]],
    preferred_skills=["Docker", "Redis", "Cloud platforms", "Version control systems"],
)
resume = Resume(
    skills=["Golang", "PostgreSQL", "Git", "Docker"],
    experiences=[Experience(company="Acme", role="Intern",
                            bullets=["Cached sessions using Redis to cut latency by 40%"])],
    projects=[Project(name="URL shortener", technologies=["Go", "Fiber"])],
)
show("synonyms, categories, groups", job, resume)

# 2. the word "go" in an ordinary sentence must NOT count as the Go language
job2 = JobDescription(required_skill_groups=[["Java", "Go"]])
resume2 = Resume(experiences=[Experience(
    bullets=["Willing to go the extra mile and go beyond expectations"])])
show("ambiguous word", job2, resume2)

# 3. (uses the LLM) does the new prompt create a group from this sentence?
from resume_analyzer.parsers import parse_job

parsed = parse_job(
    "Requirements: experience with at least one of Java, Python, C++ or Go. "
    "Must know SQL. Preferred: AWS and Docker."
)
print("\n=== parsed job ===")
print("required      :", parsed.required_skills)
print("required groups:", parsed.required_skills_groups)
print("preferred     :", parsed.preferred_skills)