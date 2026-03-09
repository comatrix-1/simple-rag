from typing import Optional
import re

from src.clients.azure_search import azure_search_client
from src.clients.gemini_client import get_embedding, compute_hash
from src.pipeline.chunking import chunk_document
from src.pipeline.document_loader import load_documents_from_folder, compute_file_hash, get_file_modified_time
from src.exceptions import IngestionError
import structlog

logger = structlog.get_logger()


def sanitize_filename(filename: str) -> str:
    """Sanitize filename to create valid Azure Search document keys."""
    # Remove file extension
    name = filename.rsplit('.', 1)[0]
    # Replace spaces and dots with underscores, remove other invalid characters
    sanitized = re.sub(r'[^\w\-]', '_', name)
    # Remove multiple consecutive underscores
    sanitized = re.sub(r'_+', '_', sanitized)
    # Remove leading/trailing underscores
    sanitized = sanitized.strip('_')
    return sanitized


def ingest_documents(folder_path: str, force_reindex: bool = False):
    documents = load_documents_from_folder(folder_path)
    
    if not documents:
        raise IngestionError(f"No documents found in {folder_path}")
    
    existing_docs = _get_existing_documents() if not force_reindex else {}
    
    # Handle deleted files
    current_files = {filename for _, filename in documents}
    deleted_files = set(existing_docs.keys()) - current_files
    
    if deleted_files and not force_reindex:
        chunk_ids_to_delete = []
        for filename in deleted_files:
            chunk_ids_to_delete.extend(existing_docs[filename]["chunk_ids"])
        
        if chunk_ids_to_delete:
            azure_search_client.delete_documents(chunk_ids_to_delete)
            logger.info("deleted_documents", files=len(deleted_files), chunks=len(chunk_ids_to_delete), deleted_files=list(deleted_files))
    
    to_upsert = []
    
    for text, filename in documents:
        if not text:
            continue
        
        file_hash = compute_hash(text)
        
        if filename in existing_docs and existing_docs[filename]["hash"] == file_hash:
            logger.info("document_unchanged_skipping", filename=filename)
            continue
        
        chunks = chunk_document(text, filename)
        
        sanitized_filename = sanitize_filename(filename)
        
        for chunk in chunks:
            embedding = get_embedding(chunk["text"])
            
            doc = {
                "id": f"{sanitized_filename}_{chunk['chunk_index']}",
                "text": chunk["text"],
                "source_file": chunk["source_file"],
                "chunk_index": chunk["chunk_index"],
                "file_hash": chunk["file_hash"],
                "last_modified": chunk["last_modified"],
                "access_groups": chunk["access_groups"],
                "embedding": embedding
            }
            to_upsert.append(doc)
    
    if to_upsert:
        azure_search_client.upsert_documents(to_upsert)
        logger.info("ingestion_complete", documents=len(documents), chunks=len(to_upsert))
    else:
        logger.info("no_documents_to_ingest")


def _get_existing_documents() -> dict:
    try:
        results = azure_search_client.search_client.search(
            search_text="*",
            select=["source_file", "file_hash", "id"],
            top=1000
        )
        
        existing = {}
        for doc in results:
            source = doc.get("source_file")
            if source:
                if source not in existing:
                    existing[source] = {"hash": doc.get("file_hash"), "chunk_ids": []}
                existing[source]["chunk_ids"].append(doc.get("id"))
        return existing
    except Exception:
        return {}
