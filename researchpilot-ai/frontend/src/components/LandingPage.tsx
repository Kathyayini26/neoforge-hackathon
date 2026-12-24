import { useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowDown, ArrowRight } from 'lucide-react';
import { BrandMark } from './BrandMark';
import { DiscoveryNetwork } from './DiscoveryNetwork';
import { ResearchConstellation } from './ResearchConstellation';
import { StorySections } from './StorySections';
import type { HealthStatus, PaperRecord } from '../types';

interface LandingPageProps {
  health: HealthStatus | null;
  papers: PaperRecord[];
  sectionCount: number;
  onEnterDashboard: (view?: 'overview' | 'papers' | 'evaluation') => void;
}

export function LandingPage({
  health,
  papers,
  sectionCount,
  onEnterDashboard,
}: LandingPageProps) {
  const [expanding, setExpanding] = useState(false);

  const papersCount = health?.papers_total ?? (papers.length || 30);
  const chunksCount = health?.qdrant.points_count ?? 4006;

  function triggerEnterLab(target: 'overview' | 'papers' | 'evaluation' = 'overview') {
    if (expanding) return;
    setExpanding(true);
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.setTimeout(
      () => {
        onEnterDashboard(target);
      },
      reduced ? 60 : 620,
    );
  }

  return (
    <div className="min-h-screen bg-paper text-ink relative">
      {/* Compact minimal header */}
      <header className="fixed top-0 inset-x-0 z-30 h-16 px-6 md:px-10 flex items-center justify-between bg-paper/90 border-b border-rule/80">
        <button
          type="button"
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          className="text-left"
        >
          <BrandMark />
        </button>

        <nav className="flex items-center gap-6 md:gap-8 text-[12px] font-mono uppercase tracking-[0.1em] text-graphite">
          <a href="#discovery-network" className="hidden sm:inline hover:text-ink transition-colors">
            Network
          </a>
          <button
            type="button"
            onClick={() => triggerEnterLab('evaluation')}
            className="hidden sm:inline hover:text-ink transition-colors"
          >
            Eval
          </button>
          <button
            type="button"
            onClick={() => triggerEnterLab('overview')}
            className="text-ink border-b border-ink pb-0.5 hover:border-signal hover:text-signal transition-colors"
          >
            Lab →
          </button>
        </nav>
      </header>

      {/* 1. OPENING SCENE — THE RESEARCH ENGINE */}
      <section className="relative min-h-screen pt-16 flex flex-col justify-between overflow-hidden lab-grid">
        <ResearchConstellation expanding={expanding} />

        {/* Foreground editorial typography */}
        <motion.div
          animate={expanding ? { opacity: 0, scale: 1.09 } : { opacity: 1, scale: 1 }}
          transition={{ duration: 0.52, ease: [0.22, 1, 0.36, 1] }}
          className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-6 md:px-10 flex flex-col justify-center py-12"
        >
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="inline-flex items-center gap-2.5 text-[11px] font-mono uppercase tracking-[0.16em] text-graphite mb-8 w-fit px-3 py-1.5 bg-paper/90 border border-rule"
          >
            <motion.span
              animate={{ opacity: [1, 0.25, 1] }}
              transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
              className="w-2 h-2 rounded-full bg-signal inline-block"
            />
            RESEARCHPILOT AI / SYSTEM ONLINE
          </motion.div>

          <h1 className="font-display font-bold uppercase tracking-[-0.045em] leading-[0.88] text-[clamp(3.3rem,10.2vw,8.6rem)] text-ink max-w-5xl">
            <motion.span
              initial={{ opacity: 0, y: 26 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
              className="block"
            >
              RESEARCH
            </motion.span>
            <motion.span
              initial={{ opacity: 0, y: 26 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.2, ease: [0.22, 1, 0.36, 1] }}
              className="block"
            >
              IS NOT
            </motion.span>
            <motion.span
              initial={{ opacity: 0, y: 26 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.32, ease: [0.22, 1, 0.36, 1] }}
              className="block text-signal"
            >
              LINEAR.
            </motion.span>
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.48 }}
            className="mt-8 text-[17px] md:text-[20px] text-ink/85 max-w-lg leading-snug bg-paper/75 pr-4 py-1"
          >
            Find the evidence. Follow the connections. Discover what matters.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.6 }}
            className="mt-10 flex flex-wrap items-center gap-6"
          >
            <button
              type="button"
              onClick={() => triggerEnterLab('overview')}
              className="inline-flex items-center gap-3 bg-ink text-white px-7 py-4 text-[13px] font-mono uppercase tracking-[0.12em] hover:bg-signal transition-colors"
            >
              ENTER THE LAB
              <ArrowRight className="w-4 h-4" />
            </button>

            <a
              href="#discovery-network"
              className="inline-flex items-center gap-2 text-[12px] font-mono uppercase tracking-[0.12em] text-ink border-b border-ink pb-1 hover:border-signal hover:text-signal transition-colors bg-paper/80 px-1"
            >
              EXPLORE THE SYSTEM
              <ArrowDown className="w-3.5 h-3.5" />
            </a>
          </motion.div>
        </motion.div>

        {/* Bottom technical readout strip */}
        <motion.div
          animate={expanding ? { opacity: 0 } : { opacity: 1 }}
          transition={{ duration: 0.3 }}
          className="relative z-10 border-t border-rule bg-paper/90"
        >
          <div className="max-w-7xl mx-auto px-6 md:px-10 py-4 flex flex-wrap items-center justify-between gap-4 text-[11px] font-mono uppercase tracking-[0.12em] text-graphite tabular-nums">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
              <span>{papersCount} PAPERS</span>
              <span className="text-signal">·</span>
              <span>{chunksCount.toLocaleString()} CHUNKS</span>
              <span className="text-signal">·</span>
              <span>LANGGRAPH AGENT</span>
            </div>
            <span className="text-muted">Move pointer to interact · Click Enter the Lab</span>
          </div>
        </motion.div>
      </section>

      {/* 2. INTERACTIVE RESEARCH VISUALISATION */}
      <DiscoveryNetwork
        papers={papers}
        onOpenPapers={() => triggerEnterLab('papers')}
      />

      {/* 3. FOUR SCROLL-BASED STORYTELLING SECTIONS */}
      <StorySections
        papersCount={papersCount}
        sectionsCount={sectionCount || 996}
        chunksCount={chunksCount}
        onEnterLab={() => triggerEnterLab('overview')}
      />

      <footer className="border-t border-ink bg-surface">
        <div className="max-w-7xl mx-auto px-6 md:px-10 py-7 flex flex-wrap items-center justify-between gap-4 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
          <BrandMark compact />
          <span>BMS NeoForge Hackathon · Case Study 3</span>
          <span>Docling · LangChain · Qdrant · LangGraph</span>
        </div>
      </footer>
    </div>
  );
}
