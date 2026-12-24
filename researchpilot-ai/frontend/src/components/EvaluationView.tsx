import { useState } from 'react';
import type { EvalSummary, EvaluationPayload } from '../types';

function MetricBar({
  label,
  plainVal,
  agentVal,
  unit = '%',
  maxVal = 100,
}: {
  label: string;
  plainVal: number | null;
  agentVal: number | null;
  unit?: string;
  maxVal?: number;
}) {
  const pPct = plainVal != null ? Math.min(100, (plainVal / maxVal) * 100) : 0;
  const aPct = agentVal != null ? Math.min(100, (agentVal / maxVal) * 100) : 0;
  return (
    <div className="py-4 border-b border-rule last:border-b-0 space-y-2.5">
      <div className="text-[12px] font-medium text-ink">{label}</div>
      <div className="grid grid-cols-12 gap-3 items-center text-[11px] font-mono tabular-nums">
        <span className="col-span-3 sm:col-span-2 text-muted">Plain RAG</span>
        <div className="col-span-7 sm:col-span-8 h-2.5 bg-stone">
          <div className="h-full bg-graphite/60" style={{ width: `${pPct}%` }} />
        </div>
        <span className="col-span-2 text-right text-ink">
          {plainVal != null ? `${plainVal}${unit}` : '—'}
        </span>
      </div>
      <div className="grid grid-cols-12 gap-3 items-center text-[11px] font-mono tabular-nums">
        <span className="col-span-3 sm:col-span-2 text-ink font-medium">Agentic RAG</span>
        <div className="col-span-7 sm:col-span-8 h-2.5 bg-stone">
          <div className="h-full bg-signal" style={{ width: `${aPct}%` }} />
        </div>
        <span className="col-span-2 text-right text-ink font-medium">
          {agentVal != null ? `${agentVal}${unit}` : '—'}
        </span>
      </div>
    </div>
  );
}

