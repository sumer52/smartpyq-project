import { withMotionPreference } from '../MotionPreference';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import IntroParticles from './IntroParticles';
import IntroTypingText from './IntroTypingText';
import IntroAnalysisVisual from './IntroAnalysisVisual';
import IntroLogo from './IntroLogo';
import './intro.css';

const INTRO_SCENES = [
  { id: 'welcome', label: 'Welcome', tone: 'violet' },
  { id: 'analyze', label: 'Find papers', tone: 'blue' },
  { id: 'predict', label: 'Exam patterns', tone: 'cyan' },
  { id: 'insights', label: 'Insights', tone: 'pink' },
  { id: 'smartpyq', label: 'SmartPYQ', tone: 'brand' },
];
const TOTAL_STEPS = INTRO_SCENES.length;

function SmartPYQIntro({ onFinish }) {
  // Read the preference at each intro mount (including Replay Intro) and
  // subscribe to changes rather than relying on a cached animation value.
  const [reducedMotion, setReducedMotion] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const sync = () => setReducedMotion(preference.matches);
    sync();
    preference.addEventListener('change', sync);
    return () => preference.removeEventListener('change', sync);
  }, []);
  const [step, setStep] = useState(0);
  const [exiting, setExiting] = useState(false);
  const exitTimerRef = useRef(0);
  const completedRef = useRef(false);
  const previousFocusRef = useRef(null);
  const skipRef = useRef(null);

  // finish(reason, scene): 'completed' when the visitor reaches the end
  // (Enter SmartPYQ or clicking through the last scene), 'skipped' when
  // they leave early (Escape, Skip button). The reason flows to analytics.
  const finish = useCallback((reason = 'completed', scene = 0) => {
    if (completedRef.current) return;
    completedRef.current = true;
    window.clearTimeout(exitTimerRef.current);
    setExiting(true);
    exitTimerRef.current = window.setTimeout(
      () => onFinish?.(reason, scene),
      reducedMotion ? 240 : 540
    );
  }, [onFinish, reducedMotion]);

  const goNext = useCallback(() => {
    if (step >= TOTAL_STEPS - 1) {
      finish('completed', step);
      return;
    }
    setStep((current) => Math.min(TOTAL_STEPS - 1, current + 1));
  }, [finish, step]);

  const goBack = useCallback(() => {
    setStep((current) => Math.max(0, current - 1));
  }, []);

  useEffect(() => {
    previousFocusRef.current = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    skipRef.current?.focus({ preventScroll: true });

    return () => {
      window.clearTimeout(exitTimerRef.current);
      document.body.style.overflow = previousOverflow;
      previousFocusRef.current?.focus?.({ preventScroll: true });
    };
  }, []);

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') finish('skipped', step);
      if (event.key === 'ArrowRight') goNext();
      if (event.key === 'ArrowLeft') goBack();
      if (event.key === 'Tab') {
        const controls = Array.from(document.querySelectorAll('.sp-intro button:not([disabled])'));
        if (!controls.length) return;
        event.preventDefault();
        const currentIndex = controls.indexOf(document.activeElement);
        const direction = event.shiftKey ? -1 : 1;
        const nextIndex = (currentIndex + direction + controls.length) % controls.length;
        controls[nextIndex].focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [finish, goBack, goNext, step]);

  const showDocument = step === 1;
  const showNetwork = step === 2;

  return (
    <motion.section
      className={`sp-intro sp-intro--step-${step} ${exiting ? 'sp-intro--exiting' : ''}`}
      role="dialog"
      aria-modal="true"
      aria-label="SmartPYQ introduction"
      initial={{ opacity: 0 }}
      animate={{ opacity: exiting ? 0 : 1 }}
      transition={{ duration: reducedMotion ? 0.2 : 0.52, ease: [0.22, 1, 0.36, 1] }}
      onClick={(event) => {
        if (event.target.closest('button')) return;
        goNext();
      }}
    >
      <img className="sp-intro__background" src="/intro-background.webp" alt="" aria-hidden="true" />
      <div className="sp-intro__vignette" aria-hidden="true" />
      <div className="sp-intro__aurora sp-intro__aurora--left" aria-hidden="true" />
      <div className="sp-intro__aurora sp-intro__aurora--right" aria-hidden="true" />
      {!reducedMotion && (
        <div className="sp-intro__light-drops" aria-hidden="true">
          {Array.from({ length: 7 }, (_, index) => <i key={index} />)}
        </div>
      )}
      {!reducedMotion && <IntroParticles exiting={exiting} converging={step === 4} reducedMotion={false} />}

      {/* Letterbox cinema presentation. Decorative only: the matte bars crop the
          composition to a widescreen frame that opens as the reel starts and
          closes as it ends, with grain and a projector-lit screen edge. */}
      <div className="sp-intro__grain" aria-hidden="true" />
      <div className="sp-intro__frame" aria-hidden="true" />
      <div className="sp-intro__matte sp-intro__matte--top" aria-hidden="true" />
      <div className="sp-intro__matte sp-intro__matte--bottom" aria-hidden="true" />
      <div className="sp-intro__hud" aria-hidden="true">
        <span className="sp-intro__hud-label">SmartPYQ presents</span>
        <span className="sp-intro__hud-count">
          {String(step + 1).padStart(2, '0')} / {String(TOTAL_STEPS).padStart(2, '0')}
        </span>
      </div>

      {!reducedMotion && step < 4 && (
        <div className="sp-intro__academic" aria-hidden="true">
          <div className="sp-intro__paper sp-intro__paper--one"><b>PYQ</b><i /><i /><i /><span>✓</span></div>
          {showDocument && (
            <div className="sp-intro__question-document">
              <b>PYQ QUESTION PAPER</b>
              <span>Question 01</span><i />
              <span>Question 02</span><i />
              <span>Question 03</span><i />
              <span>Question 04</span><i />
              <u aria-hidden="true" />
            </div>
          )}
          <div className="sp-intro__paper sp-intro__paper--two"><b>01</b><i /><i /><span>?</span></div>
          <span className="sp-intro__symbol sp-intro__symbol--sum">∑</span>
          <span className="sp-intro__symbol sp-intro__symbol--function">ƒ(x)</span>
          {showNetwork && (
            <svg className="sp-intro__network" viewBox="0 0 900 540" fill="none">
              <g className="sp-intro__network-lines">
                <path d="M80 340L202 244L334 302L471 180L618 259L794 138" />
                <path d="M202 244L274 102L471 180L566 77" />
                <path d="M334 302L422 430L618 259L748 405" />
              </g>
              <g className="sp-intro__network-nodes">
                {[['80','340'],['202','244'],['334','302'],['471','180'],['618','259'],['794','138'],['274','102'],['566','77'],['422','430'],['748','405']].map(([cx, cy], index) => <circle key={index} cx={cx} cy={cy} r={index === 3 ? 5 : 3} />)}
              </g>
            </svg>
          )}
        </div>
      )}

      <p className="sp-intro__sr-only" aria-live="polite">
        Scene {step + 1} of {TOTAL_STEPS}: {INTRO_SCENES[step].label}
      </p>

      <AnimatePresence mode="wait">
        {step <= 2 && <IntroTypingText key={`typing-${step}`} step={step} reducedMotion={reducedMotion} />}
        {step === 3 && <IntroAnalysisVisual key="analysis" reducedMotion={reducedMotion} />}
        {step === 4 && <IntroLogo key="logo" reducedMotion={reducedMotion} onEnter={() => finish('completed', step)} />}
      </AnimatePresence>

      {step < 4 && (
        <nav className="sp-intro__navigation" aria-label="Intro scenes">
          <div className="sp-intro__navigation-actions">
            {step > 0 && <button type="button" className="sp-intro__back" onClick={goBack}>← Back</button>}
          </div>
          <p className="sp-intro__click-hint">Click anywhere to continue</p>
        </nav>
      )}

      <button ref={skipRef} className="sp-intro__skip" type="button" onClick={() => finish('skipped', step)}>
        Skip Intro <span aria-hidden="true">→</span>
      </button>
    </motion.section>
  );
}

export default withMotionPreference(SmartPYQIntro);
