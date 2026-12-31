import { useEffect, useState, useRef } from 'react';
import { handoffMs } from './motion';

// Hidden reservation for fast requests; only slow requests display placeholders.
// Remember whether this particular load displayed a skeleton so cached content
// appears immediately, but a slow result gets the short handoff.
export function useLoadingHandoff(pending) {
  const [visible, setVisible] = useState(false);
  const shown = useRef(false);
  useEffect(() => {
    if (!pending) { setVisible(false); return; }
    shown.current = false;
    setVisible(false);
    const timer = setTimeout(() => { shown.current = true; setVisible(true); }, handoffMs);
    return () => clearTimeout(timer);
  }, [pending]);
  return {visible: pending && visible, arrived: !pending && shown.current};
}
