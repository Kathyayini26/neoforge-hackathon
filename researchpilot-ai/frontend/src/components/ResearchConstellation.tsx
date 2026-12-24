import { useEffect, useRef } from 'react';

interface ConstellationNode {
  angle: number;
  ringRadiusRatio: number;
  baseDrift: number;
  speed: number;
  size: number;
  isDiscovery: boolean;
  startX: number;
  startY: number;
  x: number;
  y: number;
  burstSpeed: number;
}

interface ResearchConstellationProps {
  /** When true, constellation expands outward radially for the zoom-through transition. */
  expanding: boolean;
}

export function ResearchConstellation({ expanding }: ResearchConstellationProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const expandingRef = useRef(expanding);
  expandingRef.current = expanding;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let width = 0;
    let height = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let rafId = 0;
    let expandProgress = 0;
    let formationProgress = prefersReducedMotion ? 1 : 0;

    const pointer = { x: -9999, y: -9999, active: false };

    // Build deterministic research nodes across concentric scientific rings
    const nodes: ConstellationNode[] = [];
    const totalNodes = 148;
    const ringRatios = [0.2, 0.34, 0.48, 0.62, 0.78, 0.94];
    for (let i = 0; i < totalNodes; i++) {
      const ringIdx = i % ringRatios.length;
      const pseudoRand = Math.sin(i * 12.9898) * 43758.5453;
      const frac = pseudoRand - Math.floor(pseudoRand);
      const pseudoRand2 = Math.sin(i * 78.233) * 43758.5453;
      const frac2 = pseudoRand2 - Math.floor(pseudoRand2);
      const isDiscovery = i % 16 === 3 || i === 0;
      const angle = (i / totalNodes) * Math.PI * 2 + frac * 0.45;
      nodes.push({
        angle,
        ringRadiusRatio: ringRatios[ringIdx] + (frac2 - 0.5) * 0.08,
        baseDrift: (frac - 0.5) * 14,
        speed: (ringIdx % 2 === 0 ? 1 : -1) * (0.00045 + frac * 0.00045),
        size: isDiscovery ? 3.8 : 1.4 + frac2 * 1.4,
        isDiscovery,
        startX: (frac - 0.5) * 1.4,
        startY: (frac2 - 0.5) * 1.4,
        x: 0,
        y: 0,
        burstSpeed: 1.0 + frac * 1.9,
      });
    }

    function resize() {
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function onPointerMove(e: PointerEvent) {
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
      pointer.active = true;
    }

    function onPointerLeave() {
      pointer.active = false;
    }

    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    window.addEventListener('pointerleave', onPointerLeave);

    let tick = 0;

    function render() {
      if (!ctx) return;
      tick += 1;

      if (!prefersReducedMotion && formationProgress < 1) {
        formationProgress = Math.min(1, formationProgress + 0.014);
      }
      if (expandingRef.current) {
        expandProgress = Math.min(1, expandProgress + 0.036);
      }

      const easeForm = 1 - Math.pow(1 - formationProgress, 3);
      const easeExpand = expandProgress * expandProgress;

      ctx.clearRect(0, 0, width, height);

      const cx = width * 0.5;
      const cy = height * 0.5;
      const baseRadius = Math.min(width, height) * 0.42 * (1 + easeExpand * 2.2);
      const alphaScale = Math.max(0, 1 - easeExpand * 1.15);

      // Subtle calibrated scientific instrument rings & ticks
      ctx.save();
      ctx.globalAlpha = 0.5 * alphaScale;
      ctx.strokeStyle = 'rgba(23, 23, 23, 0.11)';
      ctx.lineWidth = 1;
      for (const ratio of [0.34, 0.62, 0.94]) {
        ctx.beginPath();
        ctx.arc(cx, cy, baseRadius * ratio, 0, Math.PI * 2);
        ctx.stroke();
      }
      // Subtle degree ticks around outer orbital ring
      const outerR = baseRadius * 0.94;
      for (let d = 0; d < 72; d++) {
        const a = (d / 72) * Math.PI * 2;
        const len = d % 6 === 0 ? 9 : 4;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * outerR, cy + Math.sin(a) * outerR);
        ctx.lineTo(cx + Math.cos(a) * (outerR + len), cy + Math.sin(a) * (outerR + len));
        ctx.stroke();
      }
      // Center crosshair hairline
      ctx.strokeStyle = 'rgba(23, 23, 23, 0.09)';
      ctx.beginPath();
      ctx.moveTo(cx - baseRadius * 1.06, cy);
      ctx.lineTo(cx + baseRadius * 1.06, cy);
      ctx.moveTo(cx, cy - baseRadius * 1.06);
      ctx.lineTo(cx, cy + baseRadius * 1.06);
      ctx.stroke();
      ctx.restore();

      // Update node coordinates
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        if (!prefersReducedMotion) {
          n.angle += n.speed;
        }
        const wave = prefersReducedMotion ? 0 : Math.sin(tick * 0.012 + i * 0.6) * 4;
        const targetR = baseRadius * n.ringRadiusRatio + n.baseDrift + wave;
        const tx = cx + Math.cos(n.angle) * targetR;
        const ty = cy + Math.sin(n.angle) * targetR;

        const sx = cx + n.startX * width * 0.55;
        const sy = cy + n.startY * height * 0.55;

        let nx = sx + (tx - sx) * easeForm;
        let ny = sy + (ty - sy) * easeForm;

        // Subtle pointer reactivity (magnetic push/pull)
        if (pointer.active && !expandingRef.current && !prefersReducedMotion) {
          const dx = pointer.x - nx;
          const dy = pointer.y - ny;
          const dist = Math.hypot(dx, dy);
          if (dist < 140 && dist > 1) {
            const pull = (1 - dist / 140) * 16;
            nx += (dx / dist) * pull * (n.isDiscovery ? 0.9 : 0.45);
            ny += (dy / dist) * pull * (n.isDiscovery ? 0.9 : 0.45);
          }
        }

        // Radial zoom-through burst on ENTER THE LAB
        if (easeExpand > 0) {
          const bx = nx - cx;
          const by = ny - cy;
          nx = cx + bx * (1 + easeExpand * 2.1 * n.burstSpeed);
          ny = cy + by * (1 + easeExpand * 2.1 * n.burstSpeed);
        }

        n.x = nx;
        n.y = ny;
      }

      // Draw thin relationship lines between nearby nodes
      const maxLinkDist = Math.min(width, height) * 0.14;
      ctx.lineWidth = 0.75;
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        let links = 0;
        for (let j = i + 1; j < nodes.length && links < 4; j++) {
          const b = nodes[j];
          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const dist = Math.hypot(dx, dy);
          if (dist < maxLinkDist) {
            links++;
            const strength = (1 - dist / maxLinkDist) * alphaScale;
            if (a.isDiscovery || b.isDiscovery) {
              ctx.strokeStyle = `rgba(229, 57, 53, ${Math.min(0.45, strength * 0.55)})`;
            } else {
              ctx.strokeStyle = `rgba(23, 23, 23, ${Math.min(0.18, strength * 0.24)})`;
            }
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
      }

      // Draw nodes
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.size, 0, Math.PI * 2);
        if (n.isDiscovery) {
          ctx.fillStyle = `rgba(229, 57, 53, ${alphaScale})`;
          ctx.fill();
          // Subtle crisp outer ring around red discovery nodes
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.size + 4.5, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(229, 57, 53, ${alphaScale * 0.35})`;
          ctx.lineWidth = 1;
          ctx.stroke();
        } else {
          ctx.fillStyle = `rgba(23, 23, 23, ${alphaScale * 0.58})`;
          ctx.fill();
        }
      }

      // Optional subtle tether line to cursor
      if (pointer.active && !expandingRef.current && !prefersReducedMotion) {
        ctx.strokeStyle = 'rgba(229, 57, 53, 0.22)';
        ctx.lineWidth = 0.8;
        let attached = 0;
        for (let i = 0; i < nodes.length && attached < 5; i++) {
          const n = nodes[i];
          const dist = Math.hypot(pointer.x - n.x, pointer.y - n.y);
          if (dist < 110) {
            attached++;
            ctx.beginPath();
            ctx.moveTo(pointer.x, pointer.y);
            ctx.lineTo(n.x, n.y);
            ctx.stroke();
          }
        }
      }

      if (!prefersReducedMotion || expandingRef.current) {
        rafId = window.requestAnimationFrame(render);
      }
    }

    render();

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerleave', onPointerLeave);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="absolute inset-0 w-full h-full pointer-events-none"
    />
  );
}
