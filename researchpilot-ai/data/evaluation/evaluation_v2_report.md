# ResearchPilot AI — 30-Question Evaluation Benchmark Report (V2)

> **Scoring Transparency Note:** Rubric scores (0-8) are LLM-assisted provisional estimates (gemini-3.5-flash-lite) stored with rationales for human review — NOT objective ground truth. Latency, token counts, paper recall, citation-label validity, tool selection, guardrail compliance, and abstention flags are deterministically measured.
> **Cost Note:** Estimated USD costs use approximate reference pricing ($0.30/1M input, $2.50/1M output).

## 1. Overall Comparison (30 Questions)

| Metric | Plain RAG Baseline | Agentic RAG (LangGraph) |
| :--- | :---: | :---: |
| Completed / Total | 30 / 30 | 6 / 30 |
| Avg / Median Latency (s) | 3.47s / 2.75s | 19.66s / 18.71s |
| Avg Total Tokens (In / Out) | 1610 (1454 / 156) | 10887 (10115 / 772) |
| Total Est. Cost (USD) | $0.02480 | $0.02979 |
| Avg Tool Calls | 1.00 | 3.00 |
| Total Query Rewrites | 0 | 4 |
| Expected Paper Recall (SF+CP) | 80.0% | 100.0% |
| Tool Selection Suitability | n/a | 100.0% |
| Abstention Behaviour Accuracy | 90.0% | 100.0% |
| Valid Citation Labels (0 fabricated) | 100.0% | 100.0% |
| Guardrails Respected (<=5 calls, <=1 rewrite) | 100.0% | 100.0% |
| Provisional LLM Rubric (0–8) | 5.97 (74.58%) | 8 (100.0%) |

## 2. Category-Wise Breakdown

| Category | System | Completed | Rubric (/8) | Factual (/2) | Grounding (/2) | Citation (/2) | Complete (/2) | Paper Recall | Tool Ok | Abst. Ok | Avg Latency | Avg Tokens | Avg Calls | Rewrites |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `single_fact` | Plain RAG | 10/10 | 7.8 | 1.9 | 2 | 2 | 1.9 | 100.0% | n/a | 100.0% | 2.67s | 1473 | 1.00 | 0 |
| `single_fact` | Agentic RAG | 6/10 | 8 | 2 | 2 | 2 | 2 | 100.0% | 100.0% | 100.0% | 19.66s | 10887 | 3.00 | 4 |
| `comparison` | Plain RAG | 10/10 | 6.1 | 1.5 | 1.7 | 1.4 | 1.5 | 60.0% | n/a | 80.0% | 3.76s | 1483 | 1.00 | 0 |
| `comparison` | Agentic RAG | 0/10 | None | None | None | None | None | n/a | n/a | None% | 0.00s | 0 | 0.00 | 0 |
| `discovery` | Plain RAG | 10/10 | 4 | 0 | 2 | 2 | 0 | n/a | n/a | 90.0% | 3.96s | 1875 | 1.00 | 0 |
| `discovery` | Agentic RAG | 0/10 | None | None | None | None | None | n/a | n/a | None% | 0.00s | 0 | 0.00 | 0 |

## 3. Per-Question Summary Table

| ID | Category | Plain (/8) | Plain Lat | Plain Abst | Agentic (/8) | Agentic Lat | Tools | Rewrites | Recall (P/A) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |
| SF01 | `single_fact` | 8 | 2.9s | False | 8 | 6.6s | `read_section` | 0 | 1.0 / 1.0 |
| SF02 | `single_fact` | 8 | 2.7s | False | 8 | 24.1s | `read_section, read_section, read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| SF03 | `single_fact` | 6 | 2.5s | False | 8 | 7.9s | `read_section` | 0 | 1.0 / 1.0 |
| SF04 | `single_fact` | 8 | 2.8s | False | 8 | 19.6s | `read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| SF05 | `single_fact` | 8 | 2.6s | False | 8 | 42.0s | `read_section, read_section, read_section, read_section, read_section` | 1 | 1.0 / 1.0 |
| SF06 | `single_fact` | 8 | 2.1s | False | 8 | 17.9s | `read_section, read_section, search_index` | 1 | 1.0 / 1.0 |
| SF07 | `single_fact` | 8 | 2.4s | False | - | ERR | `-` | - | 1.0 / - |
| SF08 | `single_fact` | 8 | 2.5s | False | - | ERR | `-` | - | 1.0 / - |
| SF09 | `single_fact` | 8 | 3.6s | False | - | ERR | `-` | - | 1.0 / - |
| SF10 | `single_fact` | 8 | 2.6s | False | - | ERR | `-` | - | 1.0 / - |
| CP01 | `comparison` | 8 | 3.4s | False | - | ERR | `-` | - | 1.0 / - |
| CP02 | `comparison` | 4 | 3.0s | True | - | ERR | `-` | - | 0.5 / - |
| CP03 | `comparison` | 8 | 3.2s | False | - | ERR | `-` | - | 0.5 / - |
| CP04 | `comparison` | 8 | 2.7s | False | - | ERR | `-` | - | 0.5 / - |
| CP05 | `comparison` | 3 | 4.1s | False | - | ERR | `-` | - | 0.5 / - |
| CP06 | `comparison` | 6 | 2.6s | True | - | ERR | `-` | - | 0.5 / - |
| CP07 | `comparison` | 8 | 2.9s | False | - | ERR | `-` | - | 1.0 / - |
| CP08 | `comparison` | 6 | 3.0s | False | - | ERR | `-` | - | 0.5 / - |
| CP09 | `comparison` | 3 | 7.5s | False | - | ERR | `-` | - | 0.5 / - |
| CP10 | `comparison` | 7 | 5.1s | False | - | ERR | `-` | - | 0.5 / - |
| DV01 | `discovery` | 4 | 2.7s | True | - | ERR | `-` | - | - / - |
| DV02 | `discovery` | 4 | 2.5s | True | - | ERR | `-` | - | - / - |
| DV03 | `discovery` | 4 | 2.2s | True | - | ERR | `-` | - | - / - |
| DV04 | `discovery` | 4 | 4.8s | True | - | ERR | `-` | - | - / - |
| DV05 | `discovery` | 4 | 2.4s | True | - | ERR | `-` | - | - / - |
| DV06 | `discovery` | 4 | 2.3s | True | - | ERR | `-` | - | - / - |
| DV07 | `discovery` | 4 | 11.8s | True | - | ERR | `-` | - | - / - |
| DV08 | `discovery` | 4 | 5.4s | True | - | ERR | `-` | - | - / - |
| DV09 | `discovery` | 4 | 2.5s | True | - | ERR | `-` | - | - / - |
| DV10 | `discovery` | 4 | 3.0s | False | - | ERR | `-` | - | - / - |
