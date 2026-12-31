// Saved papers for guests and students. The list is stored in this browser, so
// saving works without an account. A custom event keeps every mounted view in
// sync when a paper is saved or removed.
const KEY = 'smartpyq.savedPapers.v1';
const EVENT = 'smartpyq:saved-papers-changed';

const read = () => {
  try {
    const raw = localStorage.getItem(KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((item) => item && item.id != null) : [];
  } catch {
    return [];
  }
};

const write = items => {
  localStorage.setItem(KEY, JSON.stringify(items));
  window.dispatchEvent(new CustomEvent(EVENT));
};
export const listSavedPapers = () => read();
export const isPaperSaved = id => read().some(item => String(item.id) === String(id));
export function setPaperSaved(paper, saved) {
  if (!paper || paper.id == null) throw new Error('Invalid paper');
  const items = read().filter(item => String(item.id) !== String(paper.id));
  if (saved) items.unshift({id:paper.id,title:paper.title || 'Question paper',subject:paper.subject || '',stream:paper.stream || '',semester:paper.semester || '',year:paper.year || '',university:paper.university || '',specialization:paper.specialization || '',savedAt:new Date().toISOString()});
  write(items);
  return saved;
}
export const toggleSavedPaper = paper => {
  if (!paper || paper.id == null) return false;
  const existing=isPaperSaved(paper.id);
  try { return setPaperSaved(paper,!existing); }
  catch { return existing; }
};
export const clearSavedPapers = () => write([]);
export const subscribeSavedPapers = (handler) => {
  window.addEventListener(EVENT, handler);
  window.addEventListener('storage', handler);
  return () => {
    window.removeEventListener(EVENT, handler);
    window.removeEventListener('storage', handler);
  };
};

export default { listSavedPapers, isPaperSaved, toggleSavedPaper, subscribeSavedPapers };
