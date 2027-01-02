// Demo/model papers are kept in the library (user decision: demo papers
// for all streams/subjects/years) but must be labelled everywhere they
// appear and never counted or ranked as real papers. Detection mirrors the
// backend is_demo flag; the tag/title/description fallback covers older
// cached payloads and the production backend until it redeploys.
export const DEMO_NOTICE = 'Model paper — not a real Osmania University paper.';
// Osmania University model-paper pattern (all streams; may vary by subject/regulation).
export const MODEL_PATTERN = 'Part A: answer any 5 of 8 (4 marks each, 20 marks) · Part B: answer 5 of 10 (12 marks each, 60 marks) · Total 80 marks. Exact pattern may vary by subject and regulation.';

export const isDemoPaper = (paper) => {
  if (!paper) return false;
  if (typeof paper.is_demo === 'boolean') return paper.is_demo;
  const tags = Array.isArray(paper.tags) ? paper.tags : [];
  return tags.some((tag) => ['demo', 'sample', 'model', 'synthetic', 'demo-catalog'].includes(String(tag).trim().toLowerCase()))
    || /^demo paper\b/i.test(paper.title || '')
    || /^demo (paper|previous-year question paper)\b/i.test(paper.description || '')
    || /^model paper\b/i.test(paper.description || '')
    || /^(demo|sample)[-_]/.test(paper.file_name || '');
};

// Real papers always show before demo papers, whatever the source order.
export const realFirst = (papers) => [...(papers || [])].sort(
  (a, b) => Number(isDemoPaper(a)) - Number(isDemoPaper(b)),
);

export const splitPaperCounts = (papers) => (papers || []).reduce(
  (counts, paper) => {
    counts.total += 1;
    if (isDemoPaper(paper)) counts.demo += 1;
    else counts.real += 1;
    return counts;
  },
  { total: 0, real: 0, demo: 0 },
);

// Honest count label for a catalog node ({paper_count, real_paper_count,
// demo_paper_count}). When the backend has not sent the split yet (older
// production backend), fall back to the plain total instead of guessing.
export const paperCountLabel = (node, { empty = 'Browse subjects' } = {}) => {
  const total = Number(node?.paper_count) || 0;
  if (!total) return empty;
  const real = node?.real_paper_count;
  const demo = node?.demo_paper_count;
  if (!Number.isFinite(Number(real)) || !Number.isFinite(Number(demo)) || real == null || demo == null) {
    return `${total} paper${total === 1 ? '' : 's'}`;
  }
  if (!Number(real) && Number(demo)) return `${demo} model paper${Number(demo) === 1 ? '' : 's'}`;
  if (Number(real) && Number(demo)) return `${real} real · ${demo} model`;
  return `${real} real paper${Number(real) === 1 ? '' : 's'}`;
};

export const SAMPLE_PATTERN = MODEL_PATTERN;
