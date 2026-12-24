import { FormEvent, useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ArrowLeft, ArrowRight, Loader2, Menu, X } from 'lucide-react';
import { api } from './api/client';
import { BrandMark } from './components/BrandMark';
import { CitationPanel } from './components/CitationPanel';
import { EvaluationView } from './components/EvaluationView';
import { ExecutionTimeline } from './components/ExecutionTimeline';
import { LandingPage } from './components/LandingPage';
import { PaperLibrary } from './components/PaperLibrary';
import { PipelineInstrument } from './components/PipelineInstrument';
import type {
  ArxivPaperResult,
  EvaluationPayload,
  ExecutionTrace,
  HealthStatus,
  PaperRecord,
  QueryResponse,
} from './types';

type DashboardTab = 'overview' | 'papers' | 'arxiv' | 'evaluation' | 'traces';

const EXAMPLE_QUESTIONS = [
  'What two primary memory types does MemGPT delineate?',
  'Compare how Self-RAG and CRAG evaluate weak retrieval.',
  'Find recent arXiv papers on agentic RAG memory published after 2024.',
];

const NAV_ITEMS: Array<{ id: DashboardTab; label: string }> = [
  { id: 'overview', label: 'Workspace' },
  { id: 'papers', label: 'Papers' },
  { id: 'arxiv', label: 'arXiv' },
  { id: 'evaluation', label: 'Evaluation' },
  { id: 'traces', label: 'Traces' },
];

function EvidenceStatusBadge({
  insufficient,
  limitations,
}: {
  insufficient: boolean;
  limitations?: string | null;
}) {
  if (insufficient) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 border border-signal text-signal text-[10px] font-mono uppercase tracking-[0.1em]">
        <span className="w-1.5 h-1.5 rounded-full bg-signal inline-block" />
        Insufficient Evidence
      </span>
    );
  }
  if (limitations) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 border border-ochre text-ochre text-[10px] font-mono uppercase tracking-[0.1em]">
        <span className="w-1.5 h-1.5 rounded-full bg-ochre inline-block" />
        Partial Evidence
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 border border-forest text-forest text-[10px] font-mono uppercase tracking-[0.1em]">
      <span className="w-1.5 h-1.5 rounded-full bg-forest inline-block" />
      Supported
    </span>
  );
}

