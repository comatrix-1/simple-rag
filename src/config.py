from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    azure_search_endpoint: str
    azure_search_key: str
    azure_search_index: str = "rag-index"

    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 3072

    chunk_tokens: int = 450
    chunk_overlap_tokens: int = 80

    semantic_chunk_threshold: int = 10000
    semantic_breakpoint_threshold: float = 0.5

    gemini_api_key: Optional[str] = None

    class Config:
        env_file = ".env"


settings = Settings()
