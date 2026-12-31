import { useLayoutEffect, useRef } from 'react';
import { usePrefersReducedMotion } from '../../lib/motion';

function Digit({char,reduced}) {
  const slot = useRef(null);
  const previous = useRef(char);
  const animation = useRef([]);
  useLayoutEffect(() => {
    if (previous.current === char) return;
    const node = slot.current;
    const incoming = node.querySelector('[data-current]');
    const outgoing = node.querySelector('[data-previous]');
    const last = previous.current;
    previous.current = char;
    animation.current.forEach(a => a.cancel());
    if (!incoming.animate) return;
    outgoing.dataset.digit = last;
    const timing = {duration:reduced?80:280,easing:'cubic-bezier(.16,1,.3,1)'};
    animation.current = [
      incoming.animate([{transform:reduced?'none':'translateY(100%)',opacity:0},{transform:'none',opacity:1}],timing),
      outgoing.animate([{transform:'none',opacity:1},{transform:reduced?'none':'translateY(-100%)',opacity:0}],timing),
    ];
    return () => animation.current.forEach(a => a.cancel());
  },[char,reduced]);
  return <span className="number-roll__slot" ref={slot}>
    <span data-previous="" style={{opacity:0}}/>
    <span data-current="" data-digit={char}/>
  </span>;
}
export default function NumberRoll({value,format=v=>new Intl.NumberFormat('en-IN').format(v),className='',announce=false}) {
  const reduced=usePrefersReducedMotion();
  const text=typeof value==='number' && Number.isFinite(value)?format(value):String(value??'—');
  return <span className={`number-roll ${className}`}>
    <span className="sr-only" aria-live={announce?'polite':undefined} aria-atomic="true">{text}</span>
    <span className="number-roll__visual" aria-hidden="true">
      {[...text].map((char,i)=>/\d/.test(char)?
        <Digit key={text.length-i} char={char} reduced={reduced}/> : <span key={text.length-i} data-digit={char}/>)}
    </span>
  </span>;
}
