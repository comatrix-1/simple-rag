from typing import Optional
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
from azure.core.credentials import AzureKeyCredential

from src.config import settings
from src.exceptions import ConfigurationError
import structlog

logger = structlog.get_logger()


class AzureSearchClient:
    def __init__(self):
        self.endpoint = settings.azure_search_endpoint
        self.key = settings.azure_search_key
        self.index_name = settings.azure_search_index
        
        if not self.endpoint or not self.key:
            raise ConfigurationError("Azure Search endpoint and key are required")
        
        self.credential = AzureKeyCredential(self.key)
        self._search_client: Optional[SearchClient] = None
        self._index_client: Optional[SearchIndexClient] = None

    @property
    def search_client(self) -> SearchClient:
        if self._search_client is None:
            self._search_client = SearchClient(
                endpoint=self.endpoint,
                index_name=self.index_name,
                credential=self.credential
            )
        return self._search_client

    @property
    def index_client(self) -> SearchIndexClient:
        if self._index_client is None:
            self._index_client = SearchIndexClient(
                endpoint=self.endpoint,
                credential=self.credential
            )
        return self._index_client

    def delete_index(self):
        """Delete the search index."""
        try:
            self.index_client.delete_index(self.index_name)
            logger.info("index_deleted", index=self.index_name)
        except Exception as e:
            logger.warning("index_delete_failed", error=str(e))

    def create_index_if_not_exists(self):
        index_names = [idx.name for idx in self.index_client.list_indexes()]
        
        if self.index_name in index_names:
            logger.info("index_already_exists", index=self.index_name)
            return

        fields = [
            SearchField(name="id", type=SearchFieldDataType.String, key=True),
            SearchField(name="text", type=SearchFieldDataType.String, searchable=True, retrievable=True),
            SearchField(name="source_file", type=SearchFieldDataType.String, filterable=True, retrievable=True),
            SearchField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True, retrievable=True),
            SearchField(name="file_hash", type=SearchFieldDataType.String, filterable=True, retrievable=True),
            SearchField(name="last_modified", type=SearchFieldDataType.DateTimeOffset, filterable=True, retrievable=True),
            SearchField(name="access_groups", type=SearchFieldDataType.Collection(SearchFieldDataType.String), filterable=True, retrievable=True),
            SearchField(
                name="embedding",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                vector_search_dimensions=settings.embedding_dimension,
                vector_search_profile_name="default"
            )
        ]

        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(
                    name="default",
                    kind="hnsw"
                )
            ],
            profiles=[
                VectorSearchProfile(
                    name="default",
                    algorithm_configuration_name="default"
                )
            ]
        )

        index = SearchIndex(
            name=self.index_name,
            fields=fields,
            vector_search=vector_search
        )

        self.index_client.create_index(index)
        logger.info("index_created", index=self.index_name)

    def search(
        self,
        query: str,
        query_vector: list[float],
        top_k: int = 10,
        filters: Optional[str] = None
    ):
        from azure.search.documents.models import VectorizedQuery
        
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=top_k,
            fields="embedding"
        )

        return self.search_client.search(
            search_text=query if query else "*",
            vector_queries=[vector_query],
            top=top_k,
            include_total_count=True,
            filter=filters
        )

    def upsert_documents(self, documents: list[dict]):
        self.search_client.upload_documents(documents=documents)
        logger.info("documents_upserted", count=len(documents))

    def delete_documents(self, document_ids: list[str]):
        for doc_id in document_ids:
            self.search_client.delete_documents([{"id": doc_id}])


azure_search_client = AzureSearchClient()
