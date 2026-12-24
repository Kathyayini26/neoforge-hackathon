import { useMemo, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowUpRight, X } from 'lucide-react';
import type { PaperRecord } from '../types';

interface GraphNode {
  id: string;
  label: string;
  kind: 'paper' | 'topic';
  x: number;
  y: number;
  paper?: PaperRecord;
  degree: number;
}

interface GraphEdge {
  source: string;
  target: string;
  reason: string;
}

const TOPIC_RULES: Array<{ id: string; label: string; terms: string[] }> = [
  { id: 'topic_rag', label: 'RAG', terms: ['retrieval-augmented', 'retrieval augmented', 'rag'] },
  { id: 'topic_memory', label: 'Memory', terms: ['memory', 'episodic', 'long-term', 'memgpt', 'a-mem'] },
  { id: 'topic_eval', label: 'Evaluation', terms: ['evaluation', 'benchmark', 'factscore', 'ragas', 'ares', 'longmemeval'] },
  { id: 'topic_tools', label: 'Tools & APIs', terms: ['tool', 'api', 'react', 'gorilla', 'voyager'] },
  { id: 'topic_multi', label: 'Multi-Agent', terms: ['multi-agent', 'autogen', 'metagpt', 'collaborative'] },
  { id: 'topic_verify', label: 'Verification', terms: ['hallucination', 'verification', 'reflection', 'critique', 'corrective'] },
  { id: 'topic_graph', label: 'Structure', terms: ['graph', 'tree', 'raptor', 'hipporag', 'context'] },
];

