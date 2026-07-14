"""Paragraph-aware text chunking for the AI corpus.

Greedily packs whole paragraphs into chunks up to ``max_chars``. A paragraph
that alone exceeds the budget is split on sentence boundaries (``.!?`` and the
Devanagari-script text danda ``।``), then hard-split as a last resort so no content is dropped.
Pure and deterministic — no I/O, no randomness.
"""

import re

_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
# Split after sentence-ending punctuation followed by whitespace; keeps the
# terminator on the preceding sentence. Includes the Devanagari-script text danda (।).
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।])\s+")

DEFAULT_MAX_CHARS = 1500


def chunk_text(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> list[str]:
    paragraphs = [p.strip() for p in _PARAGRAPH_SPLIT.split(text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_oversized(para, max_chars))
            continue
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = para
    if current:
        chunks.append(current)
    return chunks


def _split_oversized(text: str, max_chars: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for sentence in _SENTENCE_SPLIT.split(text):
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_hard_split(sentence, max_chars))
            continue
        candidate = f"{current} {sentence}" if current else sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


def _hard_split(text: str, max_chars: int) -> list[str]:
    return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]
