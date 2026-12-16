from pydantic import BaseModel, Field, model_validator
from typing import Literal

class LLMModel(BaseModel):
    """
        Base class for models the LLM fills.
        If the LLM returns null for a field, drop it so the default is used
        (empty list, None, etc.) instead of failing validation.
    """

    @model_validator(mode="before")
    @classmethod
    def drop_nulls(cls, data):
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if v is not None}
        return data

# Parsing models

class Experience(LLMModel):
    company: str | None = None
    role: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    bullets: list[str] = Field(default_factory = list)
    skills_used: list[str] = Field(default_factory = list)

class Education(LLMModel):
    degree: str | None = None
    field_of_study: str | None = None
    institution: str | None = None
    graduation_year: int | None = None

class Project(LLMModel):
    name : str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory = list)

class Resume(LLMModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory = list)

    skills: list[str] = Field(default_factory=list)
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory = list)
    certifications: list[str] = Field(default_factory=list)

class JobDescription(LLMModel):
    role: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    # 2d list candidate needs any one of them
    required_skills_groups: list[list[str]] = Field(default_factory = list)
    preferred_skills: list[str] = Field(default_factory=list)
    minimum_experience_years: float | None = None
    education_requirements: list[str] = Field(default_factory=list)
    required_certifications: list[str] = Field(default_factory=list)
    location: str | None = None
    responsibilities: list[str] = Field(default_factory=list)


# Result Models

class FormatReport(BaseModel):
    """Filled by plain python"""
    text_extractable: bool
    has_email: bool
    has_phone: bool
    has_linkedin: bool = False
    has_github: bool = False
    has_tables: bool = False
    word_count: int = 0
    sections_found: list[str] = Field(default_factory=list)
    page_count: int | None = None
    issues: list[str] = Field(default_factory=list)


class LLMJudgement(LLMModel):
    """The only result model the LLM fills"""
    experience_relevance: int = Field(ge = 0, le = 10)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    verdict: str

class CategoryScore(BaseModel):
    name: str
    points: float
    max_points: float
    notes: list[str] = Field(default_factory=list)

class ScoreReport(BaseModel):
    """Final output for one resume"""
    candidate_name: str | None = None
    total_score: float = Field(ge = 0, le = 100)
    categories: list[CategoryScore] = Field(default_factory=list)
    knockout_failures: list[str] = Field(default_factory=list)
    knockout_unverified: list[str] = Field(default_factory = list)
    strengths: list[str] = Field(default_factory = list)
    suggestions: list[str] = Field(default_factory=list)
    verdict: str | None = None

    @property
    def eligible(self) -> bool:
        # failures disqualify not unverified
        return not self.knockout_failures

class SkillItem(BaseModel):
    """The result for ONE requirement (a single skill, or any from the grp)"""
    requirement: str
    matched_by: str | None = None
    evidence: Literal["demonstrated", "listed", "missing"]
    credit: float

class SkillMatch(BaseModel):
    required: list[SkillItem] = Field(default_factory = list)
    preferred: list[SkillItem] = Field(default_factory = list)

class KnockoutReport(BaseModel):
    """Pass/fail checks only not added to points"""
    experience_years: float = 0
    failures: list[str] = Field(default_factory=list)
    unverified: list[str] = Field(default_factory=list)
    passed: list[str] = Field(default_factory = list)

    @property
    def eligible(self) -> bool:
        # unverified do not disqualify, only failures 
        return not self.failures