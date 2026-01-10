from google import genai
import os

key = os.getenv("GOOGLE_API_KEY")
print(f"API Key found: {key is not None}") # If this is False, that's your problem!

client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY")
)

def get_embedding(text: str) -> list[float]:
    response = client.models.embed_content(
        model="text-embedding-004",
        contents=text
    )
    # The response structure is also slightly different
    return response.embeddings[0].values