export function DiscoveryNetwork({
  papers,
  onOpenPapers,
}: {
  papers: PaperRecord[];
  onOpenPapers: () => void;
}) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { nodes, edges, neighborMap } = useMemo(() => {
    const W = 900;
    const H = 560;
    const cx = W / 2;
    const cy = H / 2;

    const builtNodes: GraphNode[] = [];
    const builtEdges: GraphEdge[] = [];

    // Inner ring: real topic hubs
    TOPIC_RULES.forEach((topic, i) => {
      const angle = (i / TOPIC_RULES.length) * Math.PI * 2 - Math.PI / 2;
      const r = 112;
      builtNodes.push({
        id: topic.id,
        label: topic.label,
        kind: 'topic',
        x: cx + Math.cos(angle) * r,
        y: cy + Math.sin(angle) * r,
        degree: 0,
      });
    });

    // Outer orbital ring: real indexed papers from backend
    papers.forEach((paper, i) => {
      const angle = (i / Math.max(papers.length, 1)) * Math.PI * 2 - Math.PI / 2;
      const r = i % 2 === 0 ? 228 : 258;
      const shortTitle =
        paper.title.length > 26 ? `${paper.title.slice(0, 24)}…` : paper.title;
      builtNodes.push({
        id: paper.paper_id,
        label: shortTitle,
        kind: 'paper',
        x: cx + Math.cos(angle) * r,
        y: cy + Math.sin(angle) * r,
        paper,
        degree: 0,
      });

      const haystack = `${paper.title} ${paper.abstract}`.toLowerCase();
      for (const topic of TOPIC_RULES) {
        if (topic.terms.some((term) => haystack.includes(term))) {
          builtEdges.push({
            source: paper.paper_id,
            target: topic.id,
            reason: `Mentions ${topic.label}`,
          });
        }
      }
    });

    // Shared-author links strictly computed from actual arXiv author metadata
    for (let i = 0; i < papers.length; i++) {
      const aSet = new Set(papers[i].authors.map((a) => a.trim().toLowerCase()));
      for (let j = i + 1; j < papers.length; j++) {
        const shared = papers[j].authors.filter((a) => aSet.has(a.trim().toLowerCase()));
        if (shared.length > 0) {
          builtEdges.push({
            source: papers[i].paper_id,
            target: papers[j].paper_id,
            reason: `Shared author: ${shared[0]}`,
          });
        }
      }
    }

    const nMap = new Map<string, Set<string>>();
    const degMap = new Map<string, number>();
    for (const e of builtEdges) {
      if (!nMap.has(e.source)) nMap.set(e.source, new Set());
      if (!nMap.has(e.target)) nMap.set(e.target, new Set());
      nMap.get(e.source)!.add(e.target);
      nMap.get(e.target)!.add(e.source);
      degMap.set(e.source, (degMap.get(e.source) || 0) + 1);
      degMap.set(e.target, (degMap.get(e.target) || 0) + 1);
    }

    for (const n of builtNodes) {
      n.degree = degMap.get(n.id) || 0;
    }

    return { nodes: builtNodes, edges: builtEdges, neighborMap: nMap };
  }, [papers]);

  const activeId = selectedId ?? hoveredId;
  const activeNode = useMemo(
    () => nodes.find((n) => n.id === activeId) ?? null,
    [nodes, activeId],
  );
  const activeNeighbors = activeId ? neighborMap.get(activeId) ?? new Set<string>() : null;

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedId) ?? null,
    [nodes, selectedId],
  );

  const nodeById = useMemo(() => {
    const m = new Map<string, GraphNode>();
    nodes.forEach((n) => m.set(n.id, n));
    return m;
  }, [nodes]);

  const connectedList = useMemo(() => {
    if (!selectedId) return [];
    const ids = neighborMap.get(selectedId);
    if (!ids) return [];
    return Array.from(ids)
      .map((id) => nodeById.get(id))
      .filter((n): n is GraphNode => Boolean(n));
  }, [selectedId, neighborMap, nodeById]);

  return (
    <section
      id="discovery-network"
      className="scroll-mt-16 border-y border-ink bg-surface py-20 md:py-28"
    >
      <div className="max-w-7xl mx-auto px-6 md:px-10 space-y-10">
        {/* Header */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-end pb-8 border-b border-rule">
          <div className="lg:col-span-8 space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-[0.14em] text-signal">
              Interactive Corpus Instrument
            </div>
            <h2 className="font-display text-3xl sm:text-5xl font-bold tracking-[-0.035em] leading-[0.98] text-ink">
              BEYOND SEARCH.
              <br />
              INTO DISCOVERY.
            </h2>
          </div>
          <div className="lg:col-span-4 space-y-2 lg:text-right">
            <p className="text-[13px] text-graphite leading-relaxed">
              Hover or click any paper or concept node to trace live metadata links across the{' '}
              <span className="tabular-nums font-medium text-ink">{papers.length}</span> indexed
              arXiv papers.
            </p>
            <p className="text-[10px] font-mono uppercase tracking-[0.08em] text-muted">
              Note: Links reflect keyword & shared-author metadata — not verified citation edges.
            </p>
          </div>
        </div>

        {/* Interactive Graph + Detail Panel */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-8 border border-rule bg-paper relative overflow-hidden">
            {papers.length === 0 ? (
              <div className="h-[420px] flex items-center justify-center font-mono text-[12px] text-muted">
                Loading real corpus metadata from backend…
              </div>
            ) : (
              <svg
                viewBox="0 0 900 560"
                className="w-full h-auto block select-none"
                role="img"
                aria-label="Interactive network of indexed arXiv research papers and topic metadata"
              >
                {/* Calibrated orbital rings */}
                <g fill="none" stroke="#DFDCD3" strokeWidth="1">
                  <circle cx="450" cy="280" r="112" strokeDasharray="3 5" />
                  <circle cx="450" cy="280" r="228" />
                  <circle cx="450" cy="280" r="258" strokeOpacity="0.6" />
                </g>

                {/* Edges */}
                <g>
                  {edges.map((e, i) => {
                    const s = nodeById.get(e.source);
                    const t = nodeById.get(e.target);
                    if (!s || !t) return null;
                    const isHighlighted =
                      activeId != null && (e.source === activeId || e.target === activeId);
                    const isSubdued = activeId != null && !isHighlighted;
                    const isAuthorEdge = s.kind === 'paper' && t.kind === 'paper';

                    return (
                      <line
                        key={`${e.source}-${e.target}-${i}`}
                        x1={s.x}
                        y1={s.y}
                        x2={t.x}
                        y2={t.y}
                        stroke={
                          isHighlighted
                            ? '#E53935'
                            : isAuthorEdge
                              ? '#171717'
                              : '#C5C1B6'
                        }
                        strokeWidth={isHighlighted ? 1.6 : isAuthorEdge ? 1 : 0.7}
                        strokeOpacity={
                          isHighlighted ? 0.92 : isSubdued ? 0.08 : isAuthorEdge ? 0.3 : 0.35
                        }
                        style={{ transition: 'stroke-opacity 180ms ease, stroke 180ms ease' }}
                      />
                    );
                  })}
                </g>

                {/* Nodes */}
                {nodes.map((node) => {
                  const isActive = node.id === activeId;
                  const isNeighbor = activeNeighbors?.has(node.id) ?? false;
                  const isSubdued = activeId != null && !isActive && !isNeighbor;
                  const isTopic = node.kind === 'topic';
                  const radius = isTopic ? 7.5 : Math.min(8, 3.8 + node.degree * 0.65);

                  return (
                    <g
                      key={node.id}
                      transform={`translate(${node.x}, ${node.y})`}
                      onMouseEnter={() => setHoveredId(node.id)}
                      onMouseLeave={() => setHoveredId(null)}
                      onClick={() =>
                        setSelectedId((prev) => (prev === node.id ? null : node.id))
                      }
                      className="cursor-pointer"
                      style={{
                        opacity: isSubdued ? 0.18 : 1,
                        transition: 'opacity 180ms ease',
                      }}
                    >
                      {/* Hit area */}
                      <circle r="18" fill="transparent" />
                      {isActive && (
                        <circle
                          r={radius + 6}
                          fill="none"
                          stroke="#E53935"
                          strokeWidth="1.25"
                        />
                      )}
                      <circle
                        r={radius}
                        fill={
                          isActive
                            ? '#E53935'
                            : isTopic
                              ? '#171717'
                              : isNeighbor
                                ? '#E53935'
                                : '#FFFFFF'
                        }
                        stroke={isActive || isNeighbor ? '#E53935' : '#171717'}
                        strokeWidth={isTopic ? 0 : 1.25}
                      />
                      {(isTopic || isActive || isNeighbor) && (
                        <text
                          y={isTopic ? -14 : -13}
                          textAnchor="middle"
                          fontFamily={isTopic ? 'IBM Plex Mono, monospace' : 'Inter, sans-serif'}
                          fontSize={isTopic ? '10.5' : '9.5'}
                          fontWeight={isActive || isTopic ? 600 : 500}
                          fill="#171717"
                        >
                          {isTopic ? node.label.toUpperCase() : node.paper?.arxiv_id}
                        </text>
                      )}
                    </g>
                  );
                })}
              </svg>
            )}

            {/* Floating minimal hover bar */}
            <div className="px-4 py-2.5 border-t border-rule bg-surface flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
              <span className="text-ink truncate">
                {activeNode
                  ? activeNode.kind === 'paper'
                    ? `${activeNode.paper?.arxiv_id} — ${activeNode.paper?.title}`
                    : `TOPIC / ${activeNode.label.toUpperCase()} · ${activeNode.degree} linked papers`
                  : 'Hover or click a node to inspect live metadata connections'}
              </span>
              <span className="flex items-center gap-4 text-muted shrink-0">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-ink inline-block" /> Topic
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-surface border border-ink inline-block" />{' '}
                  Paper
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-signal inline-block" /> Active
                </span>
              </span>
            </div>
          </div>

          {/* Detail side panel */}
          <div className="lg:col-span-4 border border-rule bg-paper min-h-[340px] flex flex-col">
            <div className="px-5 py-3.5 border-b border-ink flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase tracking-[0.12em] font-medium text-ink">
                Node Inspector
              </span>
              {selectedId && (
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  className="text-muted hover:text-ink"
                  aria-label="Clear selection"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            <div className="p-5 flex-1">
              <AnimatePresence mode="wait">
                {selectedNode ? (
                  <motion.div
                    key={selectedNode.id}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.16 }}
                    className="space-y-4"
                  >
                    {selectedNode.kind === 'paper' && selectedNode.paper ? (
                      <>
                        <div className="text-[11px] font-mono text-signal uppercase tracking-[0.1em]">
                          {selectedNode.paper.paper_id} · {selectedNode.paper.year}
                        </div>
                        <h3 className="font-display text-lg font-semibold leading-snug text-ink">
                          {selectedNode.paper.title}
                        </h3>
                        <p className="text-[12px] text-muted">
                          {selectedNode.paper.authors.slice(0, 4).join(', ')}
                          {selectedNode.paper.authors.length > 4 ? ' et al.' : ''}
                        </p>
                        <div className="grid grid-cols-2 border-y border-rule py-2.5 text-[11px] font-mono tabular-nums">
                          <span>{selectedNode.paper.sections.length} sections</span>
                          <span className="text-right">
                            {selectedNode.paper.chunk_count} chunks
                          </span>
                        </div>
                        <p className="text-[13px] text-graphite leading-relaxed line-clamp-5">
                          {selectedNode.paper.abstract}
                        </p>
                        <div className="pt-1 flex flex-wrap gap-3">
                          <a
                            href={selectedNode.paper.arxiv_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-ink text-white text-[12px] font-medium hover:bg-signal transition-colors"
                          >
                            arXiv <ArrowUpRight className="w-3.5 h-3.5" />
                          </a>
                          <button
                            type="button"
                            onClick={onOpenPapers}
                            className="px-3.5 py-2 border border-ink text-[12px] font-medium text-ink hover:bg-ink hover:text-white transition-colors"
                          >
                            Inspect Sections
                          </button>
                        </div>
                      </>
                    ) : (
                      <>
                        <div className="text-[11px] font-mono text-signal uppercase tracking-[0.1em]">
                          Concept Metadata Cluster
                        </div>
                        <h3 className="font-display text-2xl font-bold text-ink">
                          {selectedNode.label}
                        </h3>
                        <p className="text-[13px] text-graphite">
                          Matched in title or abstract of{' '}
                          <strong className="text-ink tabular-nums">{connectedList.length}</strong>{' '}
                          indexed papers.
                        </p>
                        <div className="divide-y divide-rule border-t border-rule max-h-60 overflow-y-auto">
                          {connectedList.map((p) => (
                            <button
                              key={p.id}
                              type="button"
                              onClick={() => setSelectedId(p.id)}
                              className="w-full py-2.5 text-left text-[12px] text-ink hover:text-signal transition-colors"
                            >
                              <span className="font-mono text-[10px] text-muted mr-2">
                                {p.paper?.arxiv_id}
                              </span>
                              {p.paper?.title}
                            </button>
                          ))}
                        </div>
                      </>
                    )}
                  </motion.div>
                ) : (
                  <motion.div
                    key="empty"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="space-y-4 text-[13px] text-graphite"
                  >
                    <p className="leading-relaxed">
                      Select any node in the constellation to illuminate related papers and inspect
                      its real arXiv metadata, Docling section count, and Qdrant chunk footprint.
                    </p>
                    <div className="pt-3 border-t border-rule space-y-2 text-[11px] font-mono text-muted">
                      <div className="flex justify-between">
                        <span>Indexed Papers</span>
                        <span className="text-ink tabular-nums">{papers.length}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>Topic Hubs</span>
                        <span className="text-ink tabular-nums">{TOPIC_RULES.length}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>Metadata Edges</span>
                        <span className="text-ink tabular-nums">{edges.length}</span>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
