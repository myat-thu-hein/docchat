import io

import pytest
from docx import Document as DocxDocument

from app.services.ingestion import (
    DOCX,
    MD,
    PDF,
    TXT,
    UnsupportedFileError,
    chunk_pages,
    detect_content_type,
    estimate_tokens,
    extract_pages,
    normalize_text,
)
from tests.conftest import HANDBOOK_PDF


def test_pdf_pages_keep_their_numbers() -> None:
    pages = extract_pages(HANDBOOK_PDF.read_bytes(), PDF)

    assert len(pages) == 6
    assert "home office stipend" in pages[2]


def test_docx_text_and_tables_are_extracted() -> None:
    doc = DocxDocument()
    doc.add_paragraph("Quarterly report introduction.")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Revenue"
    table.rows[0].cells[1].text = "4.2M"
    buffer = io.BytesIO()
    doc.save(buffer)

    pages = extract_pages(buffer.getvalue(), DOCX)

    assert "Quarterly report introduction." in pages[0]
    assert "Revenue | 4.2M" in pages[0]


def test_long_text_is_split_into_virtual_pages() -> None:
    paragraphs = [f"Paragraph {i}. " + "word " * 150 for i in range(20)]

    pages = extract_pages("\n\n".join(paragraphs).encode(), TXT)

    assert len(pages) > 3
    assert pages[0].startswith("Paragraph 0.")


def test_normalize_text_collapses_whitespace_and_drops_nul() -> None:
    assert normalize_text("a\x00b \n\n  c\tsplit-\nword") == "ab c splitword"


def test_chunks_respect_size_overlap_and_page_boundaries() -> None:
    page_one = " ".join(f"alpha{i}" for i in range(400))
    page_two = "short second page"

    chunks = chunk_pages([page_one, page_two], size=100, overlap=20)

    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.token_count <= 100 for c in chunks)
    assert chunks[-1].page_number == 2 and chunks[-1].content == page_two
    first, second = chunks[0].content.split(), chunks[1].content.split()
    assert first[-1] in second  # overlap: the next chunk repeats the end of the previous one
    covered = {w for c in chunks if c.page_number == 1 for w in c.content.split()}
    assert covered == set(page_one.split())  # nothing lost


def test_chunker_handles_empty_pages_and_giant_words() -> None:
    chunks = chunk_pages(["", "x" * 5000], size=50, overlap=10)

    assert len(chunks) == 1 and chunks[0].page_number == 2


def test_estimate_tokens() -> None:
    assert estimate_tokens("") == 0
    assert 20 <= estimate_tokens("word " * 20) <= 35


@pytest.mark.parametrize(
    ("name", "head", "expected"),
    [
        ("a.pdf", b"%PDF-1.7", PDF),
        ("a.DOCX", b"PK\x03\x04xx", DOCX),
        ("notes.txt", b"hello", TXT),
        ("readme.md", b"# Title", MD),
    ],
)
def test_detect_content_type_accepts_valid_files(name: str, head: bytes, expected: str) -> None:
    assert detect_content_type(name, head) == expected


@pytest.mark.parametrize(
    ("name", "head"),
    [
        ("virus.exe", b"MZ"),
        ("fake.pdf", b"<html>"),
        ("fake.docx", b"%PDF"),
        ("bin.txt", b"\x00\x01"),
    ],
)
def test_detect_content_type_rejects_bad_files(name: str, head: bytes) -> None:
    with pytest.raises(UnsupportedFileError):
        detect_content_type(name, head)
