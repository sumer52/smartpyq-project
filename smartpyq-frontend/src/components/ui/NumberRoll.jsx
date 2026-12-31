import { AnimatePresence, motion } from 'framer-motion';
import { spring, usePrefersReducedMotion } from '../../lib/motion';
export default function NumberRoll({value,format=v=>new Intl.NumberFormat('en-IN').format(v),className='',announce=false}) {
  const reduced=usePrefersReducedMotion();
  const text=typeof value==='number' && Number.isFinite(value)?format(value):String(value??'—');
  return <span className={`number-roll ${className}`}>
    <span className="sr-only" aria-live={announce?'polite':undefined} aria-atomic="true">{text}</span>
    <span className="number-roll__visual" aria-hidden="true">
      {[...text].map((char,i)=>/\d/.test(char)?
        <span className="number-roll__slot" key={text.length-i}>
          <AnimatePresence initial={false} mode="sync">
            <motion.span key={char} initial={{y:reduced?0:'100%',opacity:0}} animate={{y:0,opacity:1}}
              exit={{y:reduced?0:'-100%',opacity:0}} transition={reduced?{duration:.08}:{y:spring,opacity:{duration:.14}}} data-digit={char}/>
          </AnimatePresence>
        </span> : <span key={text.length-i} data-digit={char}/>)}
    </span>
  </span>;
}
