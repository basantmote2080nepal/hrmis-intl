"""Plain-text extraction for search + the AI corpus.

pypdf (BSD) is the primary PDF reader. Pages where pypdf yields almost nothing
(scanned, table-heavy) fall back to pdfplumber (MIT), which also recovers tables
as pipe-joined rows. docx goes through python-docx (paragraphs + tables). xlsx
and scanned/no-text-layer files are skipped with a logged warning (add OCR to
support them).
"""

import io
from typing import Any

from pypdf import PdfReader

# Below this many characters (stripped) a page is treated as a pypdf miss and
# retried with pdfplumber. Tuned to catch blank/scanned/table pages, not prose.
_MIN_PAGE_YIELD = 40

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class UnsupportedDocumentError(Exception):
    """Content type the corpus pipeline can't extract text from (yet)."""


def extract_text(data: bytes, content_type: str) -> str:
    if content_type == "application/pdf":
        return _extract_pdf(data)
    if content_type == DOCX_CONTENT_TYPE:
        return _extract_docx(data)
    if content_type in ("text/plain", "text/markdown"):
        return data.decode("utf-8", errors="replace").strip()
    raise UnsupportedDocumentError(content_type)


def _extract_docx(data: bytes) -> str:
    import docx  # lazy — only docx uploads pay for the import

    document = docx.Document(io.BytesIO(data))
    parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        rows: list[list[str | None]] = [[cell.text for cell in row.cells] for row in table.rows]
        table_text = _table_to_text(rows)
        if table_text:
            parts.append(table_text)
    return "\n".join(parts).strip()


def _extract_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    if any(len(text) < _MIN_PAGE_YIELD for text in pages):
        pages = _extract_pdf_with_fallback(data, pages)
    return "\n".join(p for p in pages if p).strip()


def _extract_pdf_with_fallback(data: bytes, pypdf_pages: list[str]) -> list[str]:
    """Re-read low-yield pages with pdfplumber; keep pypdf's text where it won."""
    with _open_pdfplumber(data) as pdf:
        plumber_pages = pdf.pages
        result: list[str] = []
        for i, pypdf_text in enumerate(pypdf_pages):
            if len(pypdf_text) >= _MIN_PAGE_YIELD or i >= len(plumber_pages):
                result.append(pypdf_text)
                continue
            page = plumber_pages[i]
            prose = (page.extract_text() or "").strip()
            tables = "\n".join(_table_to_text(t) for t in (page.extract_tables() or []))
            merged = "\n".join(part for part in (prose, tables) if part).strip()
            result.append(merged or pypdf_text)
    return result


def _open_pdfplumber(data: bytes) -> Any:
    # Imported lazily so the common (good-PDF) path never pays for pdfplumber.
    import pdfplumber

    return pdfplumber.open(io.BytesIO(data))


def _table_to_text(rows: list[list[str | None]]) -> str:
    lines = []
    for row in rows:
        if not any(cell and cell.strip() for cell in row):
            continue
        lines.append(" | ".join((cell or "").strip() for cell in row))
    return "\n".join(lines)
