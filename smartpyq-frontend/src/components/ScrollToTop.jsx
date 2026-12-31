import { useLayoutEffect, useRef } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';

// The router's history key identifies the exact visit, not just a pathname.
// Restore after lazy page/data layout expands; never fight a user's new scroll.
const positions = new Map();
export default function ScrollToTop() {
  const location = useLocation();
  const type = useNavigationType();
  const previous = useRef(location);
  useLayoutEffect(()=>{const original=history.scrollRestoration;history.scrollRestoration='manual';return()=>{history.scrollRestoration=original;};},[]);
  useLayoutEffect(() => {
    const old=previous.current;
    const changed = old.key !== location.key;
    previous.current=location;
    if (!changed && !positions.has(location.key)) positions.set(location.key,window.scrollY);
    const target = type==='POP' ? positions.get(location.key) : undefined;
    let observer, timeout, frame, restoring = typeof target==='number' && changed;
    const root=document.documentElement;
    const oldAnchor=root.style.overflowAnchor;
    const cancel=()=>{restoring=false;observer?.disconnect();clearTimeout(timeout);cancelAnimationFrame(frame);root.style.overflowAnchor=oldAnchor;};
    const restore=()=> {
      if(!restoring)return;
      window.scrollTo({top:target,behavior:'instant'});
      // Keep correcting while a cached route or slow fixture grows. Browsers
      // can anchor on a removed skeleton when its height changes.
    };
    if(restoring){
      root.style.overflowAnchor='none';
      frame=requestAnimationFrame(restore);
      if(typeof ResizeObserver!=='undefined'){observer=new ResizeObserver(restore);observer.observe(document.body);}
      timeout=setTimeout(()=>{restore();cancel();},2200);
    }else if(changed && old.pathname!==location.pathname){
      window.scrollTo({top:0,behavior:'instant'});
      document.getElementById('main-content')?.focus({preventScroll:true});
    }
    const record=()=>{if(!restoring){positions.set(location.key,window.scrollY);if(positions.size>100)positions.delete(positions.keys().next().value);}};
    window.addEventListener('scroll',record,{passive:true});
    window.addEventListener('wheel',cancel,{passive:true});
    window.addEventListener('touchstart',cancel,{passive:true});
    return ()=>{cancel();window.removeEventListener('scroll',record);window.removeEventListener('wheel',cancel);window.removeEventListener('touchstart',cancel);};
  },[location.key,location.pathname,type]);
  return null;
}
