from typing import Optional
from datetime import datetime, timezone

from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import settings
from src.clients.gemini_client import compute_hash
import structlog

logger = structlog.get_logger()


def chunk_document(
    text: str,
    source_file: str,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None
) -> list[dict]:
    size = chunk_size or settings.chunk_size
    overlap = chunk_overlap or settings.chunk_overlap
    
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ".", " "],
        length_function=len
    )
    
    chunks = splitter.split_text(text)
    file_hash = compute_hash(text)
    now = datetime.now(timezone.utc).isoformat()
    
    result = []
    for i, chunk in enumerate(chunks):
        if not chunk.strip():
            continue
        
        result.append({
            "text": chunk,
            "source_file": source_file,
            "chunk_index": i,
            "file_hash": file_hash,
            "last_modified": now,
            "access_groups": ["public"]
        })
    
    logger.info(
        "document_chunked",
        source=source_file,
        total_chunks=len(result)
    )
    
    return result
