from typing import Optional, List

from src.clients.azure_search import azure_search_client
from src.clients.gemini_client import get_embedding
from src.exceptions import RetrievalError
import structlog

logger = structlog.get_logger()


def retrieve(
    query: str,
    top_k: int = 5,
    user_groups: Optional[List[str]] = None
) -> List[str]:
    if not query:
        raise RetrievalError("Empty query")
    
    try:
        query_embedding = get_embedding(query)
    except Exception as e:
        logger.error("embedding_failed", error=str(e))
        raise RetrievalError(f"Failed to embed query: {e}")
    
    filters = None
    if user_groups:
        group_filters = [f"access_groups/any(g:g eq '{group}')" for group in user_groups]
        filters = " or ".join(group_filters)
    
    try:
        results = azure_search_client.search(
            query=query,
            query_vector=query_embedding,
            top_k=top_k,
            filters=filters
        )
    except Exception as e:
        logger.error("search_failed", error=str(e))
        raise RetrievalError(f"Search failed: {e}")
    
    chunks = []
    for result in results:
        text = result.get("text")
        if text:
            chunks.append(text)
    
    logger.info("retrieval_complete", query=query[:30], results=len(chunks))
    
    return chunks
