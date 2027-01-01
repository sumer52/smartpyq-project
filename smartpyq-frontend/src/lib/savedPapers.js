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

const write = (items) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(items));
  } catch {
    // Do not claim a successful save when the browser rejected the write.
    throw new Error("Could not update saved papers on this device. Check browser storage and try again.");
  }
  window.dispatchEvent(new CustomEvent(EVENT));
};

export const listSavedPapers = () => read();

export const isPaperSaved = (id) => read().some((item) => String(item.id) === String(id));

export const toggleSavedPaper = (paper) => {
  if (!paper || paper.id == null) return false;
  const items = read();
  const exists = items.some((item) => String(item.id) === String(paper.id));
  if (exists) {
    write(items.filter((item) => String(item.id) !== String(paper.id)));
    return false;
  }
  write([
    {
      id: paper.id,
      title: paper.title || 'Question paper',
      subject: paper.subject || '',
      stream: paper.stream || '',
      semester: paper.semester || '',
      year: paper.year || '',
      university: paper.university || '',
      savedAt: new Date().toISOString(),
    },
    ...items,
  ]);
  return true;
};

// Clear atomically rather than toggling each item, which could leave a partially cleared list.
export const clearSavedPapers = () => write([]);

export const subscribeSavedPapers = (handler) => {
  window.addEventListener(EVENT, handler);
  window.addEventListener('storage', handler);
  return () => {
    window.removeEventListener(EVENT, handler);
    window.removeEventListener('storage', handler);
  };
};

export default { listSavedPapers, isPaperSaved, toggleSavedPaper, clearSavedPapers, subscribeSavedPapers };
