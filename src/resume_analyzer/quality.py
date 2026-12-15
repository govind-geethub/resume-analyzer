import re
from datetime import date

from .knockouts import work_intervals
from .schemas import CategoryScore, Resume

QUALITY_MAX_POINTS = 15
QUANT_POINTS = 8
VERB_POINTS = 4
BUZZ_POINTS = 3

TARGET_QUANTIFIED = 0.5
GAP_MONTHS = 6
LONG_BULLET_WORDS = 40

# Measuring metrics %, unit not versions 3.12
METRIC = re.compile(
    r"(?<![\w.])(?:[$₹€£]\s?\d|\d[\d,]*(?:\.\d+)?\s?(?:%|x\b|k\b|m\b|ms\b|\+)|\d{2,})",
    re.IGNORECASE,
)

# Weak Openings
WEAK_OPENER = re.compile(
    r"^\W*(?:responsible for|worked on|worked with|helped|helping|assisted|"
    r"involved in|duties included|tasked with|participated in)\b",
    re.IGNORECASE,
)

BUZZWORDS = [
    "hard-working", "hardworking", "team player", "go-getter", "results-driven",
    "self-motivated", "detail-oriented", "synergy", "passionate", "dynamic",
]

def statements(resume: Resume) -> list[str]:
    """Every achievement-style line: job bullets plus project descriptions."""
    lines = []
    for exp in resume.experiences:
        lines.extend(b for b in exp.bullets if b.strip())
    for project in resume.projects:
        if project.description and project.description.strip():
            lines.append(project.description)
    return lines

def check_quality(resume: Resume, today: date | None = None) -> CategoryScore:
    today = today or date.today()
    lines = statements(resume)
    notes = []

    # Nothing to judge: say so and give no points
    if not lines:
        return CategoryScore(
            name="Resume quality",
            points=0,
            max_points=QUALITY_MAX_POINTS,
            notes=["No experience bullets or project descriptions found"],
        )

    # 1. Quantified statements (8 points)
    quantified = sum(1 for line in lines if METRIC.search(line))
    ratio = quantified / len(lines)
    quant_points = QUANT_POINTS * min(1.0, ratio / TARGET_QUANTIFIED)
    if ratio < TARGET_QUANTIFIED:
        notes.append(
            f"Only {quantified} of {len(lines)} statements contain numbers: "
            "add measurable results (speed, scale, users, % improvement)"
        )

    # 2. Weak openers (4 points)
    weak = [line for line in lines if WEAK_OPENER.search(line)]
    verb_points = VERB_POINTS * (1 - len(weak) / len(lines))
    if weak:
        notes.append(
            f"{len(weak)} statements start by describing duties, e.g. "
            f"'{weak[0][:40]}': start with what you achieved"
        )

    # 3. Buzzwords (3 points, 1 lost per distinct cliché)
    text = " ".join(lines).lower()
    found = [word for word in BUZZWORDS if word in text]
    buzz_points = max(0, BUZZ_POINTS - len(found))
    if found:
        notes.append("Cliché phrases: " + ", ".join(found))

    # Notes only, no points taken away:
    long_ones = sum(1 for line in lines if len(line.split()) > LONG_BULLET_WORDS)
    if long_ones:
        notes.append(f"{long_ones} statements are over {LONG_BULLET_WORDS} words: consider splitting")

    spans = work_intervals(resume, today)
    for (_, previous_end), (next_start, _) in zip(spans, spans[1:]):
        gap = next_start - previous_end - 1
        if gap > GAP_MONTHS:
            notes.append(f"A {gap}-month gap between jobs (informational, not penalized)")

    points = round(quant_points + verb_points + buzz_points, 2)
    return CategoryScore(
        name="Resume quality",
        points=points,
        max_points=QUALITY_MAX_POINTS,
        notes=notes,
    )