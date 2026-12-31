import { useRef } from 'react';
import { AnimatePresence, motion, useIsPresent } from 'framer-motion';
import { spring, usePrefersReducedMotion } from '../../lib/motion';
function Layer({children, reduced, direction}) {
  const present=useIsPresent();
  return <motion.div style={{gridArea:'1/1',minWidth:0,pointerEvents:present?'auto':'none'}}
    aria-hidden={!present || undefined} inert={!present ? '' : undefined}
    initial={{opacity:0,x:reduced?0:direction*12}}
    animate={{opacity:1,x:0}} exit={{opacity:0,x:reduced?0:-direction*12}}
    transition={reduced?{duration:.08}: {x:spring,opacity:{duration:.2}}}>{children}</motion.div>;
}
export default function TabContent({value,index,children}) {
  const previous=useRef(index);
  const direction=index===previous.current?0:Math.sign(index-previous.current);
  previous.current=index;
  const reduced=usePrefersReducedMotion();
  return <div className="grid"><AnimatePresence initial={false} mode="sync"><Layer key={value} reduced={reduced} direction={direction}>{children}</Layer></AnimatePresence></div>;
}
