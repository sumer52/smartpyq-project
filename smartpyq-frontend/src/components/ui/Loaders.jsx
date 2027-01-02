import { useEffect, useRef, useState } from 'react';
import { useInView } from 'framer-motion';
import { useReducedMotionSafe } from '../../lib/motion';

/** Shimmer skeleton block — size it with Tailwind classes. */
export const Skeleton = ({ className = '' }) => (
  <div className={`skeleton ${className}`} aria-hidden="true" />
);

/** Card-shaped skeleton for list/dashboard loading states. */
export const SkeletonCard = ({ lines = 2 }) => (
  <div className="bg-[#FFF6E8] rounded-xl border border-[#F0DFC4] p-4" aria-hidden="true">
    <Skeleton className="h-4 w-3/4 mb-3" />
    {Array.from({ length: lines - 1 }, (_, i) => (
      <Skeleton key={i} className="h-3 w-1/2 mb-2 last:mb-0" />
    ))}
  </div>
);

/** Count between real values, from the last displayed number, never a fake placeholder. */
export const Counter = ({ value, duration = 350, className = '' }) => {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-40px' });
  const reduced = useReducedMotionSafe();
  const isNumeric = typeof value === 'number' && Number.isFinite(value);
  const target = isNumeric ? value : 0;
  const current = useRef(target);
  const [display, setDisplay] = useState(target);

  useEffect(() => {
    if (!inView || !isNumeric || reduced || duration <= 0) {
      current.current = target; setDisplay(target); return;
    }
    const from = current.current;
    if (from === target) return;
    let frame;
    const start = performance.now();
    function tick(now) {
      const progress = Math.min(1, (now - start) / duration);
      current.current = Math.round(from + (target - from) * (1 - (1 - progress) ** 3));
      setDisplay(current.current);
      if (progress < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [inView, target, duration, isNumeric, reduced]);

  return <span ref={ref} className={`stat-number ${className}`}>{isNumeric ? (reduced ? target : display) : (value ?? '–')}</span>;
};
