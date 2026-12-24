# ResearchPilot AI — 30-Question Evaluation Benchmark Report

> **Scoring Transparency Note:** Rubric scores (0-8) are LLM-assisted provisional estimates (gemini-3.5-flash-lite) stored with rationales for human review — NOT objective ground truth. Latency, token counts, paper recall, citation-label validity, tool selection, guardrail compliance, and abstention flags are deterministically measured.
> **Cost Note:** Estimated USD costs use approximate reference pricing ($0.30/1M input, $2.50/1M output).

## 1. Overall Comparison (30 Questions)

| Metric | Plain RAG Baseline | Agentic RAG (LangGraph) |
| :--- | :---: | :---: |
| Completed / Total | 30 / 30 | 30 / 30 |
| Avg / Median Latency (s) | 3.02s / 2.62s | 17.58s / 13.22s |
| Avg Total Tokens (In / Out) | 1611 (1454 / 157) | 20888 (19931 / 957) |
| Total Est. Cost (USD) | $0.02485 | $0.25116 |
| Avg Tool Calls | 1.00 | 2.00 |
| Total Query Rewrites | 0 | 14 |
| Expected Paper Recall (SF+CP) | 80.0% | 100.0% |
| Tool Selection Suitability | n/a | 100.0% |
| Abstention Behaviour Accuracy | 86.7% | 86.7% |
| Valid Citation Labels (0 fabricated) | 100.0% | 90.0% |
| Guardrails Respected (<=5 calls, <=1 rewrite) | 100.0% | 100.0% |
| Provisional LLM Rubric (0–8) | 6 (75.0%) | 7.93 (99.17%) |

## 2. Category-Wise Breakdown

| Category | System | Completed | Rubric (/8) | Factual (/2) | Grounding (/2) | Citation (/2) | Complete (/2) | Paper Recall | Tool Ok | Abst. Ok | Avg Latency | Avg Tokens | Avg Calls | Rewrites |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `single_fact` | Plain RAG | 10/10 | 7.8 | 1.9 | 2 | 2 | 1.9 | 100.0% | n/a | 100.0% | 2.69s | 1476 | 1.00 | 0 |
| `single_fact` | Agentic RAG | 10/10 | 8 | 2 | 2 | 2 | 2 | 100.0% | 100.0% | 90.0% | 14.67s | 19741 | 2.00 | 5 |
| `comparison` | Plain RAG | 10/10 | 6.2 | 1.5 | 1.9 | 1.5 | 1.3 | 60.0% | n/a | 70.0% | 3.29s | 1486 | 1.00 | 0 |
| `comparison` | Agentic RAG | 10/10 | 7.8 | 1.9 | 2 | 2 | 1.9 | 100.0% | 100.0% | 80.0% | 21.27s | 25398 | 2.60 | 7 |
| `discovery` | Plain RAG | 10/10 | 4 | 0 | 2 | 2 | 0 | n/a | n/a | 90.0% | 3.08s | 1871 | 1.00 | 0 |
| `discovery` | Agentic RAG | 10/10 | 8 | 2 | 2 | 2 | 2 | n/a | 100.0% | 90.0% | 16.80s | 17524 | 1.40 | 2 |

## 3. Per-Question Summary Table

| ID | Category | Plain (/8) | Plain Lat | Plain Abst | Agentic (/8) | Agentic Lat | Tools | Rewrites | Recall (P/A) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |
| SF01 | `single_fact` | 8 | 3.1s | False | 8 | 5.7s | `read_section` | 0 | 1.0 / 1.0 |
| SF02 | `single_fact` | 8 | 2.0s | False | 8 | 26.5s | `read_section, read_section, read_section, search_index` | 1 | 1.0 / 1.0 |
| SF03 | `single_fact` | 6 | 2.2s | False | 8 | 6.6s | `read_section` | 0 | 1.0 / 1.0 |
| SF04 | `single_fact` | 8 | 3.4s | False | 8 | 5.6s | `read_section` | 0 | 1.0 / 1.0 |
| SF05 | `single_fact` | 8 | 2.6s | False | 8 | 30.0s | `read_section, read_section, search_index` | 1 | 1.0 / 1.0 |
| SF06 | `single_fact` | 8 | 2.4s | False | 8 | 20.4s | `read_section` | 1 | 1.0 / 1.0 |
| SF07 | `single_fact` | 8 | 2.3s | False | 8 | 5.6s | `read_section` | 0 | 1.0 / 1.0 |
| SF08 | `single_fact` | 8 | 2.5s | False | 8 | 12.7s | `read_section, read_section` | 0 | 1.0 / 1.0 |
| SF09 | `single_fact` | 8 | 3.5s | False | 8 | 20.1s | `read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| SF10 | `single_fact` | 8 | 2.9s | False | 8 | 13.5s | `read_section, read_section, search_index` | 1 | 1.0 / 1.0 |
| CP01 | `comparison` | 8 | 6.8s | False | 8 | 32.5s | `read_section, read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| CP02 | `comparison` | 4 | 2.8s | True | 8 | 8.0s | `search_index` | 0 | 0.5 / 1.0 |
| CP03 | `comparison` | 6 | 2.5s | False | 8 | 13.0s | `read_section, read_section` | 1 | 0.5 / 1.0 |
| CP04 | `comparison` | 8 | 5.1s | True | 8 | 13.8s | `read_section, read_section` | 1 | 0.5 / 1.0 |
| CP05 | `comparison` | 6 | 3.1s | False | 8 | 23.0s | `read_section, read_section, read_section, read_section` | 1 | 0.5 / 1.0 |
| CP06 | `comparison` | 6 | 2.4s | True | 6 | 47.2s | `read_section, read_section, read_section` | 1 | 0.5 / 1.0 |
| CP07 | `comparison` | 8 | 2.6s | False | 8 | 20.0s | `read_section, read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| CP08 | `comparison` | 4 | 2.6s | False | 8 | 31.1s | `read_section, read_section` | 1 | 0.5 / 1.0 |
| CP09 | `comparison` | 5 | 2.6s | False | 8 | 14.9s | `read_section, read_section` | 0 | 0.5 / 1.0 |
| CP10 | `comparison` | 7 | 2.4s | False | 8 | 9.3s | `read_section, read_section` | 0 | 0.5 / 1.0 |
| DV01 | `discovery` | 4 | 2.4s | True | 8 | 9.1s | `search_arxiv` | 0 | - / - |
| DV02 | `discovery` | 4 | 5.1s | True | 8 | 59.8s | `search_arxiv, search_arxiv, search_arxiv` | 1 | - / - |
| DV03 | `discovery` | 4 | 2.8s | True | 8 | 8.2s | `search_arxiv` | 0 | - / - |
| DV04 | `discovery` | 4 | 2.4s | True | 8 | 12.6s | `search_arxiv` | 0 | - / - |
| DV05 | `discovery` | 4 | 2.8s | True | 8 | 8.9s | `search_arxiv` | 0 | - / - |
| DV06 | `discovery` | 4 | 2.6s | True | 8 | 10.2s | `search_arxiv` | 0 | - / - |
| DV07 | `discovery` | 4 | 2.4s | True | 8 | 9.7s | `search_arxiv` | 0 | - / - |
| DV08 | `discovery` | 4 | 2.2s | True | 8 | 8.0s | `search_arxiv` | 0 | - / - |
| DV09 | `discovery` | 4 | 2.7s | True | 8 | 25.6s | `search_arxiv, search_arxiv, search_arxiv` | 1 | - / - |
| DV10 | `discovery` | 4 | 5.4s | False | 8 | 16.1s | `search_arxiv` | 0 | - / - |
