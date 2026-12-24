import { useMemo, useState } from 'react';
import { ExternalLink, Search, X } from 'lucide-react';
import { api } from '../api/client';
import type { PaperRecord } from '../types';

export function PaperLibrary({ papers }: { papers: PaperRecord[] }) {
  const [filter, setFilter] = useState('');
  const [selected, setSelected] = useState<PaperRecord | null>(null);
  const [sectionTitle, setSectionTitle] = useState('');
  const [sectionContent, setSectionContent] = useState('');
  const [loadingSection, setLoadingSection] = useState(false);

  const filtered = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return papers;
    return papers.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        p.paper_id.toLowerCase().includes(q) ||
        p.arxiv_id.toLowerCase().includes(q) ||
        p.authors.some((a) => a.toLowerCase().includes(q)),
    );
  }, [papers, filter]);

  async function openSection(paper: PaperRecord, secName: string) {
    setSelected(paper);
    setSectionTitle(secName);
    setLoadingSection(true);
    setSectionContent('');
    try {
      const res = await api.getSection(paper.paper_id, secName);
      setSectionContent(res.results?.[0]?.content || 'Empty section.');
    } catch (err) {
      setSectionContent(err instanceof Error ? err.message : 'Failed to load section.');
    } finally {
      setLoadingSection(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Search bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-rule pb-4">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter by title, author, or arXiv ID..."
            className="w-full bg-surface border border-rule focus:border-ink focus:outline-none pl-10 pr-4 py-2.5 text-[13px] text-ink placeholder:text-muted"
          />
        </div>
        <div className="text-[11px] font-mono uppercase tracking-[0.12em] text-muted tabular-nums">
          Showing {filtered.length} of {papers.length} papers
        </div>
      </div>

      {/* Editorial paper index */}
      <div className="border-t border-ink divide-y divide-rule bg-surface border-x border-b">
        {filtered.map((paper, idx) => (
          <article key={paper.paper_id} className="p-5 md:p-6 space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-start">
              <div className="md:col-span-9 space-y-1.5">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono">
                  <span className="text-muted tabular-nums">
                    {String(idx + 1).padStart(2, '0')}
                  </span>
                  <span className="text-ink font-medium">{paper.paper_id}</span>
                  {paper.year && <span className="text-muted">{paper.year}</span>}
                  <span className="inline-flex items-center gap-1.5 text-graphite">
                    <span
                      className={`w-1.5 h-1.5 inline-block ${
                        paper.indexed ? 'bg-forest' : 'bg-ochre'
                      }`}
                    />
                    {paper.indexed ? 'Indexed' : 'Pending'}
                  </span>
                </div>
                <h3 className="text-[16px] font-semibold tracking-[-0.015em] text-ink leading-snug">
                  {paper.title}
                </h3>
                <p className="text-[12px] text-muted">
                  {paper.authors.slice(0, 5).join(', ')}
                  {paper.authors.length > 5 ? ' et al.' : ''}
                </p>
              </div>

              <div className="md:col-span-3 flex md:flex-col md:items-end justify-between gap-2 text-[11px] font-mono tabular-nums">
                <div className="text-ink">
                  {paper.sections.length} secs · {paper.chunk_count} chunks
                </div>
                <a
                  href={paper.arxiv_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-graphite border-b border-rule hover:border-signal hover:text-signal transition-colors"
                >
                  arXiv <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </div>

            <p className="text-[13px] text-graphite leading-relaxed line-clamp-2 max-w-4xl">
              {paper.abstract}
            </p>

            {paper.sections.length > 0 && (
              <div className="pt-1 flex flex-wrap gap-1.5">
                {paper.sections.slice(0, 10).map((sec) => (
                  <button
                    key={sec}
                    type="button"
                    onClick={() => openSection(paper, sec)}
                    className="text-[11px] font-mono px-2 py-1 border border-rule bg-paper text-graphite hover:border-ink hover:text-ink transition-colors"
                  >
                    {sec}
                  </button>
                ))}
                {paper.sections.length > 10 && (
                  <span className="text-[11px] font-mono px-2 py-1 text-muted">
                    +{paper.sections.length - 10} more
                  </span>
                )}
              </div>
            )}
          </article>
        ))}
      </div>

      {/* Section reader modal */}
      {selected && (
        <div className="fixed inset-0 z-50 bg-ink/50 flex items-center justify-center p-4">
          <div className="bg-surface border border-ink w-full max-w-3xl max-h-[84vh] flex flex-col">
            <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-ink bg-paper">
              <div className="space-y-1 min-w-0">
                <div className="text-[11px] font-mono text-signal uppercase tracking-[0.1em]">
                  {selected.paper_id} · {sectionTitle}
                </div>
                <h4 className="text-[15px] font-semibold text-ink leading-snug">
                  {selected.title}
                </h4>
              </div>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="p-1.5 border border-rule bg-surface text-ink hover:border-ink transition-colors shrink-0"
                aria-label="Close section reader"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto text-[13px] text-ink leading-relaxed whitespace-pre-wrap font-mono">
              {loadingSection ? 'Loading extracted Docling section…' : sectionContent}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
