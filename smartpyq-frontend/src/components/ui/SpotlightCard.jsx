import React, { useCallback, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { useReducedMotionSafe } from '../../lib/motion';

/**
 * A single, low-contrast light response in the approved brass palette.
 * Pointer movement updates CSS variables at most once per frame instead of
 * re-rendering every card. Disabled for touch and reduced-motion preferences.
 */
const SpotlightCard = ({ children, className = '', spotlightColor = 'rgba(215,183,119,0.10)', ...props }) => {
  const ref = useRef(null);
  const frame = useRef(0);
  const skip = useReducedMotionSafe();

  const clear = useCallback(() => {
    if (frame.current) cancelAnimationFrame(frame.current);
    frame.current = 0;
    ref.current?.style.removeProperty('--spotlight-active');
  }, []);

  useEffect(() => {
    if (skip) clear();
    return () => { if (frame.current) cancelAnimationFrame(frame.current); };
  }, [skip, clear]);

  function move(event) {
    if (skip || event.pointerType !== 'mouse' || !ref.current) return;
    const { clientX, clientY } = event;
    if (frame.current) cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      frame.current = 0;
      const el = ref.current;
      if (!el) return;
      const bounds = el.getBoundingClientRect();
      el.style.setProperty('--spotlight-x', `${clientX - bounds.left}px`);
      el.style.setProperty('--spotlight-y', `${clientY - bounds.top}px`);
      el.style.setProperty('--spotlight-active', '1');
    });
  }

  return (
    <motion.div
      ref={ref}
      className={`study-spotlight relative overflow-hidden ${className}`}
      onPointerMove={move}
      onPointerLeave={clear}
      onPointerCancel={clear}
      {...props}
    >
      <div aria-hidden="true" className="study-spotlight-illumination" style={{ '--spotlight-color': spotlightColor }} />
      <div className="relative z-10">{children}</div>
    </motion.div>
  );
};

export default SpotlightCard;
