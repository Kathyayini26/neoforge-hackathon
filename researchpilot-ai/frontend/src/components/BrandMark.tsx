/** Custom geometric ResearchPilot AI wordmark — calibrated optical reticle, zero robot icons. */
export function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <circle cx="12" cy="12" r="9.5" stroke="#171717" strokeWidth="1.25" />
        <line x1="12" y1="0.5" x2="12" y2="5.5" stroke="#171717" strokeWidth="1.25" />
        <line x1="12" y1="18.5" x2="12" y2="23.5" stroke="#171717" strokeWidth="1.25" />
        <line x1="0.5" y1="12" x2="5.5" y2="12" stroke="#171717" strokeWidth="1.25" />
        <line x1="18.5" y1="12" x2="23.5" y2="12" stroke="#171717" strokeWidth="1.25" />
        <circle cx="12" cy="12" r="2.75" fill="#E53935" />
      </svg>
      <span className="font-display font-bold tracking-[-0.03em] text-ink text-[15px] leading-none">
        RESEARCHPILOT
        {!compact && (
          <span className="font-mono font-normal text-[10px] tracking-[0.14em] text-muted ml-2">
            / AI
          </span>
        )}
      </span>
    </span>
  );
}
