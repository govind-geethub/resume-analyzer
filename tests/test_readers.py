import pytest
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE
from pypdf import PdfWriter

from resume_analyzer.readers import ReaderError, read_resume


def test_reads_docx_text(tmp_path):
    doc = Document()
    doc.add_paragraph("Rahul Sharma")
    doc.add_paragraph("Skills: Python, SQL")
    path = tmp_path / "cv.docx"
    doc.save(path)

    result = read_resume(path)
    assert result.file_type == "docx"
    assert "Skills: Python, SQL" in result.text
    assert result.page_count is None          # a docx has no fixed pages
    assert result.has_tables is False


def test_docx_tables_are_read_and_flagged(tmp_path):
    doc = Document()
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "SQL"
    path = tmp_path / "cv.docx"
    doc.save(path)

    result = read_resume(path)
    assert result.has_tables is True
    assert "Python" in result.text
    assert any("tables" in warning for warning in result.warnings)


def test_docx_hyperlink_targets_are_found(tmp_path):
    doc = Document()
    doc.add_paragraph("My GitHub")
    doc.part.relate_to("https://github.com/rahul", RELATIONSHIP_TYPE.HYPERLINK,
                       is_external=True)
    path = tmp_path / "cv.docx"
    doc.save(path)

    assert "https://github.com/rahul" in read_resume(path).links


def test_a_pdf_without_text_is_flagged_as_scanned(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)     # a page with no text at all
    path = tmp_path / "scan.pdf"
    with open(path, "wb") as handle:
        writer.write(handle)

    result = read_resume(path)
    assert result.page_count == 1
    assert any("scanned" in warning.lower() for warning in result.warnings)


@pytest.mark.parametrize("name, message", [
    ("missing.pdf", "not found"),
    ("notes.txt", "Unsupported"),
    ("broken.pdf", "Could not read"),
    ("broken.docx", "Could not read"),
])
def test_bad_files_raise_a_clear_reader_error(tmp_path, name, message):
    (tmp_path / "notes.txt").write_text("hello")
    (tmp_path / "broken.pdf").write_text("this is not a pdf")
    (tmp_path / "broken.docx").write_bytes(b"this is not a zip file")

    with pytest.raises(ReaderError, match=message):
        read_resume(tmp_path / name)