class RAGError(Exception):
    pass


class IngestionError(RAGError):
    pass


class RetrievalError(RAGError):
    pass


class ConfigurationError(RAGError):
    pass


class DocumentProcessingError(RAGError):
    pass


class EmbeddingError(RAGError):
    pass


class LLMError(RAGError):
    pass
