import React from 'react';
import { motion } from 'framer-motion';

const cinematicEase = [0.22, 1, 0.36, 1];

// Kinetic logo lockup (#20). One artwork, three bands — mascot emblem,
// "Smart PYQ" wordmark, "Learn Smarter · Score Better" banner. The scene opens
// on the emblem alone inside a circular iris, then the iris opens outward
// through the wordmark and finishes on the banner (see spLockupOpen in
// intro.css), ending on a single glint that settles the lockup. Only after that
// does the tagline arrive, then the Enter action.
//
// The iris is a CSS keyframe animation because browsers interpolate `circle()`
// natively — the same keyframes handed to framer jumped straight to the end.
// The emblem's own settle and the closing glint stay on CSS as well, so a
// paused frame shows exactly what plays.
export default function IntroLogo({ reducedMotion, onEnter }) {
  return (
    <motion.div
      className="sp-intro__brand"
      initial={{ opacity: 0, scale: reducedMotion ? 1 : 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 1.018 }}
      transition={{ duration: reducedMotion ? 0.35 : 0.7, ease: cinematicEase }}
    >
      <motion.div
        className="sp-intro__brand-halo"
        aria-hidden="true"
        initial={{ opacity: 0, scale: 0.72 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: reducedMotion ? 0.3 : 1.25, ease: cinematicEase }}
      />
      <motion.img
        className="sp-intro__logo"
        src="/smartpyq-logo.svg"
        width={458}
        height={112}
        alt="SmartPYQ"
        initial={{ scale: reducedMotion ? 1 : 1.05 }}
        animate={{ scale: 1 }}
        transition={{ duration: reducedMotion ? 0 : 1.9, delay: reducedMotion ? 0 : 0.2, ease: cinematicEase }}
      />
      <motion.p
        className="sp-intro__brand-support"
        initial={{ opacity: 0, y: reducedMotion ? 0 : 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reducedMotion ? 0.25 : 0.45, delay: reducedMotion ? 0 : 1.7, ease: cinematicEase }}
      >
        Analyze papers. Find patterns.
      </motion.p>
      <motion.button
        type="button"
        className="sp-intro__enter"
        onClick={onEnter}
        initial={{ opacity: 0, y: reducedMotion ? 0 : 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: reducedMotion ? 0 : 1.95, ease: cinematicEase }}
      >
        Enter SmartPYQ <span aria-hidden="true">→</span>
      </motion.button>
    </motion.div>
  );
}
