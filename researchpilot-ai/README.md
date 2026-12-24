# ResearchPilot AI

**An Intelligent Agentic Research Intelligence Platform**  
BMS 5-Hour NeoForge Hackathon — Case Study 3: *Research Paper Assistant That Decides Where to Look*

ResearchPilot AI is an intelligent research assistant that uses **Agentic RAG** to retrieve, analyse, compare, and discover academic research papers. Instead of relying on a single static retrieval step, it decides whether to search the local Qdrant vector index, read a specific section from a parsed paper, or discover newer work through the live arXiv API—then evaluates retrieved evidence, rewrites weak queries once, enforces strict execution guardrails, and returns citation-grounded answers with full execution traces.

---

## Key Features

- **Adaptive Agentic RAG (LangGraph):** Classifies each question, dynamically selects tools with explicit rationale, grades evidence quality, rewrites weak queries at most once, and hard-caps tool calls at **5**.
- **Plain RAG Baseline:** Single-step vector retrieval and synthesis using the same Qdrant index and trace storage for apples-to-apples comparison.
- **Three Working Research Tools:**
  - `search_index(query)` — semantic similarity search over locally indexed paper chunks.
  - `read_section(paper_id, section)` — targeted section retrieval backed by Docling-parsed structure and metadata matching (with academic synonym/prefix handling).
  - `search_arxiv(query)` — live external discovery using the official arXiv API with rate limiting and graceful error handling.
- **Structured Abstention & Citation Validation:** Distinguishes supported, partially supported, and insufficient evidence rather than relying on fragile substring matching, and validates citation labels against actually retrieved sources.
- **Persistent Execution Traces:** Logs intent, tool decisions, retrieval results, query rewrites, latency, token usage, and final answers to SQLite (`data/traces.db`).
- **Swiss-Modernist Research Workspace:** Interactive React interface featuring live execution timelines, evidence/citation panels, a Docling-parsed paper library, an interactive network visualisation of corpus metadata, arXiv search, and a read-only evaluation dashboard.
- **Reproducible Evaluation Pipeline:** 30-question benchmark across single-fact (`SF01–SF10`), cross-paper comparison (`CP01–CP10`), and new-paper discovery (`DV01–DV10`) categories.

---

## Technology Stack

Every component below reflects actual code implemented in this repository:

| Technology | How It Is Used in ResearchPilot AI |
| :--- | :--- |
| **LangChain** | Structures the document-processing and retrieval pipeline (`RecursiveCharacterTextSplitter`, `Document` metadata, `QdrantVectorStore`, retriever/prompt pipelines) and integrates with the Gemini embedding and chat models. |
| **Qdrant** | Persistent vector database (`QDRANT_MODE=local` on disk with no Docker required; configurable for `server` or `cloud`). Stores chunk embeddings using **cosine similarity** (`Distance.COSINE`, `3072`-dim vectors) with metadata including `paper_id`, `paper_title`, `section_name`, `page_number`, `chunk_id`, and `source` (plus `arxiv_id`, `arxiv_url`, `authors`, `year`, `section_order`, and `chunk_index`). |
| **Docling** | Extracts structured content from academic research paper PDFs, preserving section headings, multi-column reading order, tables, and page numbers. Parsed outputs are cached under `data/parsed_sections/`. |
| **LangGraph** | Orchestrates the Agentic RAG workflow with explicit graph state, conditional routing, dynamic tool selection, evidence grading, and strict guardrails (maximum **5 tool calls** and **1 query rewrite** per question). |
| **FastAPI** | Serves the backend REST API for research queries, paper browsing/sections, ingestion, local search, arXiv discovery, execution traces, health checks, and saved evaluation summaries. |
| **Google Gemini** | Generates chunk/query embeddings (`models/gemini-embedding-001`) and powers LLM routing, evidence grading, query rewriting, and answer synthesis (configurable via `GEMINI_MODEL`, defaulting to `gemini-3.5-flash-lite` in `.env.example`). |
| **React, Vite, Tailwind CSS & Framer Motion** | Power the interactive frontend (`frontend/`), including the Swiss-modernist "Research Engine" landing experience, the research control room workspace, animated pipeline state, citation panels, paper library, and evaluation view. |

---

## System Architecture

```mermaid
flowchart LR
    A[Research Paper PDFs<br/>30 arXiv Papers] --> B[Docling Processing<br/>Sections, Tables & Pages]
    B --> C[LangChain Chunking<br/>4,006 Section-Aware Chunks]
    C --> D[Gemini Embeddings<br/>models/gemini-embedding-001]
    D --> E[(Qdrant Vector Database<br/>Cosine Similarity, Persistent)]

    E --> F[Plain RAG Baseline]
    E --> G[LangGraph Agent<br/>Max 5 Calls / Max 1 Rewrite]

    G <--> T1[search_index<br/>Local Qdrant Search]
    G <--> T2[read_section<br/>Paper & Section Retrieval]
    G <--> T3[search_arxiv<br/>Live arXiv API Discovery]

    F --> H[FastAPI Backend<br/>+ SQLite Traces]
    G --> H
    H --> I[React + Vite Frontend<br/>Tailwind CSS & Framer Motion]
```

