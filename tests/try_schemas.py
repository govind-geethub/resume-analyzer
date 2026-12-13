from resume_analyzer.schemas import Resume, LLMJudgement

# nulls from LLM should not break parsing
data = {
    "name": "Govind Kumar",
    "email": None,
    "skills": None,
    "experiences": [
        {"company": "Ekly.AI", "role": "Backend Developer Intern", "bullets": None}
    ],
}

resume = Resume(**data)
print(resume.name)
print(resume.skills)
print(resume.experiences[0].bullets)

# trying out of range values -> rejected
try:
     LLMJudgement(experience_relevance = 15, verdict = "ok")
except Exception as e:
     print("rejected as expected: ", type(e).__name__)


# schema LLM will see
print(list(Resume.model_json_schema().keys()))