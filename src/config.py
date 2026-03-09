from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    azure_search_endpoint: str
    azure_search_key: str
    azure_search_index: str = "rag-index"
    
    embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 3072
    
    chunk_size: int = 1024
    chunk_overlap: int = 100
    
    gemini_api_key: Optional[str] = None
    
    class Config:
        env_file = ".env"


settings = Settings()
