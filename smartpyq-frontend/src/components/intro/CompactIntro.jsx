import { useCallback, useEffect, useRef, useState } from 'react';

// The same introduction is available on small screens without cinema assets,
// particle engines, animation runtime, or a delayed first-paint transition.
const scenes = [
  ['Welcome', 'Your Exams. Your Strategy.', 'Find available Osmania University question papers, prepare revision and ask the AI study assistant.'],
  ['Find papers', 'Find your question papers', 'Choose a course, specialization, semester, subject and available year. Samples are clearly marked.'],
  ['Exam patterns', 'Explore the source evidence', 'Analyze actual extracted questions across available non-sample papers. Practice papers are not official predictions.'],
  ['Insights', 'Prepare with confidence', 'Review important topics, compare available papers and ask for help with your own notes and questions.'],
  ['SmartPYQ', 'Learn smarter. Score better.', 'Start with the paper library or the AI tutor. Always verify AI-generated answers against your course material.'],
];
export default function CompactIntro({onFinish}) {
  const [step,setStep]=useState(0);
  const root=useRef(null);
  const skip=useRef(null);
  const completed=useRef(false);
  const finish=useCallback((reason)=>{
    if(completed.current)return;
    completed.current=true;
    onFinish?.(reason,step);
  },[onFinish,step]);
  const next=useCallback(()=>step===scenes.length-1?finish('completed'):setStep(s=>s+1),[step,finish]);
  const back=useCallback(()=>setStep(s=>Math.max(0,s-1)),[]);
  useEffect(()=>{
    const priorFocus=document.activeElement;
    const priorOverflow=document.body.style.overflow;
    document.body.style.overflow='hidden';
    skip.current?.focus({preventScroll:true});
    return()=>{document.body.style.overflow=priorOverflow;priorFocus?.focus?.({preventScroll:true});};
  },[]);
  useEffect(()=>{
    const onKey=e=>{
      if(e.key==='Escape'){e.preventDefault();finish('skipped');}
      if(e.key==='ArrowRight'){e.preventDefault();next();}
      if(e.key==='ArrowLeft'){e.preventDefault();back();}
      if(e.key==='Tab'){
        const buttons=Array.from(root.current?.querySelectorAll('button:not([disabled])')||[]);
        if(!buttons.length)return;
        e.preventDefault();
        const index=buttons.indexOf(document.activeElement);
        const target=index<0?(e.shiftKey?buttons.length-1:0):(index+(e.shiftKey?-1:1)+buttons.length)%buttons.length;
        buttons[target].focus();
      }
    };
    window.addEventListener('keydown',onKey);
    return()=>window.removeEventListener('keydown',onKey);
  },[finish,next,back]);
  const [label,title,description]=scenes[step];
  return <section ref={root} className="sp-intro sp-intro--compact" role="dialog" aria-modal="true" aria-labelledby="compact-intro-title" onClick={e=>{if(!e.target.closest('button'))next();}}>
    <div className="compact-intro-card">
      <p className="sp-intro__sr-only sr-only" aria-live="polite">Scene {step+1} of {scenes.length}: {label}</p>
      <div className="compact-intro-header"><img src="/smartpyq-mark.svg" width="40" height="40" alt="SmartPYQ"/><span>{step+1} / {scenes.length}</span></div>
      <p className="compact-intro-label">{label}</p>
      <h2 id="compact-intro-title">{title}</h2>
      <p className="compact-intro-description">{description}</p>
      <div className="compact-intro-progress" aria-hidden="true">{scenes.map((_,i)=><span key={i} className={i<=step?'active':''}/>)}</div>
      <div className="compact-intro-controls">
        {step>0 && <button type="button" onClick={back}>Back</button>}
        <button type="button" className="compact-intro-next" onClick={next}>{step===scenes.length-1?'Enter SmartPYQ':'Continue'} <span aria-hidden="true">→</span></button>
      </div>
      <button ref={skip} type="button" className="sp-intro__skip compact-intro-skip" onClick={()=>finish('skipped')}>Skip Intro <span aria-hidden="true">→</span></button>
    </div>
  </section>;
}
