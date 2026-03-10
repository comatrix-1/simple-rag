from __future__ import annotations

from typing import List, Optional
from datetime import datetime, timezone

import structlog

from src.config import settings
from src.clients.gemini_client import compute_hash

logger = structlog.get_logger()

def estimate_tokens(text: str) -> int:
    """
    Cheap token estimate (≈4 chars per token).
    Replace with tiktoken for higher accuracy if needed.
    """
    return max(1, len(text) // 4)

def split_sentences(text: str) -> List[str]:
    """
    Lightweight sentence splitting.
    """
    text = text.replace("\n", " ")
    sentences = [s.strip() for s in text.split(". ") if s.strip()]

    # restore punctuation
    return [s + "." if not s.endswith(".") else s for s in sentences]

def build_token_chunks(
    sentences: List[str],
    max_tokens: int,
) -> List[str]:
    """
    Dynamically merge sentences until token limit is reached.
    """

    chunks = []
    current_chunk = []
    current_tokens = 0

    for sentence in sentences:

        sentence_tokens = estimate_tokens(sentence)

        if current_tokens + sentence_tokens > max_tokens:

            if current_chunk:
                chunks.append(" ".join(current_chunk))

            current_chunk = [sentence]
            current_tokens = sentence_tokens

        else:
            current_chunk.append(sentence)
            current_tokens += sentence_tokens

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks

def apply_sliding_window(
    chunks: List[str],
    overlap_tokens: int,
) -> List[str]:
    """
    Adds contextual overlap between chunks.
    """

    if overlap_tokens <= 0:
        return chunks

    overlapped_chunks = []

    for i, chunk in enumerate(chunks):

        if i == 0:
            overlapped_chunks.append(chunk)
            continue

        prev_chunk = overlapped_chunks[-1]

        prev_words = prev_chunk.split()
        overlap_words = prev_words[-overlap_tokens:]

        new_chunk = " ".join(overlap_words) + " " + chunk
        overlapped_chunks.append(new_chunk)

    return overlapped_chunks

def build_chunk_dicts(
    chunks: List[str],
    source_file: str,
    file_hash: str,
) -> List[dict]:

    now = datetime.now(timezone.utc).isoformat()

    results = [
        {
            "text": chunk,
            "source_file": source_file,
            "chunk_index": i,
            "file_hash": file_hash,
            "last_modified": now,
            "access_groups": ["public"],
        }
        for i, chunk in enumerate(chunks)
        if chunk.strip()
    ]

    logger.info(
        "document_chunked",
        source=source_file,
        total_chunks=len(results),
    )

    return results

def recursive_chunk(
    text: str,
    source_file: str,
) -> List[dict]:
    chunks = simple_recursive_split(
        text,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )

    return build_chunk_dicts(
        chunks,
        source_file,
        compute_hash(text),
    )

def simple_recursive_split(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    separators: List[str] | None = None,
) -> List[str]:
    """
    Alternative to LangChain's RecursiveCharacterTextSplitter.
    """
    
    separators = separators or ["\n\n", "\n", ". ", " "]

    chunks: List[str] = []
    _split_recursively(text, chunk_size, separators, chunks)

    if chunk_overlap > 0:
        return _apply_overlap(chunks, chunk_overlap)

    return chunks


def _split_recursively(
    text: str,
    chunk_size: int,
    separators: List[str],
    output: List[str],
) -> None:

    if len(text) <= chunk_size or not separators:
        output.append(text.strip())
        return

    sep = separators[0]
    parts = text.split(sep)

    _merge_parts(parts, sep, chunk_size, separators, output)


def _merge_parts(
    parts: List[str],
    sep: str,
    chunk_size: int,
    separators: List[str],
    output: List[str],
) -> None:

    current = ""

    for part in parts:
        candidate = f"{current}{sep}{part}" if current else part

        if len(candidate) <= chunk_size:
            current = candidate
            continue

        if current:
            output.append(current.strip())

        _handle_large_part(part, chunk_size, separators, output)
        current = "" if len(part) > chunk_size else part

    if current:
        output.append(current.strip())


def _handle_large_part(
    part: str,
    chunk_size: int,
    separators: List[str],
    output: List[str],
) -> None:

    if len(part) > chunk_size:
        _split_recursively(part, chunk_size, separators[1:], output)


def _apply_overlap(chunks: List[str], overlap: int) -> List[str]:

    if len(chunks) < 2:
        return chunks

    overlapped = [chunks[0]]

    for chunk in chunks[1:]:
        prev = overlapped[-1]
        prefix = prev[-overlap:]
        overlapped.append(prefix + chunk)

    return overlapped

def chunk_document(
    text: str,
    source_file: str,
    chunk_tokens: Optional[int] = None,
    overlap_tokens: Optional[int] = None,
) -> List[dict]:

    chunk_tokens = chunk_tokens or settings.chunk_tokens
    overlap_tokens = overlap_tokens or settings.chunk_overlap_tokens

    try:

        sentences = split_sentences(text)

        if len(sentences) < 2:
            return recursive_chunk(text, source_file)

        base_chunks = build_token_chunks(
            sentences,
            chunk_tokens,
        )

        final_chunks = apply_sliding_window(
            base_chunks,
            overlap_tokens,
        )

        return build_chunk_dicts(
            final_chunks,
            source_file,
            compute_hash(text),
        )

    except Exception as exc:

        logger.warning(
            "chunking_failed_fallback_recursive",
            source=source_file,
            error=str(exc),
        )

        return recursive_chunk(text, source_file)