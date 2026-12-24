import { useEffect, useRef, useState } from 'react';
import { motion, useInView } from 'framer-motion';
import { ArrowRight } from 'lucide-react';

/** Restrained scroll-triggered integer counter respecting reduced motion. */
function AnimatedCounter({ value, suffix = '' }: { value: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement | null>(null);
  const inView = useInView(ref, { once: true, margin: '-80px' });
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    if (!inView) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced || value <= 0) {
      setDisplay(value);
      return;
    }
    const duration = 850;
    const start = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(Math.round(eased * value));
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [inView, value]);

  return (
    <span ref={ref} className="tabular-nums">
      {display.toLocaleString()}
      {suffix}
    </span>
  );
}

/** 01: Geometric question mark morphing into a connected research node constellation. */
function QuestionMorph() {
  const ref = useRef<HTMLDivElement | null>(null);
  const inView = useInView(ref, { once: true, margin: '-120px' });

  const qNodes = [
    { x: 112, y: 82 },
    { x: 152, y: 54 },
    { x: 204, y: 62 },
    { x: 226, y: 108 },
    { x: 196, y: 150 },
    { x: 162, y: 178 },
    { x: 162, y: 222 },
    { x: 162, y: 266 },
  ];
  const networkNodes = [
    { x: 74, y: 112 },
    { x: 140, y: 52 },
    { x: 248, y: 78 },
    { x: 274, y: 166 },
    { x: 212, y: 248 },
    { x: 120, y: 240 },
    { x: 166, y: 150 },
    { x: 220, y: 142 },
  ];
  const links = [
    [0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 0],
    [6, 0], [6, 1], [6, 5], [6, 7], [7, 2], [7, 3], [7, 4],
  ];

  return (
    <div ref={ref} className="border border-rule bg-surface p-6 md:p-8">
      <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.12em] text-muted pb-3 border-b border-rule">
        <span>Transform / 01</span>
        <span>{inView ? 'Query → Network' : 'Initial Query'}</span>
      </div>
      <svg viewBox="0 0 340 310" className="w-full h-auto mt-2" aria-hidden="true">
        {links.map(([a, b], i) => (
          <motion.path
            key={i}
            d={`M ${networkNodes[a].x} ${networkNodes[a].y} L ${networkNodes[b].x} ${networkNodes[b].y}`}
            initial={{ opacity: 0 }}
            animate={
              inView
                ? { opacity: i === 6 || i === 10 ? 0.85 : 0.35 }
                : { opacity: 0 }
            }
            transition={{ duration: 0.65, delay: 0.35 + i * 0.04 }}
            fill="none"
            stroke={i === 6 || i === 10 ? '#E53935' : '#171717'}
            strokeWidth={i === 6 || i === 10 ? 1.5 : 1}
          />
        ))}
        {qNodes.map((start, i) => {
          const end = networkNodes[i];
          const isHot = i === 6 || i === 2;
          return (
            <motion.circle
              key={i}
              initial={{ cx: start.x, cy: start.y, r: i === 7 ? 7 : 5 }}
              animate={
                inView
                  ? { cx: end.x, cy: end.y, r: isHot ? 6.5 : 4.5 }
                  : { cx: start.x, cy: start.y, r: i === 7 ? 7 : 5 }
              }
              transition={{ duration: 0.95, delay: 0.12 + i * 0.03, ease: [0.22, 1, 0.36, 1] }}
              fill={isHot ? '#E53935' : '#171717'}
            />
          );
        })}
      </svg>
    </div>
  );
}

/** 02: Indexing scanner showing document fragments flowing into calibrated Qdrant slots. */
function IndexingScanner() {
  const ticks = Array.from({ length: 48 }, (_, i) => i);
  return (
    <div className="border border-rule bg-surface p-6 md:p-8 space-y-5 overflow-hidden relative">
      <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.12em] text-muted pb-3 border-b border-rule">
        <span>Pipeline / Docling → LangChain → Qdrant</span>
        <span className="text-signal">3072-D Vectors</span>
      </div>
      <div className="relative h-24 flex items-center gap-[3px]">
        {ticks.map((i) => {
          const h = 22 + ((i * 37) % 58);
          const hot = i % 11 === 4;
          return (
            <motion.div
              key={i}
              initial={{ scaleY: 0.25, opacity: 0.35 }}
              whileInView={{ scaleY: 1, opacity: 1 }}
              viewport={{ once: true, margin: '-80px' }}
              transition={{ duration: 0.45, delay: (i % 16) * 0.03 }}
              className={`flex-1 origin-bottom ${hot ? 'bg-signal' : 'bg-ink/80'}`}
              style={{ height: `${h}%` }}
            />
          );
        })}
        {/* Calibrated sweeping red index cursor */}
        <motion.div
          animate={{ x: ['0%', '100%', '0%'] }}
          transition={{ duration: 9, repeat: Infinity, ease: 'linear' }}
          className="pointer-events-none absolute top-0 bottom-0 left-0 w-px bg-signal"
        />
      </div>
      <div className="flex justify-between text-[10px] font-mono text-muted">
        <span>PDF INGEST</span>
        <span>HEADINGS & TABLES</span>
        <span>SEMANTIC CHUNKS</span>
        <span>PERSISTENT QDRANT</span>
      </div>
    </div>
  );
}

