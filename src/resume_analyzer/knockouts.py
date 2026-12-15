import re
from datetime import date
from .schemas import JobDescription, Resume, KnockoutReport

# keywords for job currently going on
PRESENT_WORDS = {"present", "current", "now", "ongoing", "today"}
DATE_PATTERN = re.compile(r"(\d{4})(?:-(\d{1,2}))?")    # "2024-06" or "2024"

# Education lvl: high lvl: high no.
LEVEL_NAMES = {1: "diploma", 2: "bachelor's", 3: "master's", 4: "PhD"}

# Full words: safe to search in the job description text
LEVEL_WORDS = [
    (4, r"ph\.?d|doctorate|doctoral"),
    (3, r"master"),
    (2, r"bachelor|undergraduate"),
    (1, r"diploma|associate degree"),
]
# Abbreviations: only used on the candidate's own degree field, because
# "b.e" or "m.s" could match ordinary words inside a job description.
LEVEL_ABBREVIATIONS = [
    (3, r"m\.?tech|m\.?sc|m\.?s|m\.?e|mba|mca"),
    (2, r"b\.?tech|b\.?sc|b\.?e|b\.?s|b\.?a|bca"),
]

# ---------- dates and experience ----------

def month_index(value: str | None, year_only_month: int, today: date) -> int | None:
    """Turn '2024-06' into a month number (year*12 + month) so we can subtract."""
    if not value:
        return None
    value = value.strip().lower()
    if value in PRESENT_WORDS:
        return today.year * 12 + today.month
    match = DATE_PATTERN.search(value)
    if not match:
        return None
    month = int(match.group(2)) if match.group(2) else year_only_month
    month = min(max(month, 1), 12)
    return int(match.group(1)) * 12 + month

def work_intervals(resume: Resume, today: date) -> list[list[int]]:
    """Each job as (start, end) in months, with overlapping jobs merged."""
    now = today.year * 12 + today.month
    spans = []
    for exp in resume.experiences:
        start = month_index(exp.start_date, 1, today)
        if start is None or start > now:
            continue                       # no usable start date: skip
        end = month_index(exp.end_date, 12, today)
        if end is None:
            end = start                    # unknown end: count one month only
        end = min(end, now)                # a job can't end in the future
        if end >= start:
            spans.append([start, end])

    spans.sort()
    merged = []
    for start, end in spans:
        # overlapping or back-to-back months become one stretch of work
        if merged and start <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start,end])
    return merged

def experience_years(resume: Resume, today: date) -> float:
    months = sum(end - start + 1 for start, end in work_intervals(resume, today))
    return round(months/12, 1)

# Education
def detect_level(text: str, abbreviations: bool = False) -> int | None:
    lowered = text.lower()
    patterns = LEVEL_WORDS + (LEVEL_ABBREVIATIONS if abbreviations else [])
    best = None
    for level, pattern in patterns: 
        if re.search(rf"\b(?:{pattern})\b", lowered):
            best = max(best or 0, level)
    return best

# Main Check
def check_knockouts(job: JobDescription, resume: Resume, today: date | None = None) -> KnockoutReport:
    today = today or date.today()
    report = KnockoutReport()
    years = experience_years(resume, today)
    report.experience_years = years

    # Min. yrs of exp.
    if job.minimum_experience_years is not None:
        needed = job.minimum_experience_years
        has_dates = bool(work_intervals(resume, today))
        if years >= needed:
            report.passed.append(f"Experience: {years} years (needs {needed})")
        elif resume.experiences and not has_dates:
            # can't identify dates
            report.unverified.append("Experience: no readable dates on the listed jobs")
        else:
            report.failures.append(f"Experience: needs {needed} years, found {years}")

    # Education lvl
    required_txt = " ".join(job.education_requirements)
    required_lvl = detect_level(required_txt)
    if required_lvl:
        # pursuing or, in process of etc. are also considered
        allows_in_progress = bool(re.search(
            r"pursuing | in the process | currently | enrolled | final.?year | expected ",
            required_txt.lower(),
        ))

        # highest degree
        best_lvl, best_entry = None, None
        for edu in resume.education:
            lvl = detect_level(
                f"{edu.degree or ''} {edu.field_of_study or ''}", abbreviations=True
            )
            if lvl and (best_lvl is None or lvl > best_lvl):
                best_lvl, best_entry = lvl, edu

        label = LEVEL_NAMES[required_lvl]
        if best_lvl is None:
            report.unverified.append(f"Education: could not read your degree level (job needs {label})")
        elif best_lvl < required_lvl:
            report.failures.append(f"Education: job needs a {label} degree, found {LEVEL_NAMES[best_lvl]}")
        else:
            in_progress = bool(
                best_entry and best_entry.graduation_year
                and best_entry.graduation_year > today.year
            )
            if in_progress and not allows_in_progress:
                report.unverified.append(f"Education: degree is in progress, the job may need a completed {label} degree")
            else:
                report.passed.append(f"Education: meets the {label} requirement")

    # Required Certifications
    for cert in job.required_certifications:
        have = any(cert.lower() in c.lower() for c in resume.certifications)
        if have:
            report.passed.append(f"Certification: {cert}")
        else:
            report.failures.append(f"Missing required certification: {cert}")

    return report



    