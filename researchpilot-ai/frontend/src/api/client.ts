import type {
  EvaluationPayload,
  ExecutionTrace,
  HealthStatus,
  PaperRecord,
  QueryResponse,
} from '../types';

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) message = String(body.detail);
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthStatus>('/api/health'),
  listPapers: () => requestJson<PaperRecord[]>('/api/papers'),
  getSection: (paperId: string, sectionName: string) =>
    requestJson<{
      paper_id: string;
      paper_title: string;
      section: string;
      results: Array<{ content: string; page_number?: number | null }>;
    }>(`/api/papers/${encodeURIComponent(paperId)}/section?name=${encodeURIComponent(sectionName)}`),
  query: (question: string, mode: 'agentic' | 'plain_rag') =>
    requestJson<QueryResponse>('/api/query', {
      method: 'POST',
      body: JSON.stringify({ question, mode }),
    }),
  discover: (q: string) =>
    requestJson<{ count: number; error: string | null; results: Array<{
      arxiv_id: string;
      title: string;
      authors: string[];
      abstract: string;
      published: string;
      arxiv_url: string;
      pdf_url: string;
      categories: string[];
    }> }>(`/api/discover?q=${encodeURIComponent(q)}&max_results=6`),
  listTraces: (limit = 20) => requestJson<ExecutionTrace[]>(`/api/traces?limit=${limit}`),
  getEvaluation: () => requestJson<EvaluationPayload>('/api/evaluation'),
};
