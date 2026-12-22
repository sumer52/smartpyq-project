export const STUDY_MODES = ['auto', 'plan', 'analysis', 'practice', 'search', 'doubt'];
export function studyLink(mode = 'auto', prompt = '') {
  const params = new URLSearchParams({ mode: STUDY_MODES.includes(mode) ? mode : 'auto' });
  if (prompt.trim()) params.set('prompt', prompt.trim().slice(0, 3500));
  return '/ai?' + params.toString();
}
export function paperStudyPrompt(action, ids) {
  const valid = Array.from(new Set((Array.isArray(ids) ? ids : String(ids || '').split(',')).map(Number).filter(id => Number.isSafeInteger(id) && id > 0)));
  return valid.length && valid.length <= 6 ? action + ' paper IDs ' + valid.join(', ') : action;
}
