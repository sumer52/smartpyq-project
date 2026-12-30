// Never infer authenticity from approval status alone.
export const formatFileSize = (bytes) => {
  const n = Number(bytes);
  if (!Number.isFinite(n) || n <= 0) return '';
  if (n < 1024) return n + ' B';
  if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
  return (n / 1048576).toFixed(1) + ' MB';
};
export const isSamplePaper = (paper) => paper?.is_demo === true ||
  (Array.isArray(paper?.tags) && paper.tags.some(tag => ['demo','sample','synthetic'].includes(String(tag).trim().toLowerCase()))) ||
  String(paper?.file_name || '').toLowerCase().startsWith('demo_pyq_') ||
  String(paper?.description || '').toLowerCase().startsWith('demo previous-year question paper') ||
  /(?:^|[\s_-])(?:demo|sample)[\s_-]*(?:pyq|paper|question)/i.test([paper?.title, paper?.description, paper?.file_url].filter(Boolean).join(' '));
export const sampleLabel = (paper) => isSamplePaper(paper) ? 'Sample paper • not official exam history' : null;