---

## How It Works

### Workflow
1. A natural-language question enters via `POST /api/query` (`mode: "agentic_rag"` or `"plain_rag"`).
2. **Plain RAG** performs a single LangChain semantic retrieval over Qdrant and generates one cited answer with structured abstention detection.
3. **Agentic RAG (LangGraph)**:
   - Classifies the question and plans the next tool call using a compact catalog summary of indexed papers.
   - Executes `search_index`, `read_section`, or `search_arxiv`.
   - Evaluates whether the retrieved evidence is sufficient.
   - Rewrites the query **at most once** if evidence is weak and retries within the **5-tool-call** budget.
   - Synthesizes a citation-grounded response (`[S1]` local evidence / `[A1]` arXiv results), validates citations against retrieved sources, resolves evidence sufficiency (`supported`, `partial`, `insufficient`), and records the trace in SQLite.

### API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service status, Gemini config flag, Qdrant collection stats, corpus counts, and guardrail settings |
| `POST` | `/api/query` | Run `agentic_rag` or `plain_rag` on a research question |
| `POST` | `/api/query/baseline` | Run the Plain RAG baseline directly |
| `GET` | `/api/papers` | List all papers from `data/paper_manifest.json` |
| `GET` | `/api/papers/{paper_id}` | Paper metadata and Docling-parsed section index |
| `GET` | `/api/papers/{paper_id}/section?name=...` | Retrieve extracted content for a specific paper section |
| `POST` | `/api/papers/ingest` | Download (optional `arxiv_ids`), parse, chunk, and index papers |
| `GET` | `/api/search?q=...&k=5` | Run direct semantic search against Qdrant |
| `GET` | `/api/discover?q=...&max_results=5` | Search new papers live via the arXiv API |
| `GET` | `/api/traces` | List recent SQLite execution traces |
| `GET` | `/api/traces/{trace_id}` | Fetch a single execution trace by ID |
| `GET` | `/api/evaluation` | Read-only endpoint returning saved V1 and V2 evaluation summaries |

---

## Project Structure

```text
researchpilot-ai/
├── .env.example                 # Template for environment variables (no real keys)
├── README.md
├── backend/
│   ├── app/
│   │   ├── agent/               # LangGraph state, prompts, nodes, and compiled graph
│   │   ├── api/                 # FastAPI routers (query, papers, discover/traces/eval)
│   │   ├── ingestion/           # arXiv downloader, Docling parser, LangChain chunker, indexer
│   │   ├── llm/                 # Google Gemini chat & embedding wrappers
│   │   ├── rag/                 # Plain RAG baseline with structured abstention
│   │   ├── schemas/             # Pydantic models for chat, papers, and traces
│   │   ├── services/            # SQLite trace persistence
│   │   ├── tools/               # search_index, read_section, search_arxiv
│   │   └── vectorstore/         # Qdrant client singleton and LangChain retriever helpers
│   ├── scripts/run_eval.py      # Reproducible 30-question benchmark runner
│   ├── tests/                   # Backend pytest suite (13 unit tests)
│   ├── pyproject.toml
│   └── requirements.txt
├── data/
│   ├── evaluation/              # 30 questions, V1 results/report, V2 partial results/report
│   ├── paper_manifest.json      # Verified arXiv metadata for all 30 papers
│   └── parsed_sections/         # 30 Docling-extracted JSON files (996 sections)
└── frontend/
    ├── src/api/                 # Backend API client
    ├── src/components/          # Landing page, research workspace, network, timeline, eval UI
    ├── src/types/               # TypeScript interfaces
    └── package.json
```

---

## Installation and Setup

### Prerequisites
- **Python 3.12+** (tested on Python 3.13.7 on Windows)
- **Node.js 18+** and `npm`
- A **Google Gemini API key** (for embeddings and LLM calls)

