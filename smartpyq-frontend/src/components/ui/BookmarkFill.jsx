import { useId } from 'react';
import { motion } from 'framer-motion';
import { spring, usePrefersReducedMotion } from '../../lib/motion';
const shape='M6 4h12a1 1 0 0 1 1 1v16l-7-5-7 5V5a1 1 0 0 1 1-1Z';
export default function BookmarkFill({saved}) {
  const clip=useId().replaceAll(':','');
  const reduced=usePrefersReducedMotion();
  return <motion.svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"
    initial={false} animate={{scale:!reduced&&saved?[1,1.12,1]:1}} transition={reduced?{duration:0}:{duration:.25}}
    className="shrink-0 text-brand-200">
    <defs><clipPath id={clip}><motion.rect width="24" height="24" x="0" y="0" initial={false}
      animate={{y:saved?0:24}} transition={reduced?{duration:0}:spring}/></clipPath></defs>
    <path d={shape} fill="currentColor" clipPath={`url(#${clip})`}/>
    <path d={shape} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"/>
  </motion.svg>;
}
