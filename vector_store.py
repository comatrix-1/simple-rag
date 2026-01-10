import os
from pinecone import Pinecone, ServerlessSpec

INDEX_NAME = "simple-rag"
DIMENSION = 768  # Gemini embeddings dimension

def get_index():
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

    if INDEX_NAME not in pc.list_indexes().names():
        pc.create_index(
            name=INDEX_NAME,
            dimension=DIMENSION,
            metric="cosine",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1"
            )
        )

    return pc.Index(INDEX_NAME)