### 1. Clone and Navigate to the Project
```powershell
git clone https://github.com/Kathyayini26/neoforge-hackathon.git
cd neoforge-hackathon
git checkout researchpilot-ai
cd researchpilot-ai
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and add your API key (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Environment variables defined in `.env.example`:

| Variable | Default in `.env.example` | Description |
| :--- | :--- | :--- |
| `GOOGLE_API_KEY` | `your_google_gemini_api_key_here` | Google Gemini API key (required for embeddings, routing, and generation) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini chat model used for Plain RAG and LangGraph nodes |
| `GEMINI_EMBEDDING_MODEL` | `models/gemini-embedding-001` | Embedding model used via LangChain |
| `QDRANT_MODE` | `local` | Storage mode: `local` (persistent disk, no Docker), `server`, or `cloud` |
| `QDRANT_PATH` | `./qdrant_storage` | Local persistent Qdrant storage directory (gitignored) |
| `QDRANT_URL` | *(empty)* | Required when `QDRANT_MODE` is `server` or `cloud` |
| `QDRANT_API_KEY` | *(empty)* | Required when `QDRANT_MODE=cloud` |
| `QDRANT_COLLECTION` | `research_papers` | Qdrant collection name |
| `MAX_TOOL_CALLS` | `5` | Hard cap on agent tool calls per question |
| `MAX_QUERY_REWRITES` | `1` | Hard cap on query rewrites per question |
| `RETRIEVAL_TOP_K` | `5` | Default top-k chunks retrieved per search |
| `SECTION_MAX_CHARS` | `12000` | Maximum characters returned by `read_section` |
| `ARXIV_USER_AGENT` | `ResearchPilotAI/1.0 (...)` | User-Agent sent to the arXiv API |
| `ARXIV_REQUEST_DELAY_SECONDS` | `3.0` | Delay between arXiv API requests |
| `ARXIV_TIMEOUT_SECONDS` | `15.0` | HTTP timeout for arXiv API requests |
| `DATA_DIR` | `./data` | Data directory path (relative to `researchpilot-ai/`) |
| `TRACE_DB_PATH` | `./data/traces.db` | SQLite trace database path (gitignored) |
| `BACKEND_HOST` | `0.0.0.0` | Backend bind host |
| `BACKEND_PORT` | `8000` | Backend port |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |

### 3. Install Backend Dependencies
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Index Papers into Local Qdrant
Because `qdrant_storage/` and raw PDFs are excluded from Git, run the indexer locally before querying:

- Parse and chunk only (no Gemini key required; reuses cached `data/parsed_sections/*.json`):
  ```powershell
  .\.venv\Scripts\python.exe -m app.ingestion.indexer --parse-only
  ```
- Generate Gemini embeddings, populate persistent local Qdrant, and verify retrieval:
  ```powershell
  .\.venv\Scripts\python.exe -m app.ingestion.indexer --verify-query "How does MemGPT manage long-term memory?"
  ```

### 5. Install Frontend Dependencies
```powershell
cd ..\frontend
npm install
```

---

## Running Backend and Frontend

### Start the FastAPI Backend
```powershell
cd researchpilot-ai\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
Health check: `http://localhost:8000/api/health`

### Start the React Frontend
In a second terminal:
```powershell
cd researchpilot-ai\frontend
npm run dev
```
Open: `http://localhost:5173`

### Run Backend Tests & Frontend Build
```powershell
# Backend unit tests (13 tests)
cd researchpilot-ai\backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & production build
cd ..\frontend
npm run build
```

Latest verified checks:
- **Backend (`pytest`):** 13 passed
- **Frontend (`tsc && vite build`):** Production build succeeded

---

## Dataset and Evaluation

### Verified Corpus Statistics
Theme: *Agentic Retrieval-Augmented Generation, LLM Agents, Retrieval Evaluation, and Memory Systems*

- **30** genuine arXiv research papers (`data/paper_manifest.json`)
- **996** extracted sections (`data/parsed_sections/*.json`, parsed with Docling)
- **4,006** indexed chunks (LangChain `RecursiveCharacterTextSplitter`, `chunk_size=1000`, `chunk_overlap=150`)
- **4,006** persistent Qdrant vectors (`models/gemini-embedding-001`, `3072`-dim, `Cosine` distance)

### Benchmark Methodology
Saved under `data/evaluation/`, the benchmark contains **30 questions**:
- **10** single-fact questions (`SF01–SF10`)
- **10** cross-paper comparison questions (`CP01–CP10`)
- **10** new-paper discovery questions (`DV01–DV10`)

> **Transparency note:** Latency, token usage, paper recall, tool selection suitability, abstention flags, citation-label validity, and guardrail compliance are deterministically measured. Rubric scores (`0–8`) are LLM-assisted provisional estimates (`gemini-3.5-flash-lite`) stored with rationales for human review — not objective ground truth. Cost estimates use approximate reference pricing (`$0.30/1M` input, `$2.50/1M` output).

### V1 Benchmark (Complete: 30/30 per Mode)
Source: [`data/evaluation/evaluation_report.md`](data/evaluation/evaluation_report.md)

| Metric | Plain RAG Baseline | Agentic RAG (LangGraph) |
| :--- | :---: | :---: |
| Completed / Total | 30 / 30 | 30 / 30 |
| Avg / Median Latency | 3.02s / 2.62s | 17.58s / 13.22s |
| Avg Total Tokens (In / Out) | 1,611 (1,454 / 157) | 20,888 (19,931 / 957) |
| Total Est. Cost (USD) | $0.02485 | $0.25116 |
| Avg Tool Calls | 1.00 | 2.00 |
| Total Query Rewrites | 0 | 14 |
| Expected Paper Recall (SF+CP) | 80.0% | 100.0% |
| Tool Selection Suitability | n/a | 100.0% |
| Abstention Behaviour Accuracy | 86.7% | 86.7% |
| Valid Citation Labels (0 fabricated) | 100.0% | 90.0% |
| Guardrails Respected (≤5 calls, ≤1 rewrite) | 100.0% | 100.0% |
| Provisional LLM Rubric (0–8) | 6.00 (75.0%) | 7.93 (99.17%) |

### V2 Reliability Improvements & Partial Benchmark
After V1, three targeted reliability fixes were implemented and covered by unit tests (`tests/test_agent_v2_reliability.py`):
1. **Citation Validation:** Dynamic allowed-label whitelist and sanitization to prevent invalid `[A#]` label leaks observed in V1 (`CP02`, `CP05`, `CP06`).
2. **Evidence Sufficiency:** Structured sufficiency classification (`supported`, `partial`, `insufficient`) replacing fragile heuristics.
3. **Compact Planner Catalog:** Reduced planner prompt overhead by omitting full section lists unless targeted, while preserving tool-selection guardrails.

Source: [`data/evaluation/evaluation_v2_report.md`](data/evaluation/evaluation_v2_report.md)

| Metric | Plain RAG V2 (Complete) | Agentic RAG V2 (**Partial: 6/30**) |
| :--- | :---: | :---: |
| Completed / Total | **30 / 30** | **6 / 30** (`SF01–SF06` only) |
| Avg / Median Latency | 3.47s / 2.75s | 19.66s / 18.71s |
| Avg Total Tokens (In / Out) | 1,610 (1,454 / 156) | 10,887 (10,115 / 772) |
| Total Est. Cost (USD) | $0.02480 | $0.02979 |
| Avg Tool Calls | 1.00 | 3.00 |
| Total Query Rewrites | 0 | 4 |
| Expected Paper Recall (SF+CP / SF01–SF06) | 80.0% | 100.0% |
| Tool Selection Suitability | n/a | 100.0% |
| Abstention Behaviour Accuracy | 90.0% | 100.0% |
| Valid Citation Labels (0 fabricated) | 100.0% | 100.0% |
| Guardrails Respected (≤5 calls, ≤1 rewrite) | 100.0% | 100.0% |
| Provisional LLM Rubric (0–8) | 5.97 (74.58%) | 8.00 (100.0%) |

> **Important:** **V2 is NOT a complete benchmark.** Plain RAG V2 completed all 30/30 questions, but Agentic RAG V2 stopped at **6/30 (`SF01–SF06`)** after hitting the Gemini free-tier daily quota (`500 requests/day` on `gemini-3.5-flash-lite`). `SF07–SF10`, `CP01–CP10`, and `DV01–DV10` have not yet been executed in V2, so V1 and V2 Agentic averages are not directly apples-to-apples across all 30 questions.

---

## Project Limitations

- **Partial V2 Agentic Benchmark:** Only `SF01–SF06` (6/30) completed under the Gemini free-tier daily request cap; full V2 verification of `CP02`, `CP05`, `CP06`, and `DV01–DV10` remains pending quota reset (though covered by unit tests).
- **Gemini Free-Tier Rate Limits:** Both indexing (4,006 embedding chunks) and multi-step agentic queries can hit per-minute or per-day Free Tier quotas depending on the configured model and API key.
- **Local Qdrant Single-Process Lock:** In `QDRANT_MODE=local`, only one process can open `qdrant_storage/` at a time. Switch to `server` or `cloud` mode for concurrent multi-process access.
- **Provisional Rubric Scoring:** Automated rubric scores (`0–8`) are LLM-assisted estimates intended to aid human review, not definitive grading.
- **Complex PDF Layouts:** Occasional overlapping visual elements in multi-column academic PDFs can cause minor Docling table/text merging.
- **Not Indexed in Git:** Raw PDFs (`data/papers/*.pdf`), local vector storage (`qdrant_storage/`), and SQLite traces (`data/traces.db`) are intentionally excluded via `.gitignore`; users generate or supply them locally using the setup steps above.

---

## Team

1. Ananthasai L 
2. Kandula Jahnavi
3. Kathyayini Prabhu
4. Niveditha H G
5. P Sai Nieojitha
