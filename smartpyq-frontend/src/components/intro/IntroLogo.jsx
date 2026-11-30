import React from 'react';
import { motion } from 'framer-motion';

const cinematicEase = [0.22, 1, 0.36, 1];

// Kinetic logo lockup (#20). The badge is one artwork, but it is laid out in
// three bands — mascot emblem, "Smart PYQ" wordmark, "Learn Smarter · Score
// Better" banner. A CSS clip that starts at 44% shows only the emblem, so the
// scene opens on the symbol arriving, then unveils downward through the
// wordmark and finishes on the banner, before the support line and the Enter
// action land. The wipe is a CSS keyframe animation (see .sp-intro__logo in
// intro.css) because browsers interpolate `inset()` natively; the emblem's
// slight settle stays on framer below.
export default function IntroLogo({ reducedMotion, onEnter }) {
  return (
    <motion.div
      className="sp-intro__brand"
      initial={{ opacity: 0, scale: reducedMotion ? 1 : 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 1.018 }}
      transition={{ duration: reducedMotion ? 0.35 : 0.85, ease: cinematicEase }}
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
        src="/logo.webp"
        alt="SmartPYQ — Learn Smarter, Score Better"
        initial={{ scale: reducedMotion ? 1 : 1.02 }}
        animate={{ scale: 1 }}
        transition={{ duration: reducedMotion ? 0 : 1.6, delay: reducedMotion ? 0 : 0.25, ease: cinematicEase }}
      />
      <motion.p
        className="sp-intro__brand-support"
        initial={{ opacity: 0, y: reducedMotion ? 0 : 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reducedMotion ? 0.25 : 0.45, delay: reducedMotion ? 0 : 1.6, ease: cinematicEase }}
      >
        Analyze papers. Find patterns.
      </motion.p>
      <motion.button
        type="button"
        className="sp-intro__enter"
        onClick={onEnter}
        initial={{ opacity: 0, y: reducedMotion ? 0 : 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: reducedMotion ? 0 : 1.85, ease: cinematicEase }}
      >
        Enter SmartPYQ <span aria-hidden="true">→</span>
      </motion.button>
    </motion.div>
  );
}
