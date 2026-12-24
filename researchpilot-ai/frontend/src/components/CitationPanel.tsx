import { ExternalLink } from 'lucide-react';
import type { ArxivPaperResult, Citation, EvidenceChunk } from '../types';

export function CitationPanel({
  citations,
  evidence,
  discovered,
  emptyMessage = 'No evidence or citations returned for this query.',
}: {
  citations: Citation[];
  evidence: EvidenceChunk[];
  discovered: ArxivPaperResult[];
  emptyMessage?: string;
}) {
  if (!citations.length && !evidence.length && !discovered.length) {
    return (
      <div className="border border-rule bg-surface px-6 py-10 text-[13px] text-muted font-mono">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {evidence.length > 0 && (
        <div className="border border-rule bg-surface">
          <div className="px-5 py-3 border-b border-ink flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-[0.12em] text-ink font-medium">
              Local Index & Section Evidence
            </span>
            <span className="text-[11px] font-mono text-muted tabular-nums">
              {evidence.length} passages
            </span>
          </div>

          <div className="divide-y divide-rule">
            {evidence.map((chunk, idx) => {
              const isSection = chunk.chunk_id.includes('__full_sec');
              return (
                <article key={chunk.chunk_id || idx} className="px-5 py-4 space-y-2">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1 min-w-0">
                      <div className="flex items-baseline gap-2.5">
                        <span className="font-mono text-[11px] font-medium text-signal shrink-0">
                          [S{idx + 1}]
                        </span>
                        <h4 className="text-[14px] font-semibold text-ink leading-snug">
                          {chunk.paper_title}
                        </h4>
                      </div>
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono text-muted pl-8">
                        <span>{chunk.section_name}</span>
                        {chunk.page_number != null && <span>p.{chunk.page_number}</span>}
                        <span>{chunk.paper_id}</span>
                        {isSection && (
                          <span className="text-ink border-b border-ink">Full Section</span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      {chunk.score != null && (
                        <span className="font-mono text-[11px] text-graphite tabular-nums">
                          {chunk.score.toFixed(3)}
                        </span>
                      )}
                      {chunk.arxiv_url && (
                        <a
                          href={chunk.arxiv_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-ink hover:text-signal transition-colors"
                          title="Open paper on arXiv"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                      )}
                    </div>
                  </div>
                  <p className="text-[13px] text-graphite leading-relaxed whitespace-pre-wrap line-clamp-5 pl-8">
                    {chunk.content}
                  </p>
                </article>
              );
            })}
          </div>
        </div>
      )}

      {discovered.length > 0 && (
        <div className="border border-rule bg-surface">
          <div className="px-5 py-3 border-b border-ink flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-[0.12em] text-ink font-medium">
              External arXiv Discovery
            </span>
            <span className="text-[11px] font-mono text-muted tabular-nums">
              {discovered.length} papers
            </span>
          </div>

          <div className="divide-y divide-rule">
            {discovered.map((paper, idx) => (
              <article key={paper.arxiv_id} className="px-5 py-4 space-y-2">
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-baseline gap-2.5">
                      <span className="font-mono text-[11px] font-medium text-signal shrink-0">
                        [A{idx + 1}]
                      </span>
                      <a
                        href={paper.arxiv_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[14px] font-semibold text-ink hover:text-signal transition-colors leading-snug"
                      >
                        {paper.title}
                      </a>
                    </div>
                    <div className="text-[11px] font-mono text-muted pl-8">
                      {paper.authors.slice(0, 4).join(', ')}
                      {paper.authors.length > 4 ? ' et al.' : ''} · {paper.published.slice(0, 10)} ·{' '}
                      {paper.arxiv_id}
                    </div>
                  </div>
                  <a
                    href={paper.pdf_url}
                    target="_blank"
                    rel="noreferrer"
                    className="font-mono text-[11px] text-ink border-b border-rule hover:border-signal hover:text-signal whitespace-nowrap shrink-0 transition-colors"
                  >
                    PDF ↗
                  </a>
                </div>
                <p className="text-[13px] text-graphite leading-relaxed line-clamp-4 pl-8">
                  {paper.abstract}
                </p>
              </article>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
