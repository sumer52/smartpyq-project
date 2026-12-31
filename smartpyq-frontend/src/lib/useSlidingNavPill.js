import { useLayoutEffect, useRef } from 'react';
import { springStep } from './nativeSpring';
import { spring, usePrefersReducedMotion } from './motion';

// A fixed-size capsule is translated and scaled on the compositor. A new
// selection stops the old spring and retargets from its current position.
export function useSlidingNavPill(value, variant) {
  const navRef = useRef(null);
  const geometry = useRef(null);
  const frame = useRef(0);
  const velocity = useRef({x:0,y:0,w:0,h:0});
  const reduced = usePrefersReducedMotion();
  useLayoutEffect(() => {
    const nav = navRef.current;
    const pill = nav?.querySelector('.sliding-nav__pill');
    if (!nav || !pill) return;
    const stop = () => { cancelAnimationFrame(frame.current); frame.current = 0; };
    const paint = () => {
      const g = geometry.current;
      pill.style.transform = `translate3d(${g.x}px,${g.y}px,0) scale(${g.w/g.baseW},${g.h/g.baseH})`;
    };
    const measure = (instant = false) => {
      const active = nav.querySelector('[aria-current="page"], [role="tab"][aria-selected="true"]');
      if (!active?.offsetWidth || !nav.offsetWidth) { nav.dataset.pillReady = 'false'; geometry.current = null; stop(); return; }
      const target = {x:active.offsetLeft,y:active.offsetTop,w:active.offsetWidth,h:active.offsetHeight};
      stop();
      if (!geometry.current || instant || reduced) {
        velocity.current = {x:0,y:0,w:0,h:0};
        geometry.current = {...target,baseW:target.w,baseH:target.h};
        pill.style.width = target.w+'px'; pill.style.height = target.h+'px'; paint();
      } else {
        const g = geometry.current;
        let previous = performance.now();
        const tick = now => {
          const dt = Math.max(0, (now - previous) / 1000);
          previous = now;
          let settled = true;
          for (const key of Object.keys(target)) {
            const [next, speed] = springStep(g[key], velocity.current[key], target[key], dt, spring);
            g[key] = next;
            velocity.current[key] = speed;
            if (Math.abs(next-target[key]) > .15 || Math.abs(speed) > 2) settled=false;
          }
          if (settled) {
            Object.assign(g,target);
            velocity.current = {x:0,y:0,w:0,h:0};
          }
          paint();
          frame.current = settled ? 0 : requestAnimationFrame(tick);
        };
        frame.current = requestAnimationFrame(tick);
      }
      nav.dataset.pillReady = 'true';
      nav.dataset.pillAnimated = 'true';
    };
    measure();
    let width = nav.offsetWidth;
    const resize = () => { if (width !== nav.offsetWidth) { width=nav.offsetWidth; measure(true); } };
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(resize) : null;
    observer?.observe(nav);
    window.addEventListener('resize', resize);
    return () => {stop();observer?.disconnect();window.removeEventListener('resize',resize);};
  }, [value, variant, reduced]);
  return navRef;
}
