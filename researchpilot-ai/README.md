# ResearchPilot AI

**An Intelligent Agentic Research Intelligence Platform**  
BMS 5-Hour NeoForge Hackathon — Case Study 3: *Research Paper Assistant That Decides Where to Look*

---

## Architecture

ResearchPilot AI uses genuine **Docling**, **LangChain**, **Qdrant**, **LangGraph**, **FastAPI**, **Google Gemini**, and **React + Vite + Tailwind CSS + Framer Motion**:

1. **Docling PDF Ingestion** (`backend/app/ingestion/docling_parser.py`) — extracts structured headings, multi-column reading order, tables (Markdown), and page numbers from genuine arXiv PDFs, cached as JSON under `data/parsed_sections/`.
2. **LangChain Section-Aware Chunking & Embeddings** (`chunker.py`, `llm/gemini.py`) — splits within section boundaries preserving `paper_id`, `paper_title`, `section_name`, `page_number`, `source`, and `chunk_id`.
3. **Qdrant Persistent Vector Database** (`backend/app/vectorstore/`) — runs locally on disk (`QDRANT_MODE=local`, no Docker required) and switches cleanly to `server` or `cloud` via `.env`.
4. **Plain RAG Baseline** (`backend/app/rag/plain_rag.py`) — single retrieval via LangChain + single Gemini response, traced identically for apples-to-apples comparison.
5. **Three Mandatory Agent Tools** (`backend/app/tools/`):
   - `search_index(query)` — semantic retrieval over Qdrant via LangChain `QdrantVectorStore`.
   - `read_section(paper_id, section)` — full section extraction backed by Docling structure and Qdrant metadata filtering.
   - `search_arxiv(query)` — live discovery via the official arXiv Atom API with polite rate limiting and graceful error handling.
6. **LangGraph Orchestrator** (`backend/app/agent/`) — classifies intent, dynamically chooses tools with explicit rationale, grades retrieved evidence, rewrites weak queries **at most once**, hard-caps tool calls at **5**, synthesizes cited answers (`[S1]`, `[A1]`), and saves full traces to SQLite (`data/traces.db`).
7. **React Research Workspace** (`frontend/`) — displays real backend responses, actual LangGraph execution timelines, retrieved evidence & citations, Docling-parsed paper sections, live arXiv discovery, and trace history.

---

## Starter Corpus (5 Genuine arXiv Papers)

Metadata fetched live from the official arXiv API (`data/paper_manifest.json`):
- `arxiv_2210_03629` — *ReAct: Synergizing Reasoning and Acting in Language Models* (2022)
- `arxiv_2303_11366` — *Reflexion: Language Agents with Verbal Reinforcement Learning* (2023)
- `arxiv_2310_08560` — *MemGPT: Towards LLMs as Operating Systems* (2023)
- `arxiv_2310_11511` — *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection* (2023)
- `arxiv_2401_15884` — *Corrective Retrieval Augmented Generation* (2024)

---

## Setup & Run

### 1. Configure Environment
```powershell
cd C:\Users\Kathyayini\neoforge-hackathon\researchpilot-ai
Copy-Item .env.example .env
# Edit .env and set GOOGLE_API_KEY=<your_key>
```

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Ingest Papers into Qdrant
Parse & chunk only (no Gemini key required):
```powershell
.\.venv\Scripts\python.exe -m app.ingestion.indexer --parse-only
```
Full ingestion (embeddings + Qdrant local storage + live verification query):
```powershell
.\.venv\Scripts\python.exe -m app.ingestion.indexer --verify-query "How does MemGPT manage long-term memory?"
```

### 4. Start FastAPI Backend
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 5. Start React Frontend
```powershell
cd ..\frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 6. Run Tests
```powershell
cd ..\backend
.\.venv\Scripts\python.exe -m pytest -v
```
