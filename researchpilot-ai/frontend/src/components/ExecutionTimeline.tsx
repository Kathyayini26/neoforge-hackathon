import { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import type { ExecutionTrace, TraceStep } from '../types';

function eventLabel(step: TraceStep): string {
  switch (step.event_type) {
    case 'classify':
      return 'Classify & Plan';
    case 'tool_decision':
      return step.tool_name === 'finish' ? 'Decision: Finish' : `Select: ${step.tool_name}`;
    case 'tool_execution':
    case 'baseline_retrieval':
      return `Execute: ${step.tool_name ?? 'tool'}`;
    case 'grading':
      return step.grading_sufficient ? 'Grade: Sufficient' : 'Grade: Weak';
    case 'query_rewrite':
      return 'Query Rewrite';
    case 'synthesis':
      return 'Grounded Synthesis';
    default:
      return 'Error';
  }
}

export function ToolCallStrip({ trace }: { trace: ExecutionTrace }) {
  const execSteps = trace.steps.filter(
    (s) => s.event_type === 'tool_execution' || s.event_type === 'baseline_retrieval',
  );
  const hasRewrite = trace.rewrite_count > 0;

  return (
    <div className="flex flex-wrap items-center gap-2">
      {execSteps.length === 0 ? (
        <span className="text-xs font-mono text-muted">No tool calls recorded</span>
      ) : (
        execSteps.map((s, idx) => (
          <div key={`${trace.trace_id}-strip-${s.step_index}`} className="flex items-center gap-2">
            {idx > 0 && <span className="text-muted text-xs font-mono">→</span>}
            <div className="inline-flex items-center gap-2 px-2.5 py-1 border border-ink bg-surface text-[11px] font-mono">
              <span className="text-signal font-medium">0{idx + 1}</span>
              <span className="text-ink font-medium">{s.tool_name}</span>
              {s.result_count != null && (
                <span className="text-muted tabular-nums">({s.result_count})</span>
              )}
            </div>
          </div>
        ))
      )}
      {hasRewrite && (
        <span className="inline-flex items-center px-2 py-1 border border-signal text-signal text-[10px] font-mono uppercase tracking-[0.08em]">
          Rewrite {trace.rewrite_count}/{trace.max_query_rewrites}
        </span>
      )}
    </div>
  );
}

export function ExecutionTimeline({
  trace,
  defaultExpanded = true,
}: {
  trace: ExecutionTrace;
  defaultExpanded?: boolean;
}) {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const budgetPct = Math.min(
    100,
    trace.max_tool_calls > 0 ? (trace.tool_calls_used / trace.max_tool_calls) * 100 : 0,
  );

  return (
    <div className="border border-rule bg-surface">
      {/* Summary bar */}
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="w-full px-5 py-4 flex flex-wrap items-center justify-between gap-4 text-left hover:bg-paper/70 transition-colors"
      >
        <div className="flex items-center gap-3">
          {expanded ? (
            <ChevronDown className="w-4 h-4 text-ink shrink-0" />
          ) : (
            <ChevronRight className="w-4 h-4 text-ink shrink-0" />
          )}
          <div>
            <div className="text-[11px] font-mono uppercase tracking-[0.12em] text-muted">
              Execution Trace · <span className="text-ink">{trace.trace_id}</span>
            </div>
            <div className="mt-1.5">
              <ToolCallStrip trace={trace} />
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-6 text-[12px] font-mono tabular-nums">
          <div>
            <span className="text-muted">Calls </span>
            <span className="text-ink font-medium">
              {trace.tool_calls_used}/{trace.max_tool_calls}
            </span>
          </div>
          <div>
            <span className="text-muted">Duration </span>
            <span className="text-ink font-medium">{(trace.duration_ms / 1000).toFixed(2)}s</span>
          </div>
          <div>
            <span className="text-muted">Tokens </span>
            <span className="text-ink font-medium">
              {trace.tokens.total_tokens.toLocaleString()}
            </span>
          </div>
          <div className="text-muted">
            {trace.steps.length} steps
          </div>
        </div>
      </button>

      {/* Thin budget bar */}
      <div className="h-[2px] w-full bg-stone">
        <div
          className="h-full bg-ink transition-all duration-300"
          style={{ width: `${budgetPct}%` }}
        />
      </div>

      {expanded && (
        <div className="divide-y divide-rule border-t border-rule">
          <div className="px-5 py-2.5 bg-paper grid grid-cols-12 gap-4 text-[10px] font-mono uppercase tracking-[0.12em] text-muted">
            <div className="col-span-1">#</div>
            <div className="col-span-4 md:col-span-3">Step</div>
            <div className="col-span-5 md:col-span-6">Detail & Rationale</div>
            <div className="col-span-2 text-right">Time</div>
          </div>
          {trace.steps.map((step) => {
            const isSignal =
              step.event_type === 'query_rewrite' ||
              step.event_type === 'error' ||
              (step.event_type === 'grading' && step.grading_sufficient === false);
            return (
              <div
                key={`${trace.trace_id}-${step.step_index}`}
                className="px-5 py-3.5 grid grid-cols-12 gap-4 text-[13px] items-start"
              >
                <div className="col-span-1 font-mono text-[11px] text-muted tabular-nums pt-0.5">
                  {String(step.step_index).padStart(2, '0')}
                </div>
                <div className="col-span-4 md:col-span-3 space-y-1">
                  <div
                    className={`font-medium text-[13px] ${
                      isSignal ? 'text-signal' : 'text-ink'
                    }`}
                  >
                    {eventLabel(step)}
                  </div>
                  <div className="flex flex-wrap gap-1.5 text-[10px] font-mono text-muted">
                    {step.grading_score != null && (
                      <span className="px-1.5 py-0.5 border border-rule tabular-nums">
                        score {step.grading_score.toFixed(2)}
                      </span>
                    )}
                    {step.result_count != null && (
                      <span className="px-1.5 py-0.5 border border-rule tabular-nums">
                        {step.result_count} hits
                      </span>
                    )}
                  </div>
                </div>
                <div className="col-span-5 md:col-span-6 space-y-1.5 min-w-0">
                  <p className="text-[13px] text-ink leading-snug">{step.summary}</p>
                  {step.reason && (
                    <p className="text-[12px] text-graphite leading-relaxed">{step.reason}</p>
                  )}
                  {step.query_before && step.query_after && (
                    <div className="mt-2 border-l-2 border-signal pl-3 py-0.5 text-[11px] font-mono space-y-1">
                      <div className="text-muted line-through break-words">
                        {step.query_before}
                      </div>
                      <div className="text-ink break-words">{step.query_after}</div>
                    </div>
                  )}
                  {step.tool_args && (
                    <pre className="mt-2 p-2.5 bg-paper border border-rule text-[11px] font-mono text-graphite overflow-x-auto">
                      {JSON.stringify(step.tool_args, null, 2)}
                    </pre>
                  )}
                </div>
                <div className="col-span-2 text-right font-mono text-[11px] text-muted tabular-nums pt-0.5">
                  {step.duration_ms.toFixed(0)} ms
                </div>
              </div>
            );
          })}
          <div className="px-5 py-2.5 bg-paper flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-muted">
            <span>
              Intent: <strong className="text-ink">{trace.intent || 'n/a'}</strong> · Rewrites:{' '}
              <strong className="text-ink">
                {trace.rewrite_count}/{trace.max_query_rewrites}
              </strong>
            </span>
            <span className="tabular-nums">
              In {trace.tokens.input_tokens.toLocaleString()} / Out{' '}
              {trace.tokens.output_tokens.toLocaleString()} · Est. $
              {trace.estimated_cost_usd.toFixed(5)}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
