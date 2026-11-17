"""Turn an uploaded file into page-numbered chunks of text.

- PDFs keep their real page numbers.
- DOCX, TXT and MD have no pages, so text is split into "pages" of roughly one
  printed page (~3,000 characters, at paragraph breaks). Citations then point to a
  section the viewer can show, instead of one giant page 1.
- Chunks never cross a page boundary, so every chunk has exactly one page number.
"""

import io
import math
import re
from dataclasses import dataclass
from pathlib import PurePath

from app.core.errors import AppError

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TXT = "text/plain"
MD = "text/markdown"

CONTENT_TYPES = {".pdf": PDF, ".docx": DOCX, ".txt": TXT, ".md": MD, ".markdown": MD}
VIRTUAL_PAGE_CHARS = 3000
CHARS_PER_TOKEN = 3.5  # conservative estimate for English with a WordPiece tokenizer


class UnsupportedFileError(AppError):
    status_code = 415
    code = "unsupported_file"


class ExtractionError(Exception):
    """The file is valid but no usable text could be extracted (user-facing message)."""


@dataclass(frozen=True)
class ChunkDraft:
    page_number: int
    chunk_index: int
    content: str
    token_count: int


def detect_content_type(filename: str, head: bytes) -> str:
    """Validate the extension *and* the file's first bytes; return the content type."""
    ext = PurePath(filename).suffix.lower()
    content_type = CONTENT_TYPES.get(ext)
    if content_type is None:
        raise UnsupportedFileError("Only PDF, DOCX, TXT and MD files are supported.")
    if content_type == PDF and not head.startswith(b"%PDF"):
        raise UnsupportedFileError(f"{filename} doesn't look like a valid PDF.")
    if content_type == DOCX and not head.startswith(b"PK\x03\x04"):
        raise UnsupportedFileError(f"{filename} doesn't look like a valid Word document.")
    if content_type in (TXT, MD) and b"\x00" in head:
        raise UnsupportedFileError(f"{filename} looks like a binary file, not text.")
    return content_type


def normalize_text(text: str) -> str:
    """Collapse whitespace and strip characters Postgres can't store (NUL)."""
    text = text.replace("\x00", "")
    text = re.sub(r"-\n(?=[a-z])", "", text)  # re-join words hyphenated across lines
    return re.sub(r"\s+", " ", text).strip()


def _split_virtual_pages(text: str) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pages: list[str] = []
    current: list[str] = []
    size = 0
    for paragraph in paragraphs:
        if current and size + len(paragraph) > VIRTUAL_PAGE_CHARS:
            pages.append("\n\n".join(current))
            current, size = [], 0
        current.append(paragraph)
        size += len(paragraph)
    if current:
        pages.append("\n\n".join(current))
    return pages


def extract_pages(data: bytes, content_type: str) -> list[str]:
    """Return the raw text of each page (index 0 = page 1)."""
    if content_type == PDF:
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ExtractionError("This PDF is password-protected.")
            return [page.extract_text() or "" for page in reader.pages]
        except ExtractionError:
            raise
        except Exception as exc:
            raise ExtractionError("This PDF is damaged or couldn't be read.") from exc

    if content_type == DOCX:
        from docx import Document as DocxDocument

        try:
            doc = DocxDocument(io.BytesIO(data))
        except Exception as exc:
            raise ExtractionError("This Word document is damaged or couldn't be read.") from exc
        blocks = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                blocks.append(" | ".join(cell.text for cell in row.cells))
        return _split_virtual_pages("\n\n".join(blocks))

    text = data.decode("utf-8-sig", errors="replace")
    return _split_virtual_pages(text)


def page_text(data: bytes, content_type: str, page_number: int) -> tuple[str, int]:
    """Normalized text of one page and the total page count (for the text viewer)."""
    pages = extract_pages(data, content_type)
    if not 1 <= page_number <= len(pages):
        raise IndexError(page_number)
    return normalize_text(pages[page_number - 1]), len(pages)


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / CHARS_PER_TOKEN)) if text else 0


def chunk_pages(pages: list[str], size: int, overlap: int) -> list[ChunkDraft]:
    """Split each page into overlapping chunks of about `size` tokens.

    Overlap repeats the end of one chunk at the start of the next, so a sentence
    that falls on a boundary is still found whole in at least one chunk.
    """
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    # Budget in characters (tokens x chars-per-token); each word costs its length + a space.
    max_chars = int(size * CHARS_PER_TOKEN)
    overlap_chars = int(overlap * CHARS_PER_TOKEN)
    chunks: list[ChunkDraft] = []
    for page_number, raw in enumerate(pages, start=1):
        words = [w for w in normalize_text(raw).split(" ") if w]
        start = 0
        while start < len(words):
            end, used = start, -1  # -1: no space before the first word
            while end < len(words) and (end == start or used + 1 + len(words[end]) <= max_chars):
                used += 1 + len(words[end])
                end += 1
            content = " ".join(words[start:end])[: max_chars if end == start + 1 else None]
            chunks.append(ChunkDraft(page_number, len(chunks), content, estimate_tokens(content)))
            if end >= len(words):
                break
            # Step back far enough to repeat ~`overlap` tokens, but always move forward.
            back, back_chars = end, 0
            while back > start + 1 and back_chars < overlap_chars:
                back -= 1
                back_chars += 1 + len(words[back])
            start = back
    return chunks