function SummaryTables({ summary, label }: { summary: EvalSummary; label: string }) {
  const p = summary.overall.plain_rag;
  const a = summary.overall.agentic_rag;
  const categories = ['single_fact', 'comparison', 'discovery'];

  return (
    <div className="space-y-8">
      <div className="px-4 py-3 border-l-2 border-signal bg-surface border-y border-r border-rule text-[12px] text-graphite leading-relaxed">
        <strong className="text-ink">{label}:</strong> {summary.scoring_note}{' '}
        <span className="text-muted">{summary.cost_note}</span>
      </div>

      {/* Overall Table */}
      <div className="bg-surface border border-rule overflow-x-auto">
        <div className="px-5 py-3 border-b border-ink text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
          Overall Benchmark Metrics
        </div>
        <table className="w-full text-[13px] tabular-nums">
          <thead>
            <tr className="border-b border-rule bg-paper text-[10px] font-mono uppercase tracking-[0.12em] text-muted">
              <th className="text-left px-5 py-3 font-medium">Metric</th>
              <th className="text-right px-5 py-3 font-medium">Plain RAG</th>
              <th className="text-right px-5 py-3 font-medium text-ink">Agentic RAG</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule font-mono text-[12px]">
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Completed / Total</td>
              <td className="px-5 py-3 text-right">
                {p.completed} / {summary.dataset_size}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.completed} / {summary.dataset_size}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Expected Paper Recall (SF + CP)</td>
              <td className="px-5 py-3 text-right">
                {p.expected_paper_recall_pct != null ? `${p.expected_paper_recall_pct}%` : '—'}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.expected_paper_recall_pct != null ? `${a.expected_paper_recall_pct}%` : '—'}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Tool Selection Suitability</td>
              <td className="px-5 py-3 text-right text-muted">n/a</td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.tool_selection_accuracy_pct != null ? `${a.tool_selection_accuracy_pct}%` : '—'}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Abstention Accuracy</td>
              <td className="px-5 py-3 text-right">
                {p.abstention_accuracy_pct != null ? `${p.abstention_accuracy_pct}%` : '—'}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.abstention_accuracy_pct != null ? `${a.abstention_accuracy_pct}%` : '—'}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Valid Citation Labels (0 fabricated)</td>
              <td className="px-5 py-3 text-right">
                {p.citation_format_valid_pct != null ? `${p.citation_format_valid_pct}%` : '—'}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.citation_format_valid_pct != null ? `${a.citation_format_valid_pct}%` : '—'}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Guardrails Respected (≤5 calls, ≤1 rewrite)</td>
              <td className="px-5 py-3 text-right">
                {p.guardrails_respected_pct != null ? `${p.guardrails_respected_pct}%` : '—'}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.guardrails_respected_pct != null ? `${a.guardrails_respected_pct}%` : '—'}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Avg / Median Latency</td>
              <td className="px-5 py-3 text-right">
                {(p.avg_latency_ms / 1000).toFixed(2)}s / {(p.median_latency_ms / 1000).toFixed(2)}s
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {(a.avg_latency_ms / 1000).toFixed(2)}s / {(a.median_latency_ms / 1000).toFixed(2)}s
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Avg Tokens / Total Tokens</td>
              <td className="px-5 py-3 text-right">
                {Math.round(p.avg_total_tokens).toLocaleString()} / {p.total_tokens.toLocaleString()}
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {Math.round(a.avg_total_tokens).toLocaleString()} / {a.total_tokens.toLocaleString()}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Est. Total Cost (USD)</td>
              <td className="px-5 py-3 text-right">${p.total_estimated_cost_usd.toFixed(5)}</td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                ${a.total_estimated_cost_usd.toFixed(5)}
              </td>
            </tr>
            <tr>
              <td className="px-5 py-3 font-sans text-ink">Provisional LLM Rubric (/8)</td>
              <td className="px-5 py-3 text-right">
                {p.llm_rubric_avg_total_8 ?? '—'} ({p.llm_rubric_avg_pct ?? '—'}%)
              </td>
              <td className="px-5 py-3 text-right font-medium text-ink">
                {a.llm_rubric_avg_total_8 ?? '—'} ({a.llm_rubric_avg_pct ?? '—'}%)
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      {/* Minimal visual bars */}
      <div className="bg-surface border border-rule px-5 py-2">
        <div className="py-3 border-b border-ink text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
          Visual Comparison
        </div>
        <MetricBar
          label="Expected Paper Recall (Single-Fact + Comparison)"
          plainVal={p.expected_paper_recall_pct}
          agentVal={a.expected_paper_recall_pct}
        />
        <MetricBar
          label="Valid Citation Labels"
          plainVal={p.citation_format_valid_pct}
          agentVal={a.citation_format_valid_pct}
        />
        <MetricBar
          label="Provisional LLM Rubric Score"
          plainVal={p.llm_rubric_avg_pct}
          agentVal={a.llm_rubric_avg_pct}
        />
      </div>

      {/* Category Table */}
      <div className="bg-surface border border-rule overflow-x-auto">
        <div className="px-5 py-3 border-b border-ink text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
          Category Breakdown
        </div>
        <table className="w-full text-[12px] tabular-nums">
          <thead>
            <tr className="border-b border-rule bg-paper text-[10px] font-mono uppercase tracking-[0.1em] text-muted">
              <th className="text-left px-3 py-2.5 font-medium">Category</th>
              <th className="text-left px-3 py-2.5 font-medium">System</th>
              <th className="text-right px-2.5 py-2.5 font-medium">Done</th>
              <th className="text-right px-2.5 py-2.5 font-medium">Recall</th>
              <th className="text-right px-2.5 py-2.5 font-medium">Cites</th>
              <th className="text-right px-2.5 py-2.5 font-medium">Latency</th>
              <th className="text-right px-2.5 py-2.5 font-medium">Avg Tok</th>
              <th className="text-right px-3 py-2.5 font-medium">Rubric</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule font-mono">
            {categories.map((cat) => {
              const group = summary.by_category[cat];
              if (!group) return null;
              return (['plain_rag', 'agentic_rag'] as const).map((sysKey) => {
                const m = group[sysKey];
                return (
                  <tr key={`${cat}-${sysKey}`}>
                    <td className="px-3 py-2.5 text-ink whitespace-nowrap">{cat}</td>
                    <td className="px-3 py-2.5 font-sans text-graphite whitespace-nowrap">
                      {sysKey === 'plain_rag' ? 'Plain RAG' : 'Agentic RAG'}
                    </td>
                    <td className="px-2.5 py-2.5 text-right whitespace-nowrap">{m.completed}/10</td>
                    <td className="px-2.5 py-2.5 text-right whitespace-nowrap">
                      {m.expected_paper_recall_pct != null ? `${m.expected_paper_recall_pct}%` : 'n/a'}
                    </td>
                    <td className="px-2.5 py-2.5 text-right whitespace-nowrap">
                      {m.citation_format_valid_pct != null ? `${m.citation_format_valid_pct}%` : '—'}
                    </td>
                    <td className="px-2.5 py-2.5 text-right whitespace-nowrap">
                      {m.completed > 0 ? `${(m.avg_latency_ms / 1000).toFixed(2)}s` : '—'}
                    </td>
                    <td className="px-2.5 py-2.5 text-right whitespace-nowrap">
                      {m.completed > 0 ? Math.round(m.avg_total_tokens).toLocaleString() : '—'}
                    </td>
                    <td className="px-3 py-2.5 text-right font-medium text-ink whitespace-nowrap">
                      {m.llm_rubric_avg_total_8 ?? '—'}
                    </td>
                  </tr>
                );
              });
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function EvaluationView({ data }: { data: EvaluationPayload | null }) {
  const [active, setActive] = useState<'v1' | 'v2'>('v1');

  if (!data || (!data.v1_summary && !data.v2_summary)) {
    return (
      <div className="border border-rule bg-surface px-6 py-12 text-[13px] font-mono text-muted">
        No saved evaluation summary files found from /api/evaluation.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-rule pb-4">
        <div className="inline-flex border border-ink bg-surface">
          <button
            type="button"
            onClick={() => setActive('v1')}
            className={`px-4 py-2 text-[12px] font-mono uppercase tracking-[0.08em] transition-colors ${
              active === 'v1' ? 'bg-ink text-white' : 'text-ink hover:bg-paper'
            }`}
          >
            V1 Complete (30/30)
          </button>
          <button
            type="button"
            onClick={() => setActive('v2')}
            disabled={!data.v2_summary}
            className={`px-4 py-2 text-[12px] font-mono uppercase tracking-[0.08em] border-l border-ink transition-colors disabled:opacity-40 ${
              active === 'v2' ? 'bg-ink text-white' : 'text-ink hover:bg-paper'
            }`}
          >
            V2 Checkpointed ({data.v2_summary?.overall.agentic_rag.completed ?? 0}/30 Agentic)
          </button>
        </div>

        <div className="text-[11px] font-mono text-muted">
          Source: real saved JSON via <code className="text-ink">/api/evaluation</code>
        </div>
      </div>

      {active === 'v1' && data.v1_summary && (
        <SummaryTables summary={data.v1_summary} label="V1 Complete Benchmark (30 Questions)" />
      )}
      {active === 'v2' && data.v2_summary && (
        <SummaryTables
          summary={data.v2_summary}
          label="V2 Partial Benchmark (Plain 30/30 · Agentic paused at SF07 quota cap)"
        />
      )}
    </div>
  );
}
