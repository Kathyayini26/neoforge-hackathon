import { motion } from 'framer-motion';
import type { ExecutionTrace } from '../types';

interface PipelineInstrumentProps {
  loading: boolean;
  mode: 'plain_rag' | 'agentic';
  trace?: ExecutionTrace | null;
}

type StageStatus = 'idle' | 'running' | 'done' | 'skipped';

export function PipelineInstrument({ loading, mode, trace }: PipelineInstrumentProps) {
  // Derive EVERY stage state strictly from actual backend trace or honest loading state.
  // Never mark downstream stages as completed before the backend actually returns them.
  const stages: Array<{
    num: string;
    label: string;
    status: StageStatus;
    detail: string;
  }> = (() => {
    if (loading) {
      return [
        { num: '01', label: 'Understand', status: 'running', detail: `Running ${mode === 'agentic' ? 'LangGraph' : 'Plain RAG'} on backend…` },
        { num: '02', label: 'Retrieve', status: 'idle', detail: 'Waiting for backend' },
        { num: '03', label: 'Evaluate', status: 'idle', detail: 'Waiting for backend' },
        { num: '04', label: 'Search Further', status: 'idle', detail: 'Waiting for backend' },
        { num: '05', label: 'Synthesize', status: 'idle', detail: 'Waiting for backend' },
      ];
    }

    if (!trace) {
      return [
        { num: '01', label: 'Understand', status: 'idle', detail: mode === 'agentic' ? 'Intent classifier' : 'Single query' },
        { num: '02', label: 'Retrieve', status: 'idle', detail: 'search_index · read_section' },
        { num: '03', label: 'Evaluate', status: 'idle', detail: mode === 'agentic' ? 'Evidence grader' : 'Skipped in Plain RAG' },
        { num: '04', label: 'Search Further', status: 'idle', detail: mode === 'agentic' ? '1 rewrite · search_arxiv' : 'Skipped in Plain RAG' },
        { num: '05', label: 'Synthesize', status: 'idle', detail: 'Grounded answer' },
      ];
    }

    const steps = trace.steps || [];
    const classifyStep = steps.find((s) => s.event_type === 'classify');
    const execSteps = steps.filter(
      (s) => s.event_type === 'tool_execution' || s.event_type === 'baseline_retrieval',
    );
    const gradeSteps = steps.filter((s) => s.event_type === 'grading');
    const rewriteSteps = steps.filter((s) => s.event_type === 'query_rewrite');
    const synthStep = steps.find((s) => s.event_type === 'synthesis');

    const toolNames = Array.from(new Set(execSteps.map((s) => s.tool_name).filter(Boolean)));
    const lastGrade = gradeSteps[gradeSteps.length - 1];
    const didSearchFurther = rewriteSteps.length > 0 || execSteps.length > 1;

    return [
      {
        num: '01',
        label: 'Understand',
        status: classifyStep || trace.mode === 'plain_rag' ? 'done' : 'skipped',
        detail: classifyStep
          ? `Intent: ${trace.intent || 'n/a'}`
          : 'Plain RAG baseline',
      },
      {
        num: '02',
        label: 'Retrieve',
        status: execSteps.length > 0 ? 'done' : 'skipped',
        detail: toolNames.length > 0 ? toolNames.join(', ') : 'No tool called',
      },
      {
        num: '03',
        label: 'Evaluate',
        status: gradeSteps.length > 0 ? 'done' : 'skipped',
        detail: lastGrade
          ? `${lastGrade.grading_sufficient ? 'Sufficient' : 'Weak'} (${lastGrade.grading_score?.toFixed(2) ?? '—'})`
          : 'Not run in Plain RAG',
      },
      {
        num: '04',
        label: 'Search Further',
        status: didSearchFurther ? 'done' : 'skipped',
        detail:
          rewriteSteps.length > 0
            ? `${rewriteSteps.length} rewrite · ${trace.tool_calls_used}/${trace.max_tool_calls} calls`
            : didSearchFurther
              ? `${trace.tool_calls_used}/${trace.max_tool_calls} tool calls`
              : 'Not needed',
      },
      {
        num: '05',
        label: 'Synthesize',
        status: synthStep ? 'done' : 'skipped',
        detail: synthStep ? `${(synthStep.duration_ms / 1000).toFixed(2)}s` : '—',
      },
    ];
  })();

  return (
    <div className="border-y border-rule bg-surface">
      <div className="grid grid-cols-1 sm:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x divide-rule">
        {stages.map((st, idx) => {
          const isRunning = st.status === 'running';
          const isDone = st.status === 'done';
          return (
            <div key={st.num} className="px-4 py-3.5 relative space-y-1">
              <div className="flex items-center justify-between text-[10px] font-mono">
                <span className="inline-flex items-center gap-1.5">
                  {isRunning ? (
                    <motion.span
                      animate={{ opacity: [1, 0.25, 1] }}
                      transition={{ duration: 0.9, repeat: Infinity }}
                      className="w-2 h-2 rounded-full bg-signal inline-block"
                    />
                  ) : (
                    <span
                      className={`w-2 h-2 rounded-full inline-block ${
                        isDone ? 'bg-ink' : 'border border-muted bg-transparent'
                      }`}
                    />
                  )}
                  <span className={isRunning ? 'text-signal font-medium' : 'text-muted'}>
                    {st.num}
                  </span>
                </span>
                {idx < stages.length - 1 && (
                  <span className="hidden sm:inline text-rule font-mono">→</span>
                )}
              </div>
              <div
                className={`text-[12px] font-medium ${
                  st.status === 'skipped' ? 'text-muted' : 'text-ink'
                }`}
              >
                {st.label}
              </div>
              <div className="text-[11px] font-mono text-muted truncate" title={st.detail}>
                {st.detail}
              </div>
              {isRunning && (
                <div className="absolute bottom-0 inset-x-0 h-[2px] bg-signal" />
              )}
              {isDone && (
                <div className="absolute bottom-0 inset-x-0 h-[2px] bg-ink" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
