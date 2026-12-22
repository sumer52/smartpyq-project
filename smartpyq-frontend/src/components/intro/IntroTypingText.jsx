import React from 'react';
import { motion } from 'framer-motion';

const LINES = [
  {
    label: 'Welcome to SmartPYQ',
    segments: [
      { text: 'WELCOME TO ', tone: 'primary' },
      { text: 'SMARTPYQ', tone: 'violet' },
    ],
    support: 'Your AI-powered exam preparation platform for Osmania University students. Find previous-year question papers (PYQs), explore repeated topics and practise - all in one place.',
  },
  {
    label: 'Find previous-year question papers',
    segments: [
      { text: 'FIND ', tone: 'primary' },
      { text: 'PAST PAPERS.', tone: 'lavender' },
    ],
    support: 'Stop searching through scattered files. Choose your course, semester, subject and exam year to find available papers.',
  },
  {
    label: 'Find exam patterns',
    segments: [
      { text: 'FIND ', tone: 'primary' },
      { text: 'EXAM ', tone: 'lavender' },
      { text: 'PATTERNS.', tone: 'gradient-strong' },
    ],
    support: 'Use AI to find repeated questions, similar topics and past exam patterns. Past papers cannot guarantee future exam questions.',
  },
];

const RISE_MS = 0.72;
const STAGGER_S = 0.11;

export default function IntroTypingText({ step = 0, reducedMotion = false }) {
  const line = LINES[Math.min(step, LINES.length - 1)];
  const fullText = line.segments.map((segment) => segment.text).join('');
  const supportDelay = reducedMotion ? 0 : line.segments.length * STAGGER_S + RISE_MS * 0.55;

  return (
    <motion.section
      className={`sp-intro__typing-scene sp-intro__typing-scene--${step}`}
      aria-label={line.label}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: reducedMotion ? 0.18 : 0.38, ease: [0.22, 1, 0.36, 1] }}
    >
      <p className="sp-intro__system-label">{step === 0 ? 'OSMANIA UNIVERSITY · EXAM PREPARATION' : step === 1 ? 'QUESTION PAPER LIBRARY' : 'AI QUESTION INTELLIGENCE'}</p>
      {step === 0 && (
        <motion.div
          className="sp-intro__hub-path"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reducedMotion ? 0.2 : 0.55, ease: [0.22, 1, 0.36, 1] }}
          aria-label="Find papers, analyze patterns, practice questions"
        >
          {['FIND PAPERS', 'PLAN YOUR EXAM', 'ASK AI'].map((item, index) => (
            <React.Fragment key={item}>
              {index > 0 && <i aria-hidden="true">→</i>}
              <span>{item}</span>
            </React.Fragment>
          ))}
        </motion.div>
      )}
      <div className="sp-intro__typing-line">
        <span className="sp-intro__typing-ghost" aria-hidden="true">{fullText}</span>
        <span className="sp-intro__typing-visible">
          {line.segments.map((segment, index) => (
            <span className="sp-intro__reveal" key={`${segment.text}-${index}`}>
              <motion.span
                className={`sp-intro__typed-segment sp-intro__typed-segment--${segment.tone}`}
                initial={reducedMotion ? false : { y: '112%' }}
                animate={{ y: '0%' }}
                transition={{ duration: reducedMotion ? 0 : RISE_MS, delay: index * STAGGER_S, ease: [0.16, 1, 0.3, 1] }}
              >
                {segment.text}
              </motion.span>
            </span>
          ))}
        </span>
      </div>
      <motion.p
        className="sp-intro__typing-support"
        style={{ maxWidth: 560, fontSize: 'clamp(.94rem, 1.5vw, 1.12rem)', lineHeight: 1.6, color: '#E8DFEE' }}
        initial={reducedMotion ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reducedMotion ? 0.18 : 0.5, delay: supportDelay, ease: [0.22, 1, 0.36, 1] }}
      >
        {line.support}
      </motion.p>
      {step === 0 && <p style={{ marginTop: 18, fontSize: '0.85rem', color: '#D2BBFF' }}>Tap or click anywhere to continue →</p>}
      {step > 0 && (
        <div className="sp-intro__processing" aria-hidden="true">
          {(step === 1 ? ['COURSE', 'SEMESTER', 'SUBJECT', 'YEAR'] : ['PAST PAPERS', 'REPEATED TOPICS', 'PATTERNS']).map((item, index) => (
            <React.Fragment key={item}>
              {index > 0 && <i>→</i>}
              <span>{item}</span>
            </React.Fragment>
          ))}
        </div>
      )}
    </motion.section>
  );
}

