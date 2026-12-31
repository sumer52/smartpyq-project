import {motion} from 'framer-motion';
import {usePrefersReducedMotion} from '../../lib/motion';
export default function ProgressGlyph({state,idle:Idle,size=18}) {
  const reduced=usePrefersReducedMotion();
  if(state==='success')return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className="shrink-0"><motion.path d="m5 12 4 4L19 6" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" initial={{pathLength:reduced?1:0}} animate={{pathLength:1}} transition={{duration:reduced?0:.22}}/></svg>;
  if(state==='busy')return <span aria-hidden="true" className="progress-glyph" style={{width:size,height:size}}/>;
  return Idle?<Idle size={size} className="shrink-0" aria-hidden="true"/>:null;
}