interface StorySectionsProps {
  papersCount: number;
  sectionsCount: number;
  chunksCount: number;
  onEnterLab: () => void;
}

export function StorySections({
  papersCount,
  sectionsCount,
  chunksCount,
  onEnterLab,
}: StorySectionsProps) {
  const reasoningSteps = [
    { num: '01', label: 'Question', detail: 'Classify intent & plan routing' },
    { num: '02', label: 'Retrieve', detail: 'search_index · read_section' },
    { num: '03', label: 'Evaluate', detail: 'Grade evidence sufficiency' },
    { num: '04', label: 'Search Further', detail: '1 rewrite · search_arxiv (≤5 calls)' },
    { num: '05', label: 'Synthesize', detail: 'Validated citations & trace' },
  ];

  return (
    <div className="bg-paper">
      {/* 01 — THE QUESTION */}
      <section className="max-w-7xl mx-auto px-6 md:px-10 py-24 md:py-32 border-b border-rule">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-100px' }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-7 space-y-6"
          >
            <div className="text-[11px] font-mono uppercase tracking-[0.16em] text-signal">
              01 — The Question
            </div>
            <h2 className="font-display text-4xl sm:text-6xl font-bold tracking-[-0.035em] leading-[0.98] text-ink">
              Every discovery
              <br />
              begins with
              <br />
              a question.
            </h2>
            <p className="text-[15px] text-graphite max-w-md leading-relaxed">
              Keyword search breaks down when meaning spans multiple papers, tables, or dates.
              ResearchPilot decomposes intent before deciding where to look.
            </p>
          </motion.div>
          <div className="lg:col-span-5">
            <QuestionMorph />
          </div>
        </div>
      </section>

      {/* 02 — THE SEARCH */}
      <section className="max-w-7xl mx-auto px-6 md:px-10 py-24 md:py-32 border-b border-rule space-y-12">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-100px' }}
            transition={{ duration: 0.4 }}
            className="lg:col-span-5 space-y-3"
          >
            <div className="text-[11px] font-mono uppercase tracking-[0.16em] text-signal">
              02 — The Search
            </div>
            <h2 className="font-display text-4xl sm:text-5xl font-bold tracking-[-0.035em] leading-[1.0] text-ink">
              Indexed for precision, not just recall.
            </h2>
          </motion.div>

          <div className="lg:col-span-7 grid grid-cols-3 border-t border-ink pt-5 gap-4">
            <div>
              <div className="font-display text-3xl sm:text-5xl font-bold tracking-[-0.04em] text-ink">
                <AnimatedCounter value={papersCount} />
              </div>
              <div className="mt-1 text-[11px] font-mono uppercase tracking-[0.12em] text-muted">
                Papers
              </div>
            </div>
            <div>
              <div className="font-display text-3xl sm:text-5xl font-bold tracking-[-0.04em] text-ink">
                <AnimatedCounter value={sectionsCount} />
              </div>
              <div className="mt-1 text-[11px] font-mono uppercase tracking-[0.12em] text-muted">
                Sections
              </div>
            </div>
            <div>
              <div className="font-display text-3xl sm:text-5xl font-bold tracking-[-0.04em] text-ink">
                <AnimatedCounter value={chunksCount} />
              </div>
              <div className="mt-1 text-[11px] font-mono uppercase tracking-[0.12em] text-muted">
                Chunks
              </div>
            </div>
          </div>
        </div>

        <IndexingScanner />
      </section>

      {/* 03 — THE REASONING */}
      <section className="max-w-7xl mx-auto px-6 md:px-10 py-24 md:py-32 border-b border-rule space-y-12">
        <div className="max-w-2xl space-y-3">
          <div className="text-[11px] font-mono uppercase tracking-[0.16em] text-signal">
            03 — The Reasoning
          </div>
          <h2 className="font-display text-4xl sm:text-5xl font-bold tracking-[-0.035em] leading-[1.0] text-ink">
            A bounded LangGraph decision loop.
          </h2>
          <p className="text-[15px] text-graphite leading-relaxed">
            Every step is explicit, graded, and persisted to SQLite. Maximum five tool calls and
            one query rewrite — enforced in code, not just prompts.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-5 border-y border-ink bg-surface divide-y md:divide-y-0 md:divide-x divide-rule">
          {reasoningSteps.map((s, idx) => (
            <motion.div
              key={s.num}
              initial={{ opacity: 0, y: 14 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: '-60px' }}
              transition={{ duration: 0.35, delay: idx * 0.08 }}
              className="p-6 space-y-3 relative"
            >
              <div className="flex items-center justify-between text-[11px] font-mono">
                <span className={idx === 3 ? 'text-signal font-medium' : 'text-muted'}>
                  {s.num}
                </span>
                {idx < reasoningSteps.length - 1 && (
                  <span className="text-muted hidden md:inline">→</span>
                )}
              </div>
              <div className="font-display text-lg font-semibold tracking-[-0.02em] text-ink">
                {s.label}
              </div>
              <div className="text-[12px] font-mono text-graphite leading-relaxed">
                {s.detail}
              </div>
            </motion.div>
          ))}
        </div>
      </section>

      {/* 04 — THE DISCOVERY */}
      <section className="max-w-7xl mx-auto px-6 md:px-10 py-24 md:py-32 space-y-12">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
          <div className="lg:col-span-5 space-y-5">
            <div className="text-[11px] font-mono uppercase tracking-[0.16em] text-signal">
              04 — The Discovery
            </div>
            <h2 className="font-display text-4xl sm:text-6xl font-bold tracking-[-0.035em] leading-[0.98] text-ink">
              Don&apos;t just find papers.
              <br />
              <span className="text-signal">Find the answer.</span>
            </h2>
            <p className="text-[14px] text-graphite leading-relaxed">
              Every synthesized claim maps back to a validated bracketed reference from your local
              index, a full Docling section, or a live arXiv paper URL.
            </p>
            <div className="pt-2">
              <button
                type="button"
                onClick={onEnterLab}
                className="inline-flex items-center gap-2.5 bg-ink text-white px-7 py-4 text-[13px] font-mono uppercase tracking-[0.1em] hover:bg-signal transition-colors"
              >
                Enter the Lab
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-80px' }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-7 border border-ink bg-surface"
          >
            <div className="px-6 py-3 border-b border-rule bg-paper flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.12em]">
              <span className="text-ink">Illustrative Output Specimen</span>
              <span className="text-forest">● Supported</span>
            </div>
            <div className="p-6 md:p-8 space-y-4 text-[15px] leading-[1.75] text-ink">
              <motion.p
                initial={{ opacity: 0, x: -6 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.35, delay: 0.1 }}
              >
                Self-RAG embeds an internal critic that emits reflection tokens to evaluate
                retrieval relevance during generation{' '}
                <span className="font-mono text-[12px] text-signal font-medium">[S1]</span>.
              </motion.p>
              <motion.p
                initial={{ opacity: 0, x: -6 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.35, delay: 0.25 }}
              >
                CRAG instead applies a lightweight external retrieval evaluator and triggers
                corrective web search when local documents score as incorrect or ambiguous{' '}
                <span className="font-mono text-[12px] text-signal font-medium">[S2]</span>.
              </motion.p>
              <motion.div
                initial={{ opacity: 0 }}
                whileInView={{ opacity: 1 }}
                viewport={{ once: true }}
                transition={{ duration: 0.35, delay: 0.4 }}
                className="pt-4 border-t border-rule grid grid-cols-1 sm:grid-cols-2 gap-3 text-[11px] font-mono text-graphite"
              >
                <div>
                  <span className="text-signal">[S1]</span> arxiv_2310_11511 · A.1 Reflection Tokens
                </div>
                <div>
                  <span className="text-signal">[S2]</span> arxiv_2401_15884 · 4.2 Retrieval Evaluator
                </div>
              </motion.div>
            </div>
          </motion.div>
        </div>
      </section>
    </div>
  );
}
