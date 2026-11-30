import React from 'react';
import { motion } from 'framer-motion';

const LINES = [
  {
    label: 'Welcome to SmartPYQ',
    segments: [
      { text: 'WELCOME TO ', tone: 'primary' },
      { text: 'SMARTPYQ', tone: 'violet' },
    ],
    support: 'AI-powered PYQ analysis for smarter exam preparation.',
  },
  {
    label: 'Analyze PYQ question papers',
    segments: [
      { text: 'ANALYZE ', tone: 'primary' },
      { text: 'PYQ QUESTION PAPERS.', tone: 'lavender' },
    ],
    support: 'Question papers become structured exam data.',
  },
  {
    label: 'Predict exam patterns',
    segments: [
      { text: 'PREDICT ', tone: 'primary' },
      { text: 'EXAM ', tone: 'lavender' },
      { text: 'PATTERNS.', tone: 'gradient-strong' },
    ],
    support: 'Turn past-paper evidence into clear preparation priorities.',
  },
];

// Kinetic title card: "Stacked Reveal" — every segment rises out of its own
// overflow mask, one line after another, instead of being typed character by
// character. A mask per segment (rather than per word) keeps the tone colours,
// the trailing word spaces and the line's measured width exactly as before.
const RISE_MS = 0.72; // one segment's rise
const STAGGER_S = 0.11; // delay between stacked segments

export default function IntroTypingText({ step = 0, reducedMotion = false }) {
  const line = LINES[Math.min(step, LINES.length - 1)];
  const fullText = line.segments.map((segment) => segment.text).join('');
  // The support line waits until the last segment has mostly landed.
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
      <p className="sp-intro__system-label">SMARTPYQ ANALYSIS ENGINE</p>
      {step === 0 && (
        <motion.div
          className="sp-intro__hub-path"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reducedMotion ? 0.2 : 0.55, ease: [0.22, 1, 0.36, 1] }}
          aria-label="PYQ Hub: Year, Stream, Subject, PYQ"
        >
          {['PYQ HUB', 'YEAR', 'STREAM', 'SUBJECT', 'PYQ'].map((item, index) => (
            <React.Fragment key={item}>
              {index > 0 && <i aria-hidden="true">→</i>}
              <span>{item}</span>
            </React.Fragment>
          ))}
        </motion.div>
      )}
      <div className="sp-intro__typing-line">
        {/* Reserves the exact final size so the reveal cannot shift the layout. */}
        <span className="sp-intro__typing-ghost" aria-hidden="true">{fullText}</span>
        <span className="sp-intro__typing-visible">
          {line.segments.map((segment, index) => (
            <span className="sp-intro__reveal" key={`${segment.text}-${index}`}>
              <motion.span
                className={`sp-intro__typed-segment sp-intro__typed-segment--${segment.tone}`}
                initial={reducedMotion ? false : { y: '112%' }}
                animate={{ y: '0%' }}
                transition={{
                  duration: reducedMotion ? 0 : RISE_MS,
                  delay: index * STAGGER_S,
                  ease: [0.16, 1, 0.3, 1],
                }}
              >
                {segment.text}
              </motion.span>
            </span>
          ))}
        </span>
      </div>
      <motion.p
        className="sp-intro__typing-support"
        initial={reducedMotion ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reducedMotion ? 0.18 : 0.5, delay: supportDelay, ease: [0.22, 1, 0.36, 1] }}
      >
        {line.support}
      </motion.p>
      <div className="sp-intro__processing" aria-hidden="true">
        {['PYQ PAPER', 'SUBJECT', 'TOPIC', 'FREQUENCY', 'PATTERN'].map((item, index) => (
          <React.Fragment key={item}>
            {index > 0 && <i>→</i>}
            <span>{item}</span>
          </React.Fragment>
        ))}
      </div>
    </motion.section>
  );
}
