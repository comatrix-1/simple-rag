# Production Implementation Plan

## Prerequisites

- Azure AI Search resource (free tier: 50MB storage)
- Azure OpenAI OR Google Gemini API key

---

## Phase 1: Foundation (Days 1-2)

### 1.1 Project Structure

```
simple-rag/
├── src/
│   ├── config.py              # Pydantic settings
│   ├── exceptions.py           # Custom exceptions
│   ├── clients/
│   │   ├── azure_search.py     # Azure AI Search client
│   │   └── gemini_client.py    # Gemini/LLM client
│   ├── pipeline/
│   │   ├── chunking.py         # Text splitting
│   │   ├── ingestion.py        # Document processing
│   │   └── retrieval.py       # Query handling
│   ├── evaluation/
│   │   └── evaluator.py        # smallevals integration
│   ├── monitoring/
│   │   ├── metrics.py          # Latency, tokens
│   │   └── feedback.py         # SQLite feedback
│   └── cli/
│       └── main.py             # Argparse CLI
├── config/
│   └── prompts.yaml            # Versioned prompts
├── tests/
├── data/                       # Source documents
├── eval/                       # Evaluation results
└── .env
```

### 1.2 Dependencies

```bash
pip install pydantic-settings azure-search-documents python-docx \
    langchain-text-splitters smallevals structlog \
    sentence-transformers sqlite-utils
```

### 1.3 Config (`src/config.py`)

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Azure AI Search
    azure_search_endpoint: str
    azure_search_key: str
    azure_search_index: str = "rag-index"
    
    # Embeddings
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536
    
    # Chunking
    chunk_size: int = 1024
    chunk_overlap: int = 100
    
    # LLM
    gemini_api_key: str
    
    class Config:
        env_file = ".env"
```

### 1.4 Azure AI Search Client

- Replace Pinecone with `azure-search-documents` library
- Use `SearchClient` for queries, `SearchIndexClient` for index management
- Enable hybrid search: `search_mode="any"` with vector queries

---

## Phase 2: Data Pipeline (Days 3-4)

### 2.1 Text Chunking

- Use `langchain-text-splitters` with `RecursiveCharacterTextSplitter`
- Preserve semantic boundaries: split on `\n\n`, `\n`, `.`, ` `
- Add metadata per chunk: `source_file`, `chunk_index`, `file_hash`, `last_modified`

### 2.2 Document Freshness

```python
def compute_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()

# On ingest: check if hash changed
# If unchanged: skip
# If changed: delete old chunks, insert new
```

### 2.3 DOCX Support

- Add `python-docx` to parse .docx files
- Extract text paragraph-by-paragraph for better chunking

---

## Phase 3: Retrieval (Day 5)

### 3.1 Hybrid Search

```python
# Azure AI Search supports hybrid in one query
results = client.search(
    search_text=query,           # Keyword search
    vector=query_embedding,       # Vector search
    top_k=10,
    include_total_count=True,
    query_type="semantic",       # Enable semantic ranking
    semantic_configuration_name="default"
)
```

### 3.2 Reranking

- Azure's semantic ranking is built-in
- Optional: Add `azure-ai-rerank` for more control

---

## Phase 4: Evaluation (Days 6-7)

### 4.1 smallevals Setup

```bash
pip install smallevals
```

### 4.2 Generate Test Q&A

```bash
smallevals generate_qa --docs-dir ./data --num-questions 50
# Outputs: eval/qa_pairs.json
```

### 4.3 Run Evaluation

```python
from smallevals import evaluate_retrievals, SmallEvalsVDBConnection

vdb = SmallEvalsVDBConnection(
    connection=azure_search_client,
    collection="rag-index",
    embedding=embedding_model
)

results = evaluate_retrievals(connection=vdb, top_k=10, n_chunks=50)
# Metrics: Recall@K, MRR, NDCG
```

### 4.4 Evaluation Results

- Store in `eval/results/YYYY-MM-DD.json`
- Compare over time to detect drift

---

## Phase 5: Monitoring (Days 8-10)

### 5.1 Metrics Tracking

```python
import time
from functools import wraps

def track_latency(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        log.info("latency", function=func.__name__, seconds=elapsed)
        return result
    return wrapper
```

### 5.2 Token Counting

```python
# Gemini
prompt_tokens = client.models.count_tokens(model="gemini-2.0-flash", contents=prompt)
total_tokens += prompt_tokens.total_tokens
```

### 5.3 User Feedback (SQLite)

```sql
CREATE TABLE feedback (
    id INTEGER PRIMARY KEY,
    query TEXT,
    answer TEXT,
    rating INTEGER,  -- 1=thumbs down, 5=thumbs up
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 5.4 CLI Feedback Prompt

```
You: What is X?
AI: Answer...

Was this helpful? (y/n): n
Thank you for your feedback!
```

### 5.5 Weekly Evaluation

- Run smallevals every week
- Alert if Recall@K drops >10% from baseline

---

## Phase 6: Prompt Management (Day 11)

### 6.1 Prompt Versioning

```yaml
# config/prompts.yaml
prompts:
  v1:
    date: "2025-01-01"
    model: "gemini-2.0-flash"
    template: |
      You are a helpful assistant...
  v2:
    date: "2025-03-01"
    model: "gemini-2.5-flash"  
    template: |
      You are a precise assistant...
```

### 6.2 CLI Integration

```bash
python -m cli.main query --prompt-version v2 "What is X?"
```

---

## Phase 7: Access Control (Day 12)

### 7.1 Document-Level Permissions

```python
# Metadata stored per chunk
chunk_metadata = {
    "source_file": "document.pdf",
    "access_groups": ["team-a", "hr"],  # Configurable
    "created_at": "2025-01-01",
    "file_hash": "abc123"
}
```

### 7.2 Query-Time Filtering

```python
def retrieve(query: str, user_groups: list[str]) -> list[str]:
    # Add filter to Azure AI Search query
    filter_expr = " or ".join([f"access_groups/any(g:g eq '{group}')" for group in user_groups])
    
    results = client.search(
        vector=embedding,
        filter=filter_expr,
        top_k=10
    )
```

---

## Summary of Changes

| Item | Current | Production |
|------|---------|-------------|
| Vector DB | Pinecone | Azure AI Search (free tier) |
| Chunking | Whole-doc | Overlapping chunks (1024 chars, 100 overlap) |
| Document types | txt, pdf | + docx |
| Freshness | None | Hash-based deduplication |
| Retrieval | Vector-only | Hybrid + semantic ranking |
| Evaluation | None | smallevals (local, free) |
| Monitoring | None | Latency, tokens, feedback |
| Prompts | Hardcoded | YAML versioned |
| Access control | None | Metadata-based filtering |

---

## Technology Stack

| Component | Tool | Notes |
|-----------|------|-------|
| Vector DB | Azure AI Search | Free tier up to 50MB |
| Embeddings | text-embedding-3-small | Or Gemini |
| Evaluation | smallevals | Local 0.6B model, no API costs |
| Config | pydantic-settings | Environment-based |
| Logging | structlog | Structured logging |
| Feedback | SQLite | Local storage |
| CLI | argparse | Subcommands: ingest, query, eval |
