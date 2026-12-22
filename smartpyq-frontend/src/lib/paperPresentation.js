// Published does not mean verified as an authentic historical exam paper.
export const isSamplePaper = (paper) => /(?:^|[\s(:—-])(?:demo|sample|synthetic)\s+(?:previous[- ]year\s+)?(?:question\s+)?paper\b|^(?:demo|sample|synthetic)\s*[:—-]/i.test(
  [paper?.title, paper?.description].filter(Boolean).join(' ')
);

export const formatFileSize = (bytes) => {
  const size = Number(bytes);
  if (!Number.isFinite(size) || size <= 0) return '';
  if (size < 1024) return `${Math.round(size)} B`;
  if (size < 1048576) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1048576).toFixed(1)} MB`;
};
