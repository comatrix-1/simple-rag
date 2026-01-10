import hashlib
from gemini_client import get_embedding
from vector_store import get_index

def ingest_documents(documents: list[str]):
    index = get_index()
    vectors = []

    for doc in documents:
        if not doc or not isinstance(doc, str):
            continue

        doc_id = hashlib.md5(doc.encode("utf-8")).hexdigest()
        
        embedding = get_embedding(doc)
        
        clean_values = [float(v) for v in embedding]

        vectors.append({
            "id": doc_id,
            "values": clean_values,
            "metadata": {"text": str(doc)}
        })

    if vectors:
        actual_dim = len(vectors[0]["values"])
        print(f"Sending {len(vectors)} vectors with dimension: {actual_dim}")
        
    index.upsert(vectors=vectors)
    print(f"Successfully ingested {len(documents)} documents.")