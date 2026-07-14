from app.services.rag.chunking import chunk_text


def test_short_text_is_one_chunk() -> None:
    assert chunk_text("A single short paragraph.") == ["A single short paragraph."]


def test_packs_paragraphs_under_budget() -> None:
    text = "Para one.\n\nPara two.\n\nPara three."
    chunks = chunk_text(text, max_chars=1000)
    assert len(chunks) == 1
    assert "Para one." in chunks[0] and "Para three." in chunks[0]


def test_splits_when_over_budget() -> None:
    text = "\n\n".join(f"Paragraph number {i} with some words." for i in range(20))
    chunks = chunk_text(text, max_chars=80)
    assert len(chunks) > 1
    assert all(len(c) <= 80 for c in chunks)


def test_oversized_paragraph_is_sentence_split() -> None:
    para = " ".join(f"Sentence {i}." for i in range(50))
    chunks = chunk_text(para, max_chars=60)
    assert len(chunks) > 1
    assert all(len(c) <= 60 for c in chunks)


def test_no_content_dropped() -> None:
    text = "First. Second. Third."
    joined = " ".join(chunk_text(text, max_chars=10))
    for word in ("First", "Second", "Third"):
        assert word in joined
