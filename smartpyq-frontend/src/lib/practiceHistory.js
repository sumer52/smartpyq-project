// Guest progress is local to this browser, never an account score or accuracy claim.
const KEY = 'smartpyq.practice.v1';
const EVENT = 'smartpyq:practice-changed';
const MAX = 200;
export function listLocalPractice() {
  try {
    const records = JSON.parse(localStorage.getItem(KEY) || '[]');
    return Array.isArray(records) ? records.filter(item => item && typeof item.id === 'string' && ['reviewed','attempted'].includes(item.status)).slice(0, MAX) : [];
  } catch { return []; }
}
export function recordLocalPractice(record) {
  if (!record || !record.question_id || !['reviewed','attempted'].includes(record.status)) return;
  const id = String(record.question_id);
  const entry = { id, question_id: id, status: record.status, question_text: String(record.question_text || '').slice(0, 500), subject: String(record.subject || '').slice(0, 150), created_at: new Date().toISOString() };
  try {
    localStorage.setItem(KEY, JSON.stringify([entry, ...listLocalPractice().filter(item => item.id !== id)].slice(0, MAX)));
    window.dispatchEvent(new CustomEvent(EVENT));
  } catch { /* storage blocked: in-session progress still works */ }
}
export function clearLocalPractice() {
  try { localStorage.removeItem(KEY); window.dispatchEvent(new CustomEvent(EVENT)); } catch { /* private mode */ }
}
export function subscribeLocalPractice(listener) {
  window.addEventListener(EVENT, listener);
  window.addEventListener('storage', listener);
  return () => { window.removeEventListener(EVENT, listener); window.removeEventListener('storage', listener); };
}
export function recordChatPractice(state, previous, query) {
  const id = state?.last_attempt_id;
  if (!id || id !== previous?.practice_id || !/^(reviewed|needs? practice)[.!?\s]*$/i.test(String(query).trim())) return;
  recordLocalPractice({ question_id: id, status: /^reviewed/i.test(query) ? 'reviewed' : 'attempted', subject: previous.subject || state.subject, question_text: '' });
}
