import { useLayoutEffect, useRef } from 'react';
import { animate } from 'framer-motion';
import { spring, usePrefersReducedMotion } from './motion';

// A fixed-size capsule is translated and scaled on the compositor. A new
// selection stops the old spring and retargets from its current position.
export function useSlidingNavPill(value, variant) {
  const navRef = useRef(null);
  const geometry = useRef(null);
  const controls = useRef([]);
  const reduced = usePrefersReducedMotion();
  useLayoutEffect(() => {
    const nav = navRef.current;
    const pill = nav?.querySelector('.sliding-nav__pill');
    if (!nav || !pill) return;
    const stop = () => { controls.current.forEach(c => c.stop()); controls.current = []; };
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
        geometry.current = {...target,baseW:target.w,baseH:target.h};
        pill.style.width = target.w+'px'; pill.style.height = target.h+'px'; paint();
      } else {
        const g = geometry.current;
        controls.current = Object.keys(target).map(key => animate(g[key],target[key],{...spring,onUpdate:n=>{g[key]=n;paint();}}));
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
