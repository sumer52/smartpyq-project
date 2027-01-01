// Demo/sample papers are kept in the library (user decision) but must be
// labelled everywhere they appear so nobody mistakes them for original
// university papers. Detection mirrors the backend (is_demo flag); the
// tag/title fallback covers older cached payloads without the flag.
import { isDemoPaper } from '../lib/demoPaper.js';

export { isDemoPaper };

export default function DemoBadge({ paper, isDemo, className = '' }) {
  const demo = typeof isDemo === 'boolean' ? isDemo : isDemoPaper(paper);
  if (!demo) return null;
  return (
    <span
      className={`inline-flex items-center rounded-full border border-amber-600/40 bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-900 ${className}`}
      title="Sample paper created for demonstration — not an original university question paper"
    >
      Demo paper
    </span>
  );
}
