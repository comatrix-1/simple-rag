from typing import Optional
import os
import hashlib
import time

from google import genai
from google.genai import types

from src.config import settings
from src.exceptions import EmbeddingError, LLMError
import structlog

logger = structlog.get_logger()

_client: Optional[genai.Client] = None
_last_request_time = 0
_MIN_DELAY_SECONDS = 0.65  # ~100 requests per minute with some buffer


def get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = settings.gemini_api_key or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise LLMError("Google API key not configured")
        _client = genai.Client(api_key=api_key)
    return _client


def get_embedding(text: str) -> list[float]:
    global _last_request_time
    
    if not text or not isinstance(text, str):
        raise EmbeddingError("Invalid text input for embedding")
    
    try:
        # Rate limiting: add delay between requests
        current_time = time.time()
        time_since_last = current_time - _last_request_time
        if time_since_last < _MIN_DELAY_SECONDS:
            time.sleep(_MIN_DELAY_SECONDS - time_since_last)
        
        client = get_client()
        response = client.models.embed_content(
            model=settings.embedding_model,
            contents=text
        )
        
        _last_request_time = time.time()
        
        if not response.embeddings or not response.embeddings[0].values:
            raise EmbeddingError("Empty embedding response")
        
        return [float(v) for v in response.embeddings[0].values]
    except Exception as e:
        logger.error("embedding_failed", error=str(e))
        raise EmbeddingError(f"Failed to get embedding: {e}")


def generate_answer(prompt: str, model: str = "gemini-2.5-flash") -> str:
    try:
        client = get_client()
        response = client.models.generate_content(
            model=model,
            contents=prompt
        )
        
        if not response.text:
            raise LLMError("Empty response from LLM")
        
        return response.text
    except Exception as e:
        logger.error("generation_failed", error=str(e))
        raise LLMError(f"Failed to generate answer: {e}")


def count_tokens(text: str, model: str = "gemini-2.5-flash") -> int:
    try:
        client = get_client()
        result = client.models.count_tokens(model=model, contents=text)
        return result.total_tokens
    except Exception as e:
        logger.warning("token_count_failed", error=str(e))
        return 0


def compute_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()
