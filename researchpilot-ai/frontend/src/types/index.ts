export interface TokenUsage {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
}

export interface TraceStep {
  step_index: number;
  node: string;
  event_type:
    | 'classify'
    | 'tool_decision'
    | 'tool_execution'
    | 'grading'
    | 'query_rewrite'
    | 'synthesis'
    | 'baseline_retrieval'
    | 'error';
  tool_name?: string | null;
  tool_args?: Record<string, unknown> | null;
  reason?: string | null;
  summary: string;
  result_count?: number | null;
  query_before?: string | null;
  query_after?: string | null;
  grading_sufficient?: boolean | null;
  grading_score?: number | null;
  duration_ms: number;
  tokens: TokenUsage;
  timestamp: string;
}

export interface ExecutionTrace {
  trace_id: string;
  mode: 'agentic' | 'plain_rag';
  question: string;
  intent?: string | null;
  tool_calls_used: number;
  max_tool_calls: number;
  rewrite_count: number;
  max_query_rewrites: number;
  duration_ms: number;
  tokens: TokenUsage;
  estimated_cost_usd: number;
  steps: TraceStep[];
  created_at: string;
}

export interface EvidenceChunk {
  chunk_id: string;
  paper_id: string;
  paper_title: string;
  section_name: string;
  page_number?: number | null;
  source: string;
  arxiv_url?: string | null;
  score?: number | null;
  content: string;
}

export interface ArxivPaperResult {
  arxiv_id: string;
  title: string;
  authors: string[];
  abstract: string;
  published: string;
  arxiv_url: string;
  pdf_url: string;
  categories: string[];
}

export interface Citation {
  label: string;
  paper_id?: string | null;
  paper_title: string;
  section_name?: string | null;
  page_number?: number | null;
  chunk_id?: string | null;
  source_type: 'local_index' | 'section_read' | 'arxiv';
  url?: string | null;
}

export interface QueryResponse {
  trace_id: string;
  mode: 'agentic' | 'plain_rag';
  question: string;
  answer: string;
  insufficient_evidence: boolean;
  limitations?: string | null;
  citations: Citation[];
  evidence: EvidenceChunk[];
  discovered_papers: ArxivPaperResult[];
  trace: ExecutionTrace;
}

export interface PaperRecord {
  paper_id: string;
  arxiv_id: string;
  title: string;
  authors: string[];
  abstract: string;
  published: string;
  year?: number | null;
  arxiv_url: string;
  pdf_url: string;
  local_pdf_path?: string | null;
  sections: string[];
  chunk_count: number;
  indexed: boolean;
  parser_used?: string | null;
}

export interface HealthStatus {
  status: string;
  service: string;
  gemini_configured: boolean;
  gemini_model: string;
  gemini_embedding_model: string;
  qdrant: {
    exists: boolean;
    collection?: string;
    mode?: string;
    points_count?: number;
    vector_size?: number;
    error?: string;
  };
  papers_total: number;
  papers_indexed: number;
  guardrails: {
    max_tool_calls: number;
    max_query_rewrites: number;
  };
}

export interface EvalAggregate {
  completed: number;
  total: number;
  errors: number;
  avg_latency_ms: number;
  median_latency_ms: number;
  avg_input_tokens: number;
  avg_output_tokens: number;
  avg_total_tokens: number;
  total_tokens: number;
  avg_estimated_cost_usd: number;
  total_estimated_cost_usd: number;
  avg_tool_calls: number;
  total_rewrites: number;
  expected_paper_recall_pct: number | null;
  tool_selection_accuracy_pct: number | null;
  abstention_accuracy_pct: number | null;
  citation_format_valid_pct: number | null;
  guardrails_respected_pct: number | null;
  llm_rubric_avg_factual: number | null;
  llm_rubric_avg_grounding: number | null;
  llm_rubric_avg_citation: number | null;
  llm_rubric_avg_completeness: number | null;
  llm_rubric_avg_total_8: number | null;
  llm_rubric_avg_pct: number | null;
}

export interface EvalSummary {
  dataset_size: number;
  scoring_note: string;
  cost_note: string;
  overall: {
    plain_rag: EvalAggregate;
    agentic_rag: EvalAggregate;
  };
  by_category: Record<
    string,
    {
      plain_rag: EvalAggregate;
      agentic_rag: EvalAggregate;
    }
  >;
}

export interface EvaluationPayload {
  v1_summary: EvalSummary | null;
  v2_summary: EvalSummary | null;
}