function formatErrorDisplay(raw: string): { title: string; message: string; isQuota: boolean } {
  const isDaily = raw.includes('PerDay') || raw.toLowerCase().includes('per day');
  const isRate = raw.includes('429') || raw.includes('RESOURCE_EXHAUSTED');
  if (isRate) {
    const modelMatch = raw.match(/model['"]?\s*[:=]\s*['"]?([a-z0-9.\-]+)/i);
    const model = modelMatch?.[1] || 'Gemini';
    const retryMatch = raw.match(/retry in\s+([0-9hm\s]+?)(?:\.|\d+s|,|')/i);
    const retrySecMatch = raw.match(/retryDelay['"]?\s*[:=]\s*['"]?(\d+)s/i);
    let waitText = '';
    if (retrySecMatch) {
      const secs = Number(retrySecMatch[1]);
      const hrs = Math.floor(secs / 3600);
      const mins = Math.floor((secs % 3600) / 60);
      waitText = hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`;
    } else if (retryMatch) {
      waitText = retryMatch[1].trim();
    }
    return {
      isQuota: true,
      title: isDaily
        ? `Daily API quota reached (${model})`
        : `Rate limit reached (${model})`,
      message: isDaily
        ? `The Free Tier daily request limit (500/day) is currently exhausted${waitText ? ` — resets in ~${waitText}` : ''}. Update GOOGLE_API_KEY or switch GEMINI_MODEL in .env and restart FastAPI to run new queries immediately.`
        : `Temporary per-minute rate limit hit${waitText ? ` — retry in ~${waitText}` : ''}. Please wait a moment and try again.`,
    };
  }
  return { isQuota: false, title: 'Query Error', message: raw };
}

export default function App() {
  const [surface, setSurface] = useState<'landing' | 'dashboard'>('landing');
  const [tab, setTab] = useState<DashboardTab>('overview');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [papers, setPapers] = useState<PaperRecord[]>([]);
  const [traces, setTraces] = useState<ExecutionTrace[]>([]);
  const [evaluation, setEvaluation] = useState<EvaluationPayload | null>(null);

  // Query state
  const [question, setQuestion] = useState('');
  const [mode, setMode] = useState<'plain_rag' | 'agentic'>('agentic');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QueryResponse | null>(null);

  // arXiv search state
  const [arxivQuery, setArxivQuery] = useState('');
  const [arxivLoading, setArxivLoading] = useState(false);
  const [arxivSearched, setArxivSearched] = useState(false);
  const [arxivError, setArxivError] = useState<string | null>(null);
  const [arxivResults, setArxivResults] = useState<ArxivPaperResult[]>([]);

  // Trace filter
  const [traceFilter, setTraceFilter] = useState<'all' | 'plain_rag' | 'agentic'>('all');

  const sectionCount = useMemo(
    () => papers.reduce((sum, p) => sum + (p.sections?.length || 0), 0),
    [papers],
  );

  const filteredTraces = useMemo(() => {
    if (traceFilter === 'all') return traces;
    return traces.filter((t) => t.mode === traceFilter);
  }, [traces, traceFilter]);

  async function refreshMeta() {
    try {
      const [h, p, t] = await Promise.all([
        api.health(),
        api.listPapers(),
        api.listTraces(30),
      ]);
      setHealth(h);
      setPapers(p);
      setTraces(t);
      try {
        const ev = await api.getEvaluation();
        setEvaluation(ev);
      } catch {
        // Optional if summary files absent
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Backend API unreachable.');
    }
  }

  useEffect(() => {
    refreshMeta();
  }, []);

  function enterDashboard(target: DashboardTab = 'overview') {
    setTab(target);
    setSurface('dashboard');
    setMobileMenuOpen(false);
    window.scrollTo({ top: 0 });
  }

  async function handleAsk(e?: FormEvent, preset?: string) {
    e?.preventDefault();
    const q = (preset ?? question).trim();
    if (!q || loading) return;
    if (preset) setQuestion(preset);
    setTab('overview');
    setSurface('dashboard');
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.query(q, mode);
      setResult(res);
      refreshMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Query failed.');
    } finally {
      setLoading(false);
    }
  }

  async function handleArxivSearch(e?: FormEvent) {
    e?.preventDefault();
    const q = arxivQuery.trim();
    if (!q || arxivLoading) return;
    setArxivLoading(true);
    setArxivSearched(true);
    setArxivError(null);
    try {
      const res = await api.discover(q);
      if (res.error) setArxivError(res.error);
      setArxivResults(res.results || []);
    } catch (err) {
      setArxivError(err instanceof Error ? err.message : 'arXiv search failed.');
    } finally {
      setArxivLoading(false);
    }
  }

  if (surface === 'landing') {
    return (
      <LandingPage
        health={health}
        papers={papers}
        sectionCount={sectionCount}
        onEnterDashboard={(view) => enterDashboard(view ?? 'overview')}
      />
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.32, ease: 'easeOut' }}
      className="min-h-screen bg-paper text-ink flex flex-col lab-grid"
    >
      {/* Top Research Control Room bar */}
      <header className="sticky top-0 z-30 h-16 border-b border-ink bg-paper/95">
        <div className="max-w-7xl mx-auto h-full px-5 md:px-10 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <button
              type="button"
              onClick={() => setSurface('landing')}
              className="inline-flex items-center gap-2 text-left shrink-0 group"
              title="Back to Research Engine"
            >
              <BrandMark compact />
              <span className="hidden sm:inline font-mono text-[10px] uppercase tracking-[0.14em] text-muted group-hover:text-signal transition-colors">
                / WORKSPACE
              </span>
            </button>
          </div>

          {/* Compact desktop nav */}
          <nav className="hidden md:flex items-center gap-5 h-full">
            {NAV_ITEMS.map(({ id, label }) => {
              const active = tab === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setTab(id)}
                  className={`h-full inline-flex items-center text-[12px] font-mono uppercase tracking-[0.1em] border-b-2 transition-colors ${
                    active
                      ? 'border-signal text-ink font-medium'
                      : 'border-transparent text-muted hover:text-ink'
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </nav>

          {/* Compact right status + Engine return */}
          <div className="flex items-center gap-4">
            <div className="hidden lg:inline-flex items-center gap-2 text-[11px] font-mono text-graphite tabular-nums">
              <span
                className={`w-2 h-2 rounded-full inline-block ${
                  health?.status === 'ok' ? 'bg-forest' : 'bg-signal'
                }`}
              />
              <span>{health?.qdrant.points_count?.toLocaleString() ?? '—'} vec</span>
              <span className="text-rule">|</span>
              <span className="text-muted">
                {health?.gemini_configured ? health.gemini_model : 'No key'}
              </span>
            </div>

            <button
              type="button"
              onClick={() => setSurface('landing')}
              className="hidden md:inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-[0.1em] text-graphite hover:text-signal transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Engine
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-1.5 border border-ink text-ink bg-surface"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile navigation drawer */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 md:hidden flex">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileMenuOpen(false)}
              className="fixed inset-0 bg-ink/40"
            />
            <motion.div
              initial={{ x: -240 }}
              animate={{ x: 0 }}
              exit={{ x: -240 }}
              transition={{ duration: 0.2 }}
              className="relative z-10 w-60 bg-surface border-r border-ink flex flex-col h-full"
            >
              <div className="h-16 px-5 border-b border-rule flex items-center justify-between">
                <BrandMark compact />
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close menu"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <nav className="flex-1 p-4 space-y-1">
                {NAV_ITEMS.map(({ id, label }) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      setTab(id);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full text-left px-3 py-2.5 text-[12px] font-mono uppercase tracking-[0.1em] border-l-2 ${
                      tab === id
                        ? 'border-signal bg-paper text-ink font-medium'
                        : 'border-transparent text-graphite'
                    }`}
                  >
                    {label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => {
                    setSurface('landing');
                    setMobileMenuOpen(false);
                  }}
                  className="w-full text-left px-3 py-2.5 text-[12px] font-mono uppercase tracking-[0.1em] text-muted border-t border-rule mt-4 pt-4"
                >
                  ← Back to Engine
                </button>
              </nav>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-5 md:px-10 py-10 md:py-14 space-y-10">
        {error && (() => {
          const parsedErr = formatErrorDisplay(error);
          return (
            <div className="px-5 py-4 border-l-2 border-signal border-y border-r border-rule bg-surface space-y-1.5">
              <div className="flex items-center justify-between gap-4">
                <div className="text-[11px] font-mono uppercase tracking-[0.12em] text-signal font-medium">
                  {parsedErr.title}
                </div>
                <button
                  type="button"
                  onClick={() => setError(null)}
                  className="text-[11px] font-mono text-muted hover:text-ink"
                >
                  Dismiss
                </button>
              </div>
              <p className="text-[13px] text-ink leading-relaxed">{parsedErr.message}</p>
              {parsedErr.isQuota && (
                <details className="pt-1">
                  <summary className="text-[11px] font-mono text-muted cursor-pointer hover:text-ink">
                    Technical details
                  </summary>
                  <pre className="mt-2 p-2.5 bg-paper border border-rule text-[10px] font-mono text-graphite overflow-x-auto whitespace-pre-wrap break-words">
                    {error}
                  </pre>
                </details>
              )}
            </div>
          );
        })()}

        <AnimatePresence mode="wait">
          <motion.div
            key={tab}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            className="space-y-10"
          >
            {tab === 'overview' && (
              <>
                {/* Centered editorial control-room composer */}
                <section className="max-w-4xl mx-auto space-y-7 pt-2">
                  <div className="text-center space-y-3">
                    <div className="text-[11px] font-mono uppercase tracking-[0.16em] text-signal">
                      RESEARCHPILOT / WORKSPACE
                    </div>
                    <h1 className="font-display text-4xl sm:text-6xl font-bold tracking-[-0.04em] leading-[0.98] text-ink">
                      What are we investigating?
                    </h1>
                  </div>

                  <form
                    onSubmit={handleAsk}
                    className="bg-surface border border-ink p-5 md:p-6 space-y-5"
                  >
                    <textarea
                      rows={2}
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          handleAsk();
                        }
                      }}
                      placeholder="Ask a question, compare ideas, or explore a research direction..."
                      className="w-full resize-none bg-transparent focus:outline-none text-[17px] md:text-[19px] leading-snug text-ink placeholder:text-muted"
                    />

                    {/* Instrument mode switches + submit */}
                    <div className="pt-4 border-t border-rule flex flex-wrap items-center justify-between gap-4">
                      <div className="grid grid-cols-2 border border-ink bg-paper">
                        <button
                          type="button"
                          onClick={() => setMode('plain_rag')}
                          className={`px-4 py-2.5 text-left transition-colors ${
                            mode === 'plain_rag'
                              ? 'bg-ink text-white'
                              : 'text-ink hover:bg-stone'
                          }`}
                        >
                          <div className="text-[10px] font-mono uppercase tracking-[0.12em] opacity-70">
                            01 / Instrument
                          </div>
                          <div className="text-[12px] font-mono font-medium tracking-[0.06em]">
                            PLAIN RAG
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() => setMode('agentic')}
                          className={`px-4 py-2.5 text-left border-l border-ink transition-colors ${
                            mode === 'agentic'
                              ? 'bg-ink text-white'
                              : 'text-ink hover:bg-stone'
                          }`}
                        >
                          <div className="text-[10px] font-mono uppercase tracking-[0.12em] opacity-70">
                            02 / Instrument
                          </div>
                          <div className="text-[12px] font-mono font-medium tracking-[0.06em] flex items-center gap-1.5">
                            {mode === 'agentic' && (
                              <span className="w-1.5 h-1.5 rounded-full bg-signal inline-block" />
                            )}
                            AGENTIC RAG
                          </div>
                        </button>
                      </div>

                      <button
                        type="submit"
                        disabled={loading || !question.trim()}
                        className="inline-flex items-center gap-2.5 bg-ink text-white px-7 py-3.5 text-[12px] font-mono uppercase tracking-[0.12em] hover:bg-signal disabled:opacity-35 transition-colors"
                      >
                        {loading ? (
                          <>
                            <Loader2 className="w-4 h-4 animate-spin" />
                            Investigating
                          </>
                        ) : (
                          <>
                            Investigate
                            <ArrowRight className="w-4 h-4" />
                          </>
                        )}
                      </button>
                    </div>
                  </form>

                  {/* Preset prompts */}
                  <div className="flex flex-wrap justify-center gap-x-6 gap-y-2 text-[12px] text-graphite">
                    {EXAMPLE_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => handleAsk(undefined, q)}
                        className="hover:text-ink border-b border-transparent hover:border-signal pb-0.5 transition-colors"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </section>

                {/* Live-data 5-stage Research Activity Instrument */}
                <section className="space-y-2">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.14em] text-muted">
                    <span>Execution Instrument</span>
                    <span>
                      {loading
                        ? 'Awaiting real backend state'
                        : result
                          ? `Last run: ${result.trace.trace_id}`
                          : 'Idle — ready to run'}
                    </span>
                  </div>
                  <PipelineInstrument
                    loading={loading}
                    mode={mode}
                    trace={result?.trace ?? null}
                  />
                </section>

                {/* Publication-grade Research Output */}
                {result && !loading && (
                  <section className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
                    {/* Answer column */}
                    <article className="lg:col-span-7 bg-surface border border-ink">
                      <div className="px-6 py-4 border-b border-ink flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
                            {result.mode === 'agentic' ? 'Agentic Output' : 'Plain RAG Output'}
                          </span>
                          <EvidenceStatusBadge
                            insufficient={result.insufficient_evidence}
                            limitations={result.limitations}
                          />
                        </div>
                        <span className="text-[11px] font-mono text-muted tabular-nums">
                          {(result.trace.duration_ms / 1000).toFixed(2)}s ·{' '}
                          {result.trace.tokens.total_tokens.toLocaleString()} tok
                        </span>
                      </div>

                      <div className="px-6 md:px-9 py-8">
                        <div className="editorial-prose">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {result.answer}
                          </ReactMarkdown>
                        </div>

                        {result.limitations && (
                          <div
                            className={`mt-6 px-4 py-3 border-l-2 bg-paper text-[13px] leading-relaxed ${
                              result.insufficient_evidence
                                ? 'border-signal text-ink'
                                : 'border-ochre text-graphite'
                            }`}
                          >
                            <strong className="font-mono text-[10px] uppercase tracking-[0.1em] block mb-1">
                              {result.insufficient_evidence
                                ? 'Evidence Gap'
                                : 'Partial Coverage Note'}
                            </strong>
                            {result.limitations}
                          </div>
                        )}
                      </div>
                    </article>

                    {/* Integrated Evidence column */}
                    <aside className="lg:col-span-5 space-y-4">
                      <div className="text-[10px] font-mono uppercase tracking-[0.14em] text-muted">
                        Integrated Evidence & Citations
                      </div>
                      <CitationPanel
                        citations={result.citations}
                        evidence={result.evidence}
                        discovered={result.discovered_papers}
                      />
                    </aside>

                    {/* Full expandable trace */}
                    <div className="lg:col-span-12">
                      <ExecutionTimeline trace={result.trace} defaultExpanded={true} />
                    </div>
                  </section>
                )}

                {/* Editorial typographic metrics strip (NO boxed cards) */}
                <section className="border-y border-ink py-8 grid grid-cols-2 lg:grid-cols-4 gap-8 bg-paper/80">
                  {[
                    { value: (health?.papers_total ?? papers.length).toLocaleString(), label: 'PAPERS' },
                    { value: sectionCount > 0 ? sectionCount.toLocaleString() : '—', label: 'SECTIONS' },
                    { value: (health?.qdrant.points_count ?? 0).toLocaleString(), label: 'INDEXED CHUNKS' },
                    { value: '2', label: 'RESEARCH MODES' },
                  ].map((m) => (
                    <div key={m.label} className="space-y-1.5">
                      <div className="font-display text-4xl sm:text-5xl font-bold tracking-[-0.04em] text-ink tabular-nums">
                        {m.value}
                      </div>
                      <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-[0.14em] text-muted">
                        <span className="w-4 h-px bg-signal" />
                        {m.label}
                      </div>
                    </div>
                  ))}
                </section>

                {/* Recent history ledger */}
                {traces.length > 0 && (
                  <section className="bg-surface border border-rule">
                    <div className="px-5 py-3.5 border-b border-ink flex items-center justify-between">
                      <span className="text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
                        Recent Investigations
                      </span>
                      <button
                        type="button"
                        onClick={() => setTab('traces')}
                        className="text-[11px] font-mono text-graphite hover:text-signal transition-colors"
                      >
                        All traces ({traces.length}) →
                      </button>
                    </div>
                    <div className="divide-y divide-rule">
                      {traces.slice(0, 5).map((t) => (
                        <button
                          key={t.trace_id}
                          type="button"
                          onClick={() => setTab('traces')}
                          className="w-full px-5 py-3.5 grid grid-cols-12 gap-4 items-center text-left hover:bg-paper transition-colors"
                        >
                          <div className="col-span-7 sm:col-span-6 min-w-0">
                            <div className="text-[13px] font-medium text-ink truncate">
                              {t.question}
                            </div>
                            <div className="text-[10px] font-mono text-muted mt-0.5">
                              {t.trace_id} · {t.intent || 'baseline'}
                            </div>
                          </div>
                          <div className="col-span-3 sm:col-span-2 text-[11px] font-mono uppercase tracking-[0.06em] text-graphite">
                            {t.mode === 'agentic' ? 'Agentic' : 'Plain'}
                          </div>
                          <div className="hidden sm:block sm:col-span-2 text-right font-mono text-[11px] text-muted tabular-nums">
                            {t.tool_calls_used}/{t.max_tool_calls} calls
                          </div>
                          <div className="col-span-2 text-right font-mono text-[11px] text-ink tabular-nums">
                            {(t.duration_ms / 1000).toFixed(2)}s
                          </div>
                        </button>
                      ))}
                    </div>
                  </section>
                )}
              </>
            )}

            {tab === 'papers' && (
              <div className="space-y-6">
                <div className="pb-5 border-b border-ink">
                  <div className="text-[11px] font-mono uppercase tracking-[0.14em] text-signal">
                    Indexed Corpus
                  </div>
                  <h1 className="mt-1 font-display text-4xl font-bold tracking-[-0.035em] text-ink">
                    Paper library
                  </h1>
                </div>
                <PaperLibrary papers={papers} />
              </div>
            )}

            {tab === 'arxiv' && (
              <div className="space-y-6">
                <div className="pb-5 border-b border-ink">
                  <div className="text-[11px] font-mono uppercase tracking-[0.14em] text-signal">
                    External Discovery
                  </div>
                  <h1 className="mt-1 font-display text-4xl font-bold tracking-[-0.035em] text-ink">
                    arXiv search
                  </h1>
                </div>

                <form
                  onSubmit={handleArxivSearch}
                  className="bg-surface border border-ink p-4 flex flex-col sm:flex-row gap-3"
                >
                  <input
                    value={arxivQuery}
                    onChange={(e) => setArxivQuery(e.target.value)}
                    placeholder="Search live arXiv preprints (e.g., agentic RAG memory 2025)..."
                    className="flex-1 bg-paper border border-rule focus:border-ink focus:outline-none px-4 py-2.5 text-[14px] text-ink placeholder:text-muted"
                  />
                  <button
                    type="submit"
                    disabled={arxivLoading || !arxivQuery.trim()}
                    className="inline-flex items-center justify-center gap-2 bg-ink text-white px-6 py-2.5 text-[12px] font-mono uppercase tracking-[0.1em] hover:bg-signal disabled:opacity-40 transition-colors"
                  >
                    {arxivLoading ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        Searching
                      </>
                    ) : (
                      'Search arXiv'
                    )}
                  </button>
                </form>

                {arxivError && (
                  <div className="px-4 py-3 border border-signal bg-surface text-[12px] font-mono text-signal">
                    {arxivError}
                  </div>
                )}

                <CitationPanel
                  citations={[]}
                  evidence={[]}
                  discovered={arxivResults}
                  emptyMessage={
                    arxivSearched
                      ? 'No papers matched that arXiv query.'
                      : 'Enter a topic above to search live preprints via the official arXiv API.'
                  }
                />
              </div>
            )}

            {tab === 'evaluation' && (
              <div className="space-y-6">
                <div className="pb-5 border-b border-ink">
                  <div className="text-[11px] font-mono uppercase tracking-[0.14em] text-signal">
                    Measured Benchmark
                  </div>
                  <h1 className="mt-1 font-display text-4xl font-bold tracking-[-0.035em] text-ink">
                    Evaluation
                  </h1>
                </div>
                <EvaluationView data={evaluation} />
              </div>
            )}

            {tab === 'traces' && (
              <div className="space-y-6">
                <div className="pb-5 border-b border-ink flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-[0.14em] text-signal">
                      Audit Ledger
                    </div>
                    <h1 className="mt-1 font-display text-4xl font-bold tracking-[-0.035em] text-ink">
                      Execution traces
                    </h1>
                  </div>
                  <div className="inline-flex border border-ink bg-surface">
                    {(
                      [
                        ['all', `All (${traces.length})`],
                        ['agentic', 'Agentic'],
                        ['plain_rag', 'Plain'],
                      ] as const
                    ).map(([val, label], i) => (
                      <button
                        key={val}
                        type="button"
                        onClick={() => setTraceFilter(val)}
                        className={`px-3.5 py-1.5 text-[11px] font-mono uppercase tracking-[0.08em] transition-colors ${
                          i > 0 ? 'border-l border-ink' : ''
                        } ${
                          traceFilter === val ? 'bg-ink text-white' : 'text-ink hover:bg-paper'
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                {filteredTraces.length === 0 ? (
                  <div className="border border-rule bg-surface px-6 py-10 text-[13px] font-mono text-muted">
                    No execution traces recorded for this filter yet.
                  </div>
                ) : (
                  <div className="space-y-6">
                    {filteredTraces.map((t, idx) => (
                      <div key={t.trace_id} className="space-y-2">
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <div className="text-[14px] font-medium text-ink">{t.question}</div>
                          <span className="text-[11px] font-mono uppercase tracking-[0.08em] text-muted">
                            {t.mode === 'agentic' ? 'Agentic RAG' : 'Plain RAG'}
                          </span>
                        </div>
                        <ExecutionTimeline trace={t} defaultExpanded={idx === 0} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </main>
    </motion.div>
  );
}
