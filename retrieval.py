from gemini_client import get_embedding
from vector_store import get_index

def retrieve(query: str, top_k: int = 5) -> list[str]:
    index = get_index()

    query_embedding = get_embedding(query)

    results = index.query(
        vector=query_embedding,
        top_k=top_k,
        include_metadata=True
    )

    return [
        match["metadata"]["text"]
        for match in results["matches"]
    ]
