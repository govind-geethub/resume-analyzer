from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader
from docx import Document

# if less than this -> scanned img
MIN_TEXT_CHAR = 100

class ReaderError(Exception):
    """Raised when a file can't be read (unsupported, corrupt, locked)"""

@dataclass
class ResumeFile: 
    """Everyting we learn about a resume file before the LLM sees it."""
    path: Path
    file_type: str
    text: str
    page_count: int | None
    has_tables: bool
    links: list[str] = field(default_factory = list)
    warnings: list[str] = field(default_factory = list)

def pdf_links(page) -> list[str]:
    """Collect URLs behind clickable text"""
    links = []
    annotations = page.get("/Annots")
    if not annotations:
        return links
    for annotation in annotations:
        obj = annotation.get_object()
        action = obj.get("/A")      # action of a link
        if action:
            uri = action.get_object().get("/URI")
            if uri:
                links.append(str(uri))
    return links

def read_pdf(file_path: Path) -> ResumeFile:
    try: 
        reader  = PdfReader(file_path)
        if reader.is_encrypted:
            raise ReaderError(f"{file_path.name} is password protected")
        
        text = ""
        links = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
            links.extend(pdf_links(page))

        page_count = len(reader.pages)
    except ReaderError:
        raise
    except Exception as e:
        raise ReaderError(f"Could not read {file_path.name}: {e}")

    warnings = []
    if len(text.strip()) < MIN_TEXT_CHAR:
        warnings.append("Very little text found: likely a scanned/image PDF")

    return ResumeFile(
        path = file_path,
        file_type = "pdf",
        text = text,
        page_count = page_count,
        has_tables=False,
        links = list(dict.fromkeys(links)),
        warnings = warnings,
    )

def read_docx(file_path: Path) -> ResumeFile:
    try:
        document = Document(file_path)
    except Exception as e:                 # not a real docx, corrupt, etc.
        raise ReaderError(f"Could not read {file_path.name}: {e}")

    lines = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            lines.append(paragraph.text.strip())

    # Tables are read separately, so their position in the page is lost.
    # Merged cells can repeat the same text, so skip consecutive duplicates.
    for table in document.tables:
        for row in table.rows:
            previous = None
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text and cell_text != previous:
                    lines.append(cell_text)
                previous = cell_text

    # Hyperlinks in a docx are stored as relationships, not in the text
    links = []
    for rel in document.part.rels.values():
        if "hyperlink" in rel.reltype:
            links.append(rel.target_ref)

    text = "\n".join(lines)
    has_tables = len(document.tables) > 0

    warnings = []
    if len(text.strip()) < MIN_TEXT_CHAR:
        warnings.append("Very little text found in the document")
    if has_tables:
        warnings.append("Contains tables: some ATS parsers read tables poorly")

    return ResumeFile(
        path=file_path,
        file_type="docx",
        text=text,
        page_count=None,
        has_tables=has_tables,
        links=list(dict.fromkeys(links)),
        warnings=warnings,
    )

def read_resume(file_path) -> ResumeFile:
    """Pick the right reader based on the file extension."""
    file_path = Path(file_path)             # accept str or Path

    if not file_path.exists():
        raise ReaderError(f"File not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return read_pdf(file_path)
    if suffix == ".docx":
        return read_docx(file_path)

    raise ReaderError(f"Unsupported file type: {suffix} ({file_path.name})")