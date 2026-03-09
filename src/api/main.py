from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from pathlib import Path
import tempfile
import shutil
import sys
import os
from typing import Optional

sys.path.append(str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import structlog
from src.config import settings
from src.clients.azure_search import azure_search_client
from src.clients.gemini_client import get_embedding, generate_answer, count_tokens
from src.pipeline.ingestion import ingest_documents
from src.pipeline.retrieval import retrieve
from src.monitoring.feedback import save_feedback

structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer()
    ]
)
logger = structlog.get_logger()

app = FastAPI(title="Simple RAG API", version="1.0.0")

# Pydantic models
class QueryRequest(BaseModel):
    query: str
    top_k: int = 5

class QueryResponse(BaseModel):
    answer: str
    chunks_retrieved: int
    retrieval_time: float
    token_count: int

class IngestResponse(BaseModel):
    message: str
    documents_processed: int

# API Routes
@app.get("/")
async def root():
    return {"message": "Simple RAG API is running"}

@app.post("/ingest", response_model=IngestResponse)
async def ingest_documents_endpoint(recreate_index: bool = False):
    """Ingest documents from the data folder"""
    try:
        data_folder = Path("data")
        if not data_folder.exists():
            raise HTTPException(status_code=404, detail="Data folder not found")
        
        logger.info("starting_ingestion", folder=str(data_folder))
        
        # Force recreate index if requested
        if recreate_index:
            azure_search_client.delete_index()
        
        azure_search_client.create_index_if_not_exists()
        
        docs = list(data_folder.glob("*.txt")) + list(data_folder.glob("*.pdf")) + list(data_folder.glob("*.docx"))
        if not docs:
            return IngestResponse(message="No documents found in data folder", documents_processed=0)
        
        ingest_documents(str(data_folder))
        logger.info("ingestion_complete")
        
        return IngestResponse(
            message=f"Successfully ingested {len(docs)} documents",
            documents_processed=len(docs)
        )
    except Exception as e:
        logger.error("ingestion_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload", response_model=IngestResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload and ingest a single document"""
    try:
        # Create data folder if it doesn't exist
        data_folder = Path("data")
        data_folder.mkdir(exist_ok=True)
        
        # Save uploaded file
        file_path = data_folder / file.filename
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        logger.info("file_uploaded", filename=file.filename)
        
        # Ingest the uploaded file
        azure_search_client.create_index_if_not_exists()
        
        # Create temporary folder with just this file for ingestion
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_file = Path(temp_dir) / file.filename
            shutil.copy2(file_path, temp_file)
            ingest_documents(temp_dir)
        
        logger.info("upload_ingestion_complete", filename=file.filename)
        
        return IngestResponse(
            message=f"Successfully uploaded and ingested {file.filename}",
            documents_processed=1
        )
    except Exception as e:
        logger.error("upload_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query", response_model=QueryResponse)
async def query_endpoint(request: QueryRequest):
    """Query the RAG system"""
    try:
        if not request.query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")
        
        logger.info("query_received", query=request.query[:50])
        
        import time
        start = time.perf_counter()
        
        chunks = retrieve(request.query, top_k=request.top_k)
        
        elapsed = time.perf_counter() - start
        
        if not chunks:
            return QueryResponse(
                answer="No relevant information found in the documents.",
                chunks_retrieved=0,
                retrieval_time=elapsed,
                token_count=0
            )
        
        context = "\n\n".join(chunks)
        
        prompt = f"""You are a helpful assistant.
Answer the question using ONLY the context below.
If the answer is not present, say you do not know.

Context:
{context}

Question:
{request.query}
"""
        
        token_count = count_tokens(prompt)
        answer = generate_answer(prompt)
        
        return QueryResponse(
            answer=answer,
            chunks_retrieved=len(chunks),
            retrieval_time=elapsed,
            token_count=token_count
        )
    except Exception as e:
        logger.error("query_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/reindex", response_model=IngestResponse)
async def reindex_endpoint():
    """Reindex all documents"""
    try:
        data_folder = Path("data")
        if not data_folder.exists():
            raise HTTPException(status_code=404, detail="Data folder not found")
        
        logger.info("reindexing", folder=str(data_folder))
        
        azure_search_client.create_index_if_not_exists()
        ingest_documents(str(data_folder), force_reindex=True)
        
        docs = list(data_folder.glob("*.txt")) + list(data_folder.glob("*.pdf")) + list(data_folder.glob("*.docx"))
        
        logger.info("reindex_complete")
        
        return IngestResponse(
            message=f"Successfully reindexed {len(docs)} documents",
            documents_processed=len(docs)
        )
    except Exception as e:
        logger.error("reindex_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/feedback")
async def feedback_endpoint(query: str = Form(...), answer: str = Form(...), rating: int = Form(...)):
    """Save feedback for a query-answer pair"""
    try:
        save_feedback(query=query, answer=answer, rating=rating)
        return {"message": "Feedback saved successfully"}
    except Exception as e:
        logger.error("feedback_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

# Simple HTML frontend
@app.get("/web", response_class=HTMLResponse)
async def web_interface():
    """Simple web interface for the RAG system"""
    html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>Simple RAG System</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .section { margin: 20px 0; padding: 20px; border: 1px solid #ddd; border-radius: 5px; }
        input, textarea, button { width: 100%; padding: 10px; margin: 5px 0; }
        button { background-color: #007bff; color: white; border: none; cursor: pointer; }
        button:hover { background-color: #0056b3; }
        .response { background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 10px 0; }
        .loading { color: #6c757d; }
    </style>
</head>
<body>
    <h1>Simple RAG System</h1>
    
    <div class="section">
        <h2>Query Documents</h2>
        <textarea id="query" placeholder="Ask a question..." rows="3"></textarea>
        <button onclick="queryDocuments()">Ask</button>
        <div id="query-response"></div>
    </div>
    
    <div class="section">
        <h2>Upload Document</h2>
        <input type="file" id="file" accept=".txt,.pdf,.docx">
        <button onclick="uploadDocument()">Upload</button>
        <div id="upload-response"></div>
    </div>
    
    <div class="section">
        <h2>Manage Index</h2>
        <button onclick="ingestDocuments()">Ingest All Documents</button>
        <button onclick="reindexDocuments()">Reindex All Documents</button>
        <div id="index-response"></div>
    </div>

    <script>
        async function queryDocuments() {
            const query = document.getElementById('query').value;
            const responseDiv = document.getElementById('query-response');
            
            if (!query.trim()) {
                responseDiv.innerHTML = '<div class="response">Please enter a question.</div>';
                return;
            }
            
            responseDiv.innerHTML = '<div class="loading">Processing...</div>';
            
            try {
                const response = await fetch('/query', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ query: query, top_k: 5 })
                });
                
                const result = await response.json();
                responseDiv.innerHTML = `
                    <div class="response">
                        <strong>Answer:</strong> ${result.answer}<br>
                        <small>Retrieved ${result.chunks_retrieved} chunks in ${result.retrieval_time.toFixed(2)}s (${result.token_count} tokens)</small>
                    </div>
                `;
            } catch (error) {
                responseDiv.innerHTML = '<div class="response">Error: ' + error.message + '</div>';
            }
        }
        
        async function uploadDocument() {
            const fileInput = document.getElementById('file');
            const responseDiv = document.getElementById('upload-response');
            
            if (!fileInput.files[0]) {
                responseDiv.innerHTML = '<div class="response">Please select a file.</div>';
                return;
            }
            
            responseDiv.innerHTML = '<div class="loading">Uploading...</div>';
            
            const formData = new FormData();
            formData.append('file', fileInput.files[0]);
            
            try {
                const response = await fetch('/upload', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                responseDiv.innerHTML = `<div class="response">${result.message}</div>`;
            } catch (error) {
                responseDiv.innerHTML = '<div class="response">Error: ' + error.message + '</div>';
            }
        }
        
        async function ingestDocuments() {
            const responseDiv = document.getElementById('index-response');
            responseDiv.innerHTML = '<div class="loading">Ingesting...</div>';
            
            try {
                const response = await fetch('/ingest', { method: 'POST' });
                const result = await response.json();
                responseDiv.innerHTML = `<div class="response">${result.message}</div>`;
            } catch (error) {
                responseDiv.innerHTML = '<div class="response">Error: ' + error.message + '</div>';
            }
        }
        
        async function reindexDocuments() {
            const responseDiv = document.getElementById('index-response');
            responseDiv.innerHTML = '<div class="loading">Reindexing...</div>';
            
            try {
                const response = await fetch('/reindex', { method: 'POST' });
                const result = await response.json();
                responseDiv.innerHTML = `<div class="response">${result.message}</div>`;
            } catch (error) {
                responseDiv.innerHTML = '<div class="response">Error: ' + error.message + '</div>';
            }
        }
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
