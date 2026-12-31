import { useEffect, useRef } from 'react';
import { useReducedMotionSafe } from '../../lib/motion';

// CSS scroll-driven animation is compositor-friendly. Older browsers use a
// passive, frame-coalesced fallback; don't initialize a JS scroll spring
// or force layout during mobile startup.
export default function ScrollProgress() {
  const reduced = useReducedMotionSafe();
  const ref = useRef(null);
  useEffect(() => {
    if (reduced || !ref.current || CSS.supports('animation-timeline: scroll()')) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const root = document.scrollingElement;
      if (!root || !ref.current) return;
      const max = root.scrollHeight - root.clientHeight;
      ref.current.style.transform = `scaleX(${max > 0 ? Math.max(0, Math.min(1, root.scrollTop / max)) : 0})`;
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule, { passive: true });
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(schedule);
    observer?.observe(document.body);
    schedule();
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      observer?.disconnect();
    };
  }, [reduced]);
  return reduced ? null : <div ref={ref} className="scroll-progress" aria-hidden="true" />;
}
