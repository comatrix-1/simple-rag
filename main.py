from dotenv import load_dotenv
load_dotenv()

from ingest import ingest_documents
from retrieval import retrieve
from generate import answer_question
from utils import load_documents

# Example documents
documents = load_documents("data")

# Run once to ingest
if not documents:
    print("No documents found in 'data' folder. Please add some .txt or .pdf files!")
else:
    ingest_documents(documents)

# Query loop
while True:
    query = input("You: ")
    if query.lower() in {"exit", "quit"}:
        break

    chunks = retrieve(query)
    answer = answer_question(chunks, query)
    print("AI:", answer)
