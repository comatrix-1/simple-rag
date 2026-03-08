# Production Implementation

See [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) for the detailed production-grade implementation roadmap.

## Codebase navigation with roam

This project uses `roam` for codebase comprehension. Always prefer roam over Glob/Grep/Read exploration.

Before modifying any code:
1. First time in the repo: `roam understand` then `roam tour`
2. Find a symbol: `roam search <pattern>`
3. Before changing a symbol: `roam preflight <name>` (blast radius + tests + fitness)
4. Need files to read: `roam context <name>` (files + line ranges, prioritized)
5. Debugging a failure: `roam diagnose <name>` (root cause ranking)
6. After making changes: `roam diff` (blast radius of uncommitted changes)

Additional commands: `roam health` (0-100 score), `roam impact <name>` (what breaks),
`roam pr-risk` (PR risk score), `roam file <path>` (file skeleton).

Run `roam --help` for all commands. Use `roam --json <cmd>` for structured output.

# Project Architecture

## Project Overview

- **Files:** 10
- **Symbols:** 12
- **Edges:** 16
- **Languages:** python (7), markdown (1)

## Directory Structure

| Directory | Files | Primary Language |
|-----------|-------|------------------|
| `./` | 10 | python |

## Entry Points

- `main.py`

## Key Abstractions

Top symbols by importance (PageRank):

| Symbol | Kind | Location |
|--------|------|----------|
| `ingest_documents def ingest_documents(documents: list[str])` | function | `ingest.py:5` |
| `retrieve def retrieve(query: str, top_k: int = 5) -> lis...` | function | `retrieval.py:4` |
| `get_embedding def get_embedding(text: str) -> list[float]` | function | `gemini_client.py:11` |
| `get_index def get_index()` | function | `vector_store.py:7` |
| `answer_question def answer_question(context_chunks: list[str], ...` | function | `generate.py:7` |
| `load_documents def load_documents(folder_path: str) -> list[str]` | function | `utils.py:4` |

## Architecture

- **Dependency layers:** 3
- **Cycles (SCCs):** 0
- **Layer distribution:** L0: 6 symbols, L1: 4 symbols, L2: 2 symbols

## Testing

- **Test files:** 0
- **Source files:** 10
- **Test-to-source ratio:** 0.00

## Coding Conventions

Follow these conventions when writing code in this project:

- **Functions:** Use `snake_case` (100% of 6 functions)
- **Imports:** Prefer absolute imports (100% are cross-directory)

## Complexity Hotspots

Average function complexity: 7.8 (6 functions analyzed)

Functions with highest complexity (consider refactoring):

| Function | Complexity | Location |
|----------|-----------|----------|
| `load_documents` | 40 | `utils.py:4` |

## Domain Keywords

- **Top domain terms:** documents, embedding, question, retrieve, answer, ingest

## Core Modules

Most-imported modules (everything depends on these):

| Module | Imported By | Symbols Used |
|--------|-------------|--------------|
| `gemini_client.py` | 2 files | 4 |
| `vector_store.py` | 2 files | 4 |
| `generate.py` | 1 files | 2 |
| `ingest.py` | 1 files | 2 |
| `retrieval.py` | 1 files | 2 |
| `utils.py` | 1 files | 2 |