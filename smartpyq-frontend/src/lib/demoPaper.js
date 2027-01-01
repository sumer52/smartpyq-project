// Demo/sample papers are kept in the library (user decision) but must be
// labelled everywhere they appear. Detection mirrors the backend is_demo
// flag; the tag/description fallback covers older cached payloads.
export const isDemoPaper = (paper) => {
  if (!paper) return false;
  if (typeof paper.is_demo === 'boolean') return paper.is_demo;
  const tags = Array.isArray(paper.tags) ? paper.tags : [];
  return tags.some((tag) => ['demo', 'sample', 'synthetic'].includes(String(tag).trim().toLowerCase()))
    || /^demo previous-year question paper/i.test(paper.description || '');
};
