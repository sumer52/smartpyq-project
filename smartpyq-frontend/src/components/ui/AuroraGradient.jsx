// Lightweight, deterministic accent: one finite, compositor-friendly reveal.
// Decorative only; the application remains fully readable without motion.
export default function AuroraGradient({ className = '' }) {
  return <div className={`study-aurora ${className}`} aria-hidden="true" />;
}
