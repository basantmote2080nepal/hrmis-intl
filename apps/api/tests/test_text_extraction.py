import io

import docx
import pytest

from app.services.text_extraction import (
    DOCX_CONTENT_TYPE,
    UnsupportedDocumentError,
    extract_text,
)


def test_plain_text() -> None:
    assert extract_text(b"Hello world.", "text/plain") == "Hello world."


def test_markdown() -> None:
    assert extract_text(b"# Title\n\nBody.", "text/markdown") == "# Title\n\nBody."


def test_unsupported_type_raises() -> None:
    with pytest.raises(UnsupportedDocumentError):
        extract_text(b"\x00\x01", "application/vnd.ms-excel")


def test_docx_paragraphs_and_tables() -> None:
    document = docx.Document()
    document.add_paragraph("First paragraph.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Region"
    table.rows[0].cells[1].text = "North"
    buffer = io.BytesIO()
    document.save(buffer)

    text = extract_text(buffer.getvalue(), DOCX_CONTENT_TYPE)
    assert "First paragraph." in text
    assert "Region | North" in text
