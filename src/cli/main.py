import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import structlog
from structlog.typing import EventDict

from src.config import settings
from src.clients.azure_search import azure_search_client
from src.clients.gemini_client import get_embedding, generate_answer, count_tokens
from src.pipeline.chunking import chunk_document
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


def cmd_ingest(args):
    folder = Path(args.folder or "data")
    if not folder.exists():
        logger.error("folder_not_found", path=str(folder))
        return 1
    
    logger.info("starting_ingestion", folder=str(folder))
    
    # Force recreate index if requested
    if getattr(args, 'recreate_index', False):
        azure_search_client.delete_index()
    
    azure_search_client.create_index_if_not_exists()
    
    docs = list(folder.glob("*.txt")) + list(folder.glob("*.pdf")) + list(folder.glob("*.docx"))
    if not docs:
        logger.warning("no_documents_found", folder=str(folder))
        return 0
    
    ingest_documents(str(folder))
    logger.info("ingestion_complete")
    return 0


def cmd_query(args):
    query = args.query
    if not query:
        logger.error("empty_query")
        return 1
    
    logger.info("query_received", query=query[:50])
    
    import time
    start = time.perf_counter()
    
    chunks = retrieve(query, top_k=args.top_k)
    
    elapsed = time.perf_counter() - start
    
    if not chunks:
        print("No results found.")
        return 0
    
    context = "\n\n".join(chunks)
    
    prompt = f"""You are a helpful assistant.
Answer the question using ONLY the context below.
If the answer is not present, say you do not know.

Context:
{context}

Question:
{query}
"""
    
    token_count = count_tokens(prompt)
    answer = generate_answer(prompt)
    
    print(f"\nAI: {answer}\n")
    print(f"[Retrieved {len(chunks)} chunks in {elapsed:.2f}s | {token_count} tokens]\n")
    
    if args.feedback:
        rating = input("Was this helpful? (y/n): ").strip().lower()
        save_feedback(
            query=query,
            answer=answer,
            rating=5 if rating == "y" else 1
        )
        print("Thank you for your feedback!")
    
    return 0


def cmd_reindex(args):
    folder = Path(args.folder or "data")
    logger.info("reindexing", folder=str(folder))
    
    azure_search_client.create_index_if_not_exists()
    ingest_documents(str(folder), force_reindex=True)
    
    logger.info("reindex_complete")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="rag", description="Production RAG CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    ingest_parser = subparsers.add_parser("ingest", help="Ingest documents")
    ingest_parser.add_argument("-f", "--folder", help="Documents folder")
    ingest_parser.add_argument("--recreate-index", action="store_true", help="Delete and recreate the index")
    ingest_parser.set_defaults(func=cmd_ingest)
    
    query_parser = subparsers.add_parser("query", help="Query the RAG system")
    query_parser.add_argument("query", help="Your question")
    query_parser.add_argument("-k", "--top-k", type=int, default=5, help="Number of chunks to retrieve")
    query_parser.add_argument("--feedback", action="store_true", help="Ask for feedback")
    query_parser.set_defaults(func=cmd_query)
    
    reindex_parser = subparsers.add_parser("reindex", help="Reindex all documents")
    reindex_parser.add_argument("-f", "--folder", help="Documents folder")
    reindex_parser.set_defaults(func=cmd_reindex)
    
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
