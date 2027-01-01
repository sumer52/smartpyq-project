import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

// One place for the student's course choice: stream, specialization, semester
// and subject. It is kept in this browser so Home, Papers and AI
// Analysis use the same selection. Guests keep it for the session; there is no
// account requirement to browse papers.
const STORAGE_KEY = 'smartpyq.academic.v1';
const EMPTY = { stream: '', specialization: '', semester: '', subject: '', year: '' };

const AcademicContext = createContext(null);

const readStored = () => {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return EMPTY;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return EMPTY;
    return {
      stream: String(parsed.stream || ''),
      specialization: String(parsed.specialization || ''),
      semester: String(parsed.semester || ''),
      subject: String(parsed.subject || ''),
      year: String(parsed.year || ''),
    };
  } catch {
    return EMPTY;
  }
};

export const useAcademicContext = () => {
  const value = useContext(AcademicContext);
  if (!value) throw new Error('useAcademicContext must be used inside AcademicProvider');
  return value;
};

export const AcademicProvider = ({ children }) => {
  const [selection, setSelection] = useState(readStored);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(selection));
    } catch {
      /* private mode: the selection stays in memory for this page */
    }
  }, [selection]);

  // update merges a patch. Changing a parent level clears the levels below it,
  // so a paper can never carry a semester from a different course.
  const update = useCallback((patch) => {
    setSelection((current) => {
      const next = { ...current, ...patch };
      if ('stream' in patch && patch.stream !== current.stream) {
        if (!('specialization' in patch)) next.specialization = '';
        if (!('semester' in patch)) next.semester = '';
        if (!('subject' in patch)) next.subject = '';
      }
      if ('specialization' in patch && patch.specialization !== current.specialization) {
        if (!('semester' in patch)) next.semester = '';
        if (!('subject' in patch)) next.subject = '';
      }
      if ('semester' in patch && patch.semester !== current.semester) {
        if (!('subject' in patch)) next.subject = '';
      }
      return next;
    });
  }, []);

  const clear = useCallback(() => setSelection(EMPTY), []);

  const value = useMemo(
    () => ({ selection, update, clear, hasContext: Boolean(selection.stream || selection.semester || selection.subject || selection.year) }),
    [selection, update, clear],
  );

  return <AcademicContext.Provider value={value}>{children}</AcademicContext.Provider>;
};

export default AcademicContext;
