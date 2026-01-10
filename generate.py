from google import genai
import os

# Initialize the client with explicit API key
client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

def answer_question(context_chunks: list[str], question: str) -> str:
    context = "\n\n".join(context_chunks)

    prompt = f"""
    You are a helpful assistant.
    Answer the question using ONLY the context below.
    If the answer is not present, say you do not know.

    Context:
    {context}

    Question:
    {question}
    """

    # Use the correct method and parameter name
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )

    # Simplified text access
    return response.text