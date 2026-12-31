import { useEffect, useRef, useState } from 'react';
import * as Radix from '@radix-ui/react-dialog';
import { animate, motion, useDragControls, useMotionValue, useTransform } from 'framer-motion';
import { DialogContent } from './dialog';
import { sheetSpring, usePrefersReducedMotion } from '../../lib/motion';

function MobileSheet({children,onClose,onCloseAutoFocus}) {
  const reduced=usePrefersReducedMotion();
  const height=useRef(window.innerHeight*.85);
  const y=useMotionValue(reduced?0:height.current);
  const controls=useDragControls();
  const animation=useRef(null);
  const closeOnce=useRef(false);
  const dim=useTransform(y,[0,height.current],[.65,0]);
  const start=(target,done)=>{animation.current?.stop(); animation.current=animate(y,target,reduced?{duration:.08,onComplete:done}:{...sheetSpring,onComplete:done});};
  const close=()=>{if(closeOnce.current)return;closeOnce.current=true;start(height.current,onClose);};
  useEffect(()=>{
    const app=document.querySelector('.App');
    const previous=app?{transform:app.style.transform,borderRadius:app.style.borderRadius,transformOrigin:app.style.transformOrigin,overflow:app.style.overflow}:null;
    const update=v=>{
      if(!app||reduced)return;
      const progress=1-Math.min(1,Math.max(0,v/height.current));
      app.style.transform=`scale(${1-.08*progress})`;
      app.style.transformOrigin='center top';
      app.style.borderRadius=`${16*progress}px`;
      app.style.overflow='clip';
    };
    const unsubscribe=y.on('change',update);update(y.get());start(0);
    return ()=>{animation.current?.stop();unsubscribe();if(app&&previous)Object.assign(app.style,previous);};
  },[reduced]);
  return <Radix.Portal>
    <Radix.Overlay asChild><motion.div className="fixed inset-0 z-[80] bg-black" style={{opacity:reduced?.65:dim}} /></Radix.Overlay>
    <Radix.Content asChild aria-describedby={undefined} onEscapeKeyDown={e=>{e.preventDefault();close();}}
      onPointerDownOutside={e=>{e.preventDefault();close();}} onCloseAutoFocus={onCloseAutoFocus}>
      <motion.div className="paper-mobile-sheet fixed z-[81] bottom-0 left-0 right-0 flex flex-col bg-surface-container border border-white/15 rounded-t-2xl overflow-hidden"
        style={{y:reduced?0:y}} drag={reduced?false:'y'} dragControls={controls} dragListener={false}
        dragConstraints={{top:0,bottom:height.current}} dragElastic={.08} dragMomentum={false}
        onDragStart={()=>animation.current?.stop()} onDragEnd={(_,info)=>{if(info.offset.y>height.current*.32||info.velocity.y>650)close();else start(0);}}>
        <button type="button" className="sheet-handle" aria-label="Close or drag down paper preview"
          onPointerDown={e=>{if(!reduced){animation.current?.stop();controls.start(e);}}}
          onClick={e=>{if(e.detail===0||reduced)close();}}>
          <span aria-hidden="true"/>
        </button>
        {children(close)}
      </motion.div>
    </Radix.Content>
  </Radix.Portal>;
}

export default function PaperSheet({children,onClose,onCloseAutoFocus}) {
  const [mobile,setMobile]=useState(()=>window.matchMedia('(max-width:639px)').matches);
  useEffect(()=>{const mq=window.matchMedia('(max-width:639px)');const update=()=>setMobile(mq.matches);mq.addEventListener('change',update);return()=>mq.removeEventListener('change',update);},[]);
  if(mobile)return <MobileSheet onClose={onClose} onCloseAutoFocus={onCloseAutoFocus}>{children}</MobileSheet>;
  return <DialogContent aria-describedby={undefined} hideClose onCloseAutoFocus={onCloseAutoFocus}
    className="!w-[calc(100%-1rem)] !max-w-4xl !h-[85dvh] !p-0 !gap-0 !flex !flex-col overflow-hidden !bg-surface-container">{children(onClose)}</DialogContent>;
}
