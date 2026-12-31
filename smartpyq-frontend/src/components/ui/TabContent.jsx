import { useState, useRef, useLayoutEffect } from 'react';
import { spring, usePrefersReducedMotion } from '../../lib/motion';
import { springStep } from '../../lib/nativeSpring';

// Keep both layers in the same grid slot during selection changes. The native
// spring uses the shared motion constants without loading the route runtime.
function frames(from,to,fromAlpha,toAlpha,reduced) {
  if(reduced) return [{transform:'none',opacity:fromAlpha},{transform:'none',opacity:toAlpha}];
  const points=[];let x=from,speed=0;
  for(let i=0;i<=21;i++) {
    const alpha=fromAlpha+(toAlpha-fromAlpha)*Math.min(1,i/12);
    points.push({transform:`translate3d(${i===21?to:x}px,0,0)`,opacity:alpha});
    [x,speed]=springStep(x,speed,to,1/60,spring);
  }
  return points;
}
export default function TabContent({value,index,children}) {
  const reduced=usePrefersReducedMotion();
  const last=useRef({value,index,children});
  const [transition,setTransition]=useState({value,index,outgoing:null,direction:0});
  const root=useRef(null), running=useRef(new Map());
  if(transition.value!==value){
    setTransition({value,index,outgoing:last.current,direction:Math.sign(index-transition.index)||1});
  }
  useLayoutEffect(()=>{last.current={value,index,children};});
  useLayoutEffect(()=>{
    const grid=root.current;if(!grid||!transition.outgoing)return;
    const live=running.current, allowed=new Set();
    const direction=transition.direction;
    for(const el of grid.children){
      const key=el.dataset.tabLayer;allowed.add(key);
      const present=key===String(value), previous=live.get(key);
      const css=previous?getComputedStyle(el):null;
      const x=css&&css.transform!=='none'?new DOMMatrixReadOnly(css.transform).m41:present?direction*12:0;
      const alpha=css?Number(css.opacity):present?0:1;
      previous?.cancel();
      if(!el.animate){
        if(!present)setTransition(t=>({...t,outgoing:null}));
        continue;
      }
      const animation=el.animate(frames(x,present?0:-direction*12,alpha,present?1:0,reduced),{duration:reduced?80:350,fill:'forwards'});
      live.set(key,animation);
      if(!present)animation.onfinish=()=>{if(live.get(key)===animation){live.delete(key);setTransition(t=>t.value===value?{...t,outgoing:null}:t);}};
    }
    for(const [key,a] of live)if(!allowed.has(key)){a.cancel();live.delete(key);}
  },[value,reduced,transition.outgoing,transition.direction]);
  useLayoutEffect(()=>()=>{for(const a of running.current.values())a.cancel();running.current.clear();},[]);
  const outgoing=transition.outgoing;
  return <div className="grid" ref={root}>
    {outgoing&&outgoing.value!==value&&<div key={outgoing.value} data-tab-layer={outgoing.value} style={{gridArea:'1/1',minWidth:0,pointerEvents:'none'}} aria-hidden="true" inert="">{outgoing.children}</div>}
    <div key={value} data-tab-layer={value} style={{gridArea:'1/1',minWidth:0}}>{children}</div>
  </div>;
}
