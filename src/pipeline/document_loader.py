import os
from pathlib import Path
from typing import Optional
import hashlib
from datetime import datetime

from PyPDF2 import PdfReader
from docx import Document

from src.exceptions import DocumentProcessingError
import structlog

logger = structlog.get_logger()


def load_document(filepath: str) -> Optional[tuple[str, str]]:
    path = Path(filepath)
    filename = path.name
    
    try:
        if filename.lower().endswith(".txt"):
            return _load_txt(filepath, filename)
        elif filename.lower().endswith(".pdf"):
            return _load_pdf(filepath, filename)
        elif filename.lower().endswith(".docx"):
            return _load_docx(filepath, filename)
        else:
            logger.warning("unsupported_file_type", filename=filename)
            return None
    except Exception as e:
        logger.error("document_load_failed", filename=filename, error=str(e))
        raise DocumentProcessingError(f"Failed to load {filename}: {e}")


def _load_txt(filepath: str, filename: str) -> tuple[str, str]:
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read().strip()
    return text, filename


def _load_pdf(filepath: str, filename: str) -> tuple[str, str]:
    reader = PdfReader(filepath)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip(), filename


def _load_docx(filepath: str, filename: str) -> tuple[str, str]:
    doc = Document(filepath)
    text = ""
    for para in doc.paragraphs:
        text += para.text + "\n"
    return text.strip(), filename


def load_documents_from_folder(folder_path: str) -> list[tuple[str, str]]:
    folder = Path(folder_path)
    documents = []
    
    for filepath in folder.iterdir():
        if filepath.is_file():
            result = load_document(str(filepath))
            if result:
                documents.append(result)
    
    logger.info("documents_loaded", count=len(documents))
    return documents


def compute_file_hash(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def get_file_modified_time(filepath: str) -> str:
    timestamp = os.path.getmtime(filepath)
    return datetime.fromtimestamp(timestamp).isoformat()
