import re
from .schemas import CategoryScore, JobDescription, Resume, SkillItem, SkillMatch


REQ_MAX_POINTS = 35
PREF_MAX_POINTS = 10

CREDIT = {"demonstrated": 1.0, "listed": 0.5, "missing": 0.0}
RANK = {"missing": 0, "listed": 1, "demonstrated": 2}

# Synonyms
SYNONYMS = {
    "golang": "go",
    "cpp": "c++",
    "csharp": "c#",
    "js": "javascript",
    "ts": "typescript",
    "postgres": "postgresql",
    "psql": "postgresql",
    "mongo": "mongodb",
    "nodejs": "node.js",
    "node": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "ci cd": "ci/cd",
    "cicd": "ci/cd",
    "rest apis": "rest",
    "rest api": "rest",
    "restful": "rest",
    "restful apis": "rest",
    "ml": "machine learning",

    # names a job might use for a category
    "version control systems": "version control",
    "cloud platforms": "cloud",
    "cloud computing": "cloud",
    "database systems": "databases",
    "sql databases": "sql",
}

CATEGORIES = {
    "version control": {"git", "github", "gitlab", "svn"},
    "cloud": {"aws", "azure", "gcp"},
    "sql": {"postgresql", "mysql", "sqlite"},
    "databases": {"sql", "postgresql", "mysql", "sqlite", "mongodb", "redis", "nosql"},
}

# Also appears in general words: special case
AMBIGUOUS = {"go", "c", "r"}

def normalize(skill: str) -> str:
    """"'Golang' -> 'go'"""
    s = re.sub(r"\s+", " ", skill.lower().strip())
    s = s.rstrip(" .,;:")
    return SYNONYMS.get(s, s)

def aliases_of(name: str) -> set[str]:
    """search for generalized tersm from the SYNONYMS"""
    return {name} | {alias for alias, canon in SYNONYMS.items() if canon == name}

def acceptable_names(skill : str) -> set[str]:
    """The names that satisfy a requirement. For a category, its members too."""
    name = normalize(skill)
    return {name} | CATEGORIES.get(name, set())

def text_mentions(text: str, names: set[str]) -> bool:
    """Is any of these skills written in free text? (whole words only)"""
    lowered = text.lower()
    for name in names:
        for alias in aliases_of(name):
            if alias in AMBIGUOUS:
                continue
            # not preceded or followed by letters/digits/+/#, so that
            # 'java' does not match 'javascript' and 'c++' matches whole
            pattern = r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])"
            if re.search(pattern, lowered):
                return True
    return False

def find_evidence(resume: Resume, names: set[str]) -> str:
    """Return demonstrated, missing, listed"""

    # Demonstrated: listed in project/experience:
    for exp in resume.experiences:
        if names & {normalize(s) for s in exp.skills_used}:
            return "demonstrated"
        if text_mentions(" ".join(exp.bullets), names):
            return "demonstrated"
    for project in resume.projects:
        if names & {normalize(t) for t in project.technologies}:
            return "demonstrated"
        if text_mentions(project.description or "", names):
            return "demonstrated"

    # Listed: only in skills section
    if names & {normalize(s) for s in resume.skills}:
        return "listed"

    return "missing"

def evaluate(alternatives: list[str], resume: Resume) -> SkillItem:
    """score ONE requirement, single skill is grp of one"""
    if len(alternatives) == 1:
        label = alternatives[0]
    else:
        label = "any of: " + " / ".join(alternatives)

    best_lvl, best_by = "missing", None
    for skills in alternatives:
        lvl = find_evidence(resume, acceptable_names(skills))
        if RANK[lvl] >  RANK[best_lvl]:
            best_lvl, best_by = lvl, skills

    return SkillItem(
        requirement=label,
        matched_by=best_by,
        evidence=best_lvl,
        credit=CREDIT[best_lvl],
    )

def make_score(name: str, items: list[SkillItem], max_points: float) -> CategoryScore:
    """Turn of list of res into points plus readable notes."""
    if not items:
        return CategoryScore(
            name = name,
            points=max_points,
            max_points=max_points,
            notes = ["The job lists none of these: full points by default"],
        )

    points = round(max_points * sum(i.credit for i in items) / len(items), 2)

    notes = []
    missing = [i.requirement for i in items if i.evidence == "missing"]
    listed = [i.requirement for i in items if i.evidence == "listed"]
    if missing: 
        notes.append("Missing: " + "; ".join(missing))
    if listed:
        notes.append("Only listed, not shown in experience / projects: " + "; ".join(listed))

    return CategoryScore(name = name, points = points, max_points = max_points, notes = notes)

# Main Function
def match_skills(job : JobDescription, resume : Resume) -> tuple[SkillMatch, CategoryScore, CategoryScore]:
    # every req becomes a list ofalternatives

    required = [[s] for s in job.required_skills]
    required += [g for g in job.required_skills_groups if g]
    preferred = [[s] for s in job.preferred_skills]

    required_items = [evaluate(r, resume) for r in required]
    preferred_items = [evaluate(p, resume) for p in preferred]

    match = SkillMatch(required = required_items, preferred=preferred_items)
    required_score = make_score("Required skills", required_items, REQ_MAX_POINTS)
    preferred_score = make_score("Preferred skills", preferred_items, PREF_MAX_POINTS)

    return match, required_score, preferred_score

