export const STUDY_MODES = ['auto', 'plan', 'analysis', 'search', 'doubt'];

// Human-readable prompt only. Internal paper IDs never appear in the URL
// or the visible prompt; exact paper selection travels in router state
// and is sent to the backend as study_state (explicit_selection).
export function studyLink(mode = 'auto', prompt = '') {
  const params = new URLSearchParams({ mode: STUDY_MODES.includes(mode) ? mode : 'auto' });
  if (prompt.trim()) params.set('prompt', prompt.trim().slice(0, 3500));
  return '/ai?' + params.toString();
}

export const validPaperIds = (ids) => Array.from(new Set(
  (Array.isArray(ids) ? ids : String(ids || '').split(','))
    .map(Number).filter((id) => Number.isSafeInteger(id) && id > 0),
)).slice(0, 6);

// Router navigation object for Link/navigate: { to, state }.
export function studyNavigation(mode, prompt, paperIds) {
  const ids = validPaperIds(paperIds);
  return {
    to: studyLink(mode, prompt),
    state: ids.length ? { studyPaperIds: ids, studyMode: mode } : undefined,
  };
}

// e.g. paperStudyLabel('Analyze', { subject: 'Computer Science', semester: 'sem5', years: [2023, 2024] })
export function paperStudyLabel(action, { subject, semester, years, title } = {}) {
  if (title) return `${action} “${title}”`;
  const sem = semester ? String(semester).replace(/^sem(?:ester)?\s*/i, 'Semester ') : '';
  const yrs = Array.isArray(years) && years.length ? ` (${[...new Set(years)].sort().join(', ')})` : '';
  const scope = [subject, sem].filter(Boolean).join(' — ');
  return scope ? `${action} ${scope} papers${yrs}` : `${action} the selected papers`;
}
