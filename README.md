# Simple RAG Chatbot with Gemini & Pinecone

A lightweight Retrieval-Augmented Generation (RAG) pipeline using **Google Gemini embeddings** and **Pinecone** for vector search.  
Supports ingesting text and PDF documents from a `data/` folder and answering queries based on your documents.

---

## Features

- Ingest `.txt` and `.pdf` files from `data/`
- Generate embeddings using **Google Gemini** (free tier)
- Store embeddings in **Pinecone vector database**
- Retrieve relevant chunks for queries
- Answer questions using **Gemini chat model**
- CLI interface for interactive Q&A

---

## Requirements

- Python 3.10+
- Pip packages:
  - `google-genai`
  - `pinecone-client` (`pinecone` latest SDK)
  - `python-dotenv`
  - `PyPDF2`

---

## Installation

1. Clone the repo:
```bash
git clone https://github.com/yourusername/simple-rag.git
cd simple-rag
```

2. Create and activate a virtual environment:

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the project root:
```env
GOOGLE_API_KEY=your_gemini_api_key
PINECONE_API_KEY=your_pinecone_api_key
```

---

## Usage

1. Place your `.txt` or `.pdf` files into the `data/` folder.
2. Run the chatbot:
```bash
python main.py
```

3. Ask questions in the CLI.
Type `exit` or `quit` to stop.

Example:
```bash
You: What is Pinecone used for?
AI: Pinecone is a vector database designed for similarity search.
```

### CLI Usage

#### Ingest documents
python -m src.cli.main ingest -f data

#### Query
python -m src.cli.main query "What is X?" -k 5 --feedback      

#### Reindex
python -m src.cli.main reindex -f data

---

## Web API Usage

### Start the web server
```bash
uv run fastapi dev src/api/main.py
# or
python -m src.api.main
```

The API will be available at `http://localhost:8000`

### Web Interface
Visit `http://localhost:8000/web` for a simple web UI with:
- Query interface
- File upload
- Index management

### API Endpoints

#### Query Documents
```bash
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is X?", "top_k": 5}'
```

#### Upload Document
```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@document.pdf"
```

#### Ingest All Documents
```bash
curl -X POST "http://localhost:8000/ingest"
```

#### Reindex Documents
```bash
curl -X POST "http://localhost:8000/reindex"
```

### API Documentation
- Interactive docs: `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

---

## Project Structure
```graphql
simple-rag/
│
├─ data/                 # Your text/PDF documents
├─ main.py               # Entry point
├─ ingest.py             # Ingest documents and create embeddings
├─ retrieval.py          # Query Pinecone for relevant chunks
├─ generate.py           # Generate answers using Gemini
├─ utils.py              # Load documents from folder
├─ vector_store.py       # Pinecone index setup
├─ gemini_client.py      # Gemini embeddings client
├─ requirements.txt
├─ .env                  # API keys
```

---

## Notes

- Re-running main.py does not create duplicates if you use stable document IDs.
- Free tier of Gemini embeddings may have usage limits — watch quotas for large datasets.
- Long PDFs should be split into smaller chunks for better retrieval.

---

## License
MIT License