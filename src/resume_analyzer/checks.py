import re

from .readers import ResumeFile, MIN_TEXT_CHAR
from .schemas import FormatReport, CategoryScore

# Total points
MAX_POINTS = 15

# patterns to be used every time
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

# \t is used to range every -, () will be between digits
PHONE_PATTERN = re.compile(r"\+?\d[\d \t\-()]{8,}\d")

MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
DATE_STYLES = {
    "Mon YYYY": re.compile(rf"\b{MONTH}\.?,? \d{{4}}\b", re.IGNORECASE),
    "MM/YYYY": re.compile(r"\b\d{1,2}/\d{4}\b"),
    "YYYY-MM": re.compile(r"\b\d{4}-(?:0[1-9]|1[0-2])\b"),
}

# Section headings and their similar versions
SECTION_KEYWORDS = {
    "summary": ["summary", "objective", "profile", "about me"],
    "education": ["education", "academic"],
    "experience": ["experience", "work history", "employment", "internship"],
    "skills": ["skills", "technologies"],
    "projects": ["project"],
    "certifications": ["certification", "certificate", "courses"],
    "achievements": ["achievement", "award", "honor", "responsibility", "extracurricular"],
}

# helper func
def has_phone(text: str) -> bool:
    for match in PHONE_PATTERN.finditer(text):
        digits = re.sub(r"\D", "", match.group())   # keeps only digits
        if 10 <= len(digits) <= 13:
            return True
    return False

def find_sections(text : str) -> list[str]:
    """A heading is SHORT line containing a section keyword."""
    found = []
    for raw_line in text.splitlines():
        line = raw_line.strip().rstrip(":").lower()
        # long lines are not headings
        if not line or len(line.split()) > 4:
            continue
        for section, keywords in SECTION_KEYWORDS.items():
            if section not in found and any(k in line for k in keywords):
                found.append(section)
    return found


# Main Check
def check_format(resume_file: ResumeFile) -> tuple[FormatReport, CategoryScore]:
    text = resume_file.text
    lowered = text.lower()
    all_links = " ".join(resume_file.links).lower()

    # finding : [msg, point lost]
    findings: list[tuple[str, float]] = []

    # no text score = 0
    if len(text.strip()) < MIN_TEXT_CHAR:
        report = FormatReport(
            text_extractable=False,
            has_email=False,
            has_phone=False,
            page_count=resume_file.page_count,
            issues = ["No readable text: likely a scanned/image file"],
        )
        score = CategoryScore(
            name = "Format & parseability",
            points =  0,
            max_points=MAX_POINTS,
            notes = report.issues,
        )
        return report, score

    # Contact info
    email_found = bool(EMAIL_PATTERN.search(text))
    phone_found = has_phone(text)
    if not email_found:
        findings.append(("No email address present", 4))
    if not phone_found:
        findings.append(("No phone number found", 2))

    # Profile links hyperlink -> real links
    linkedin = "linkedin.com" in lowered or "linkedin.com" in all_links
    github = "github.com" in lowered or "github.com" in all_links

    if not linkedin and not github:
        findings.append(("No LinkedIn or GitHub link found", 1))

    # Sections
    sections = find_sections(text)
    if "education" not in sections:
        findings.append(("No education section found", 2))
    if "skills" not in sections:
        findings.append(("No skills section found", 3))
    if "experience" not in sections and "projects" not in sections:
        findings.append(("No experience or projects section found", 3))

    # Length
    word_count = len(text.split())
    if word_count < 150:
        findings.append((f"Very short resume ({word_count} words)", 1))
    elif word_count > 900:
        findings.append((f"Very long resume ({word_count} words)", 1))
    if resume_file.page_count and resume_file.page_count > 2:
        findings.append((f"{resume_file.page_count} pages: keep it to 2 or less", 2))

    # Layout
    if resume_file.has_tables:
        findings.append(("Contains tables: some ATS parsers read tables poorly", 2))

    # Data consistency: Date formats, etc.
    styles_used = [name for name, pattern in DATE_STYLES.items() if pattern.search(text)]
    if len(styles_used) > 1:
        findings.append((f"Mixed date formats: {', '.join(styles_used)}", 1))

    # Private-use characters = icon fonts / special bullets that read as garbage
    odd_chars = sum(1 for ch in text if 0xE000 <= ord(ch) <= 0xF8FF or ch == "\ufffd")
    if odd_chars:
        findings.append((f"{odd_chars} unreadable symbols (icons or special bullets)", 1))

    # Turn the findings into the report and the score
    issues = [message for message, _ in findings]
    points_lost = sum(lost for _, lost in findings)

    report = FormatReport(
        text_extractable=True,
        has_email=email_found,
        has_phone=phone_found,
        has_linkedin=linkedin,
        has_github=github,
        has_tables=resume_file.has_tables,
        word_count=word_count,
        sections_found=sections,
        page_count=resume_file.page_count,
        issues=issues,
    )
    score = CategoryScore(
        name="Format & parseability",
        points=max(0, MAX_POINTS - points_lost),   # never below 0
        max_points=MAX_POINTS,
        notes=issues,
    )
    return report, score