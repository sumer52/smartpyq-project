import StudyCallout from './chat/StudyCallout';
import DemoBadge from './DemoBadge';
import { isDemoPaper, paperCountLabel, realFirst, splitPaperCounts } from '../lib/demoPaper.js';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronLeft, ChevronRight, Search, BookOpen, Calendar, GraduationCap, FileText, Download, Eye, Flame, CheckSquare, Loader2, X, Upload, Printer, RotateCcw, } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { getStreamIcon } from '../data/streamIcons';
import { getSyllabus, patternForSubject } from '../data/syllabusData.js';
import { getPyqIndex } from '../data/pyqIndexData.js';
import { useAcademicContext } from '../contexts/AcademicContext';
import { academicScope, groupCourses, levelKey, listScopedPapers, mergeAcademicCatalog, rememberAcademicCatalog, validateCatalog, yearCountsFor } from '../lib/academicCatalog';
import { apiClient } from '../lib/api';
import SpotlightCard from './ui/SpotlightCard';
import MagneticButton from './ui/MagneticButton';
import { Skeleton } from './ui/Loaders';
import { ErrorState, LoadingState } from './feedback/States';
import { Dialog, DialogContent, DialogTitle } from './ui/dialog';

// ---------------------------------------------------------------------------
// URL contract
//   /pyq?q=dbms                      paper search (finds papers directly)
//   /pyq?course=B.Sc                       choose a stream (MSCS/MPC/MSDS/...)
//   /pyq?stream=B.Sc MSCS&specialization=Batch Year 2024&semester=sem3&subject=...
//   /pyq?...&year=2023               papers for that selection
// Every level of the tree is a real, shareable URL, and browser Back walks up
// the tree because the level is derived from these params.
// ---------------------------------------------------------------------------

const PARAM_KEYS = ['q', 'course', 'stream', 'specialization', 'semester', 'subject', 'year'];

// Compare catalog values loosely: HomePage still links with catalog ids like
// "bsc"/"sem3", while the database stores "B.Sc"/"sem3".
const slug = levelKey;

// Papers whose specialization was never recorded are labelled honestly
// instead of pretending they belong to a named specialization.
const displayName = (name, fallback = 'Not recorded') =>
  (name && name.trim() && name.trim().toLowerCase() !== 'unspecified' ? name : fallback);
const specName = (name) => displayName(name, 'Specialization not recorded');

const prettySemester = (name) => {
  const match = /^sem(?:ester)?\s*(\d+)$/i.exec(name || '');
  return match ? `Sem ${match[1]}` : displayName(name);
};

const formatFileSize = (bytes) => (bytes ? `${(bytes / 1048576).toFixed(1)} MB` : '');

// Syllabus / PYQ topic text arrives as one crammed line per unit
// ("Unit I: Title — topic; topic; topic"). Split it into a heading plus a
// bullet list so students can actually read it. Formatting only: the words
// themselves are never changed or invented.
const splitTopics = (text) => String(text || '')
  .split(';')
  .map((topic) => topic.trim().replace(/\.$/, ''))
  .filter(Boolean);

const parseSyllabusUnit = (line) => {
  const match = /^(Unit\s+[IVX0-9]+)\s*[:\-–—]\s*(.*)$/i.exec(String(line || '').trim());
  if (!match) return { heading: '', title: '', topics: splitTopics(line) };
  const rest = match[2].trim();
  const dash = rest.split(/\s+[—–-]\s+/);
  if (dash.length > 1 && dash[0].length <= 90 && !dash[0].includes(';')) {
    return { heading: match[1], title: dash[0].trim(), topics: splitTopics(dash.slice(1).join(' — ')) };
  }
  return { heading: match[1], title: '', topics: splitTopics(rest) };
};

// Collected paper labels sometimes lost their month prefix ("-2024").
// Show the year plainly instead of a dangling dash.
const cleanPaperLabel = (label) => String(label || '').trim().replace(/^-\s*/, '');

// Some collected labels carry internal collection notes instead of a real
// exam header. Show the honest fact (month/year not stated) without the
// internal wording, and never invent a date.
const paperLabelForDisplay = (label) => {
  const text = cleanPaperLabel(label);
  if (/archive label|verify printed header/i.test(text)) {
    return 'Exam month/year not stated on the collected paper';
  }
  return text;
};

const isModelPaperLabel = (label) => /\b(model|sample)\b/i.test(label || '');

// The collected previous-paper index for a subject: paper details and, when
// collected, Part A/B topics. This is NOT a downloadable paper file — the
// library (PYQs button) holds files. Both surfaces render this same section
// so the syllabus dialog and the PYQ page can never contradict each other.
const PyqIndexSection = ({ pyq, libraryCount = 0 }) => {
  if (!pyq) return null;
  const partA = splitTopics(pyq.partA);
  const partB = splitTopics(pyq.partB);
  const model = isModelPaperLabel(pyq.paper);
  return (
    <section aria-label="Previous year paper index" className="rounded-xl border border-[#F0DFC4] bg-[#FFF6E8] p-4 text-left">
      <h3 className="text-base font-bold text-[#1E2A44]">
        Previous year paper — collected index
        {model && <span className="ml-2 rounded bg-amber-500/20 px-1.5 py-0.5 text-xs font-semibold text-amber-200">Model</span>}
      </h3>
      {model && (
        <p className="mt-1 text-sm text-gray-300">Model paper — not a real Osmania University paper.</p>
      )}
      <p className="mt-1 break-words"><span className="text-gray-400">Paper:</span> {paperLabelForDisplay(pyq.paper)}</p>
      {pyq.structure && <p className="break-words text-gray-300"><span className="text-gray-400">Pattern:</span> {pyq.structure}</p>}
      {partA.length > 0 && (
        <>
          <h4 className="mt-3 font-semibold text-[#1E2A44]">Part A topics</h4>
          <ul className="mt-1 list-disc space-y-1.5 pl-5 marker:text-gray-500">
            {partA.map((topic) => <li key={topic} className="break-words">{topic}</li>)}
          </ul>
        </>
      )}
      {partB.length > 0 && (
        <>
          <h4 className="mt-3 font-semibold text-[#1E2A44]">Part B topics</h4>
          <ul className="mt-1 list-disc space-y-1.5 pl-5 marker:text-gray-500">
            {partB.map((topic) => <li key={topic} className="break-words">{topic}</li>)}
          </ul>
        </>
      )}
      <p className="mt-3 text-xs leading-relaxed text-gray-500">
        {partA.length === 0 && partB.length === 0
          ? 'Only the paper details above have been collected so far — the topic list is not added yet. '
          : ''}
        {libraryCount > 0
          ? 'Paper files for this subject are in the PYQ library — open them with the PYQs button.'
          : 'The full paper file is not in the PYQ library yet; this index is what has been collected so far.'}
      </p>
    </section>
  );
};

// A model paper for EVERY subject, so no subject page is a dead end.
// Built only from what is already collected for that subject: syllabus
// units first, then previous-paper topics, then an honest subject outline
// while topics are still being added. It is practice material in the
// Osmania pattern — never a real Osmania University paper, and it says so.
const cleanTopic = (topic) => {
  const text = String(topic || '').trim().replace(/[.;:,]+$/, '');
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : '';
};

const ModelPaperSection = ({ subject, units, pyq }) => {
  const syllabusTopics = (units || []).flatMap((unit) => unit.topics.map(cleanTopic)).filter(Boolean);
  const pyqTopics = [...splitTopics(pyq?.partA), ...splitTopics(pyq?.partB)].map(cleanTopic).filter(Boolean);
  const topics = syllabusTopics.length ? syllabusTopics : pyqTopics;
  const source = syllabusTopics.length
    ? 'Built from the syllabus units above, so you can practise the pattern topic by topic.'
    : pyqTopics.length
      ? 'Built from the previous-paper topics collected for this subject, so you can practise the pattern topic by topic.'
      : `Syllabus topics for ${subject} are still being added, so this is the model-paper outline for the subject. Questions will fill in topic by topic as the syllabus is collected.`;
  const partA = topics.slice(0, 8);
  const partB = (units || []).map((unit) => cleanTopic(unit.title || unit.topics[0])).filter(Boolean).slice(0, 5);
  const longTopics = partB.length ? partB : topics.slice(8, 13).length ? topics.slice(8, 13) : topics.slice(0, 5);
  return (
    <section aria-label="Model paper" className="rounded-xl border border-amber-500/25 bg-amber-500/[0.06] p-4">
      <h3 className="text-base font-bold text-[#1E2A44]">Model paper — {subject} <span className="ml-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-xs font-semibold text-amber-200">Model</span></h3>
      <p className="mt-1 text-sm leading-6 text-gray-300">Model paper — not a real Osmania University paper. {source}</p>
      <h4 className="mt-3 font-semibold text-[#1E2A44]">Part A — short questions (answer any 5 of 8 · 4 marks each)</h4>
      {partA.length ? (
        <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-[15px] leading-7 marker:font-semibold marker:text-gray-500">
          {partA.map((topic) => <li key={topic} className="break-words">Write a short note on: {topic}.</li>)}
        </ol>
      ) : (
        <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-[15px] leading-7 marker:font-semibold marker:text-gray-500">
          {['I','II','III','IV','V','I','II','III'].map((unit, i) => <li key={i} className="break-words">{subject} — Unit {unit}: write a short note on one key topic from this unit.</li>)}
        </ol>
      )}
      <h4 className="mt-3 font-semibold text-[#1E2A44]">Part B — long questions (answer 5 of 10 · 12 marks each)</h4>
      {longTopics.length ? (
        <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-[15px] leading-7 marker:font-semibold marker:text-gray-500">
          {longTopics.map((topic) => <li key={topic} className="break-words">Discuss in detail, with examples where suitable: {topic}. <span className="text-gray-400">(OR choice from the same unit)</span></li>)}
        </ol>
      ) : (
        <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-[15px] leading-7 marker:font-semibold marker:text-gray-500">
          {['I','II','III','IV','V'].map((unit) => <li key={unit} className="break-words">{subject} — Unit {unit}: discuss one main topic from this unit in detail, with examples where suitable. <span className="text-gray-400">(OR choice from the same unit)</span></li>)}
        </ol>
      )}
      <button type="button" className="btn btn-sm mt-3 min-h-[44px]" onClick={() => window.print()}><Printer size={15} aria-hidden="true"/> Print / save syllabus &amp; model paper as PDF</button>
    </section>
  );
};

// The last catalog the API returned, kept in the browser so the library opens
// with real paper counts instead of waiting for a (possibly sleeping) backend
// on every visit. Six hours is short enough that counts stay credible; the
// background fetch replaces them on every mount anyway.
const CATALOG_CACHE_KEY = 'smartpyq.catalog.v2';
const CATALOG_CACHE_TTL = 6 * 60 * 60 * 1000;

const readCachedCatalog = () => {
  try {
    const raw = localStorage.getItem(CATALOG_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.streams) || !parsed.ts) return null;
    if (Date.now() - parsed.ts > CATALOG_CACHE_TTL) return null;
    return { streams: parsed.streams, paper_count: parsed.paper_count || 0 };
  } catch {
    return null;
  }
};

const writeCachedCatalog = (catalog) => {
  try {
    localStorage.setItem(CATALOG_CACHE_KEY, JSON.stringify({ ...catalog, ts: Date.now() }));
  } catch {
    /* private mode / quota: the cache is an optimisation only */
  }
};

const PYQNavigator = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { selection, hasContext } = useAcademicContext();

  // Start from the bundled course tree (and the last cached counts), so the
  // "Browse the library" cards paint on the first frame instead of after the
  // catalog request — that wait is what made the page feel late.
  const [catalog, setCatalog] = useState(
    () => readCachedCatalog() || { streams: mergeAcademicCatalog(null), paper_count: 0 },
  );
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  // Bumped by the Retry buttons to re-run a request without a page reload.
  const [catalogReload, setCatalogReload] = useState(0);
  const [syllabusSubject, setSyllabusSubject] = useState(null);
  const [papersReload, setPapersReload] = useState(0);

  const [papers, setPapers] = useState([]);
  const [paperTotal, setPaperTotal] = useState(0);
  const [papersLoading, setPapersLoading] = useState(false);
  const [paperError, setPaperError] = useState('');

  const [yearCounts, setYearCounts] = useState({});
  const [yearsLoading, setYearsLoading] = useState(false);
  const [yearsError, setYearsError] = useState('');
  const [yearsReload, setYearsReload] = useState(0);

  const [queryDraft, setQueryDraft] = useState(searchParams.get('q') || '');
  const [previewPaper, setPreviewPaper] = useState(null);
  const previewTrigger = useRef(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [previewError, setPreviewError] = useState('');
  const [previewReload, setPreviewReload] = useState(0);

  const [selectedYears, setSelectedYears] = useState([]);
  const [analyzeBusy, setAnalyzeBusy] = useState(false);
  const [analyzeError, setAnalyzeError] = useState('');

  // --- read the URL -------------------------------------------------------
  const q = searchParams.get('q') || '';
  const courseParam = searchParams.get('course') || '';
  const streamParam = searchParams.get('stream') || '';
  const specParam = searchParams.get('specialization') || '';
  const semParam = searchParams.get('semester') || '';
  const subjectParam = searchParams.get('subject') || '';
  const yearParam = searchParams.get('year') || '';

  // --- load the backend-built tree ----------------------------------------
  useEffect(() => {
    let cancelled = false;
    setCatalogLoading(true);
    apiClient.getPaperCatalog()
      .then(validateCatalog).then((data) => {
        if (cancelled) return;
        rememberAcademicCatalog(data);
        const next = { streams: mergeAcademicCatalog(data), paper_count: data?.paper_count || 0 };
        setCatalog(next);
        setCatalogError('');
        writeCachedCatalog(next);
      })
      .catch((err) => {
        if (cancelled) return;
        console.error('Failed to load the paper catalog:', err);
        setCatalogError('Could not load the paper library. Please retry in a moment.');
      })
      .finally(() => { if (!cancelled) setCatalogLoading(false); });
    return () => { cancelled = true; };
  }, [catalogReload]);

  // --- resolve the URL against that tree -----------------------------------
  // Guard on the param being present: the catalog can contain entries with an
  // empty name (papers missing a level), and slug('') would match those and
  // silently skip a whole level of the tree.
  const stream = useMemo(
    () => (streamParam ? catalog.streams.find((s) => slug(s.name) === slug(streamParam) || slug(s.id) === slug(streamParam)) || null : null),
    [catalog.streams, streamParam],
  );
  // Course -> Stream: a stream link implies its course, so old links without
  // ?course= keep working and still show the full breadcrumb.
  const courseGroups = useMemo(() => groupCourses(catalog.streams), [catalog.streams]);
  const course = stream?.course
    || courseGroups.find((g) => courseParam && slug(g.course) === slug(courseParam))?.course
    || '';
  const specialization = useMemo(() => {
    if (!stream || !specParam) return null;
    return stream.specializations.find((s) => (slug(s.name) === slug(specParam) || slug(s.id) === slug(specParam))) || null;
  }, [stream, specParam]);
  const semester = useMemo(() => {
    if (!specialization || !semParam) return null;
    return specialization.semesters.find((s) => slug(s.name) === slug(semParam)) || null;
  }, [specialization, semParam]);
  const subject = useMemo(() => {
    if (!semester || !subjectParam) return null;
    return semester.subjects.find((s) => slug(s.name) === slug(subjectParam)) || null;
  }, [semester, subjectParam]);

  // The level follows from what the URL actually resolves to, so a stale or
  // hand-edited link degrades to the deepest level that still exists.
  const level = q
    ? 'search'
    : subject
      ? (yearParam ? 'papers' : 'years')
      : semester
        ? 'subjects'
        : specialization
          ? 'semesters'
          : stream
            ? 'specializations'
            : course
              ? 'streams'
              : 'courses';

  const setParam = useCallback((patch, { clearDeeper = false } = {}) => {
    const next = new URLSearchParams(searchParams);
    if (clearDeeper) {
      // Changing a parent level invalidates every level below it.
      const order = ['course', 'stream', 'specialization', 'semester', 'subject', 'year'];
      const changedAt = order.findIndex((key) => key in patch);
      if (changedAt >= 0) order.slice(changedAt + 1).forEach((key) => next.delete(key));
    }
    Object.entries(patch).forEach(([key, value]) => {
      if (value === '' || value == null) next.delete(key);
      else next.set(key, String(value));
    });
    setSearchParams(next);
  }, [searchParams, setSearchParams]);

  const scope = useMemo(() => academicScope({ stream, specialization, semester, subject }), [stream, specialization, semester, subject]);
  useEffect(() => { setSelectedYears([]); setAnalyzeError(''); }, [scope]);

  // --- data for the current level -----------------------------------------
  useEffect(() => {
    if (level !== 'years' || !subject) return;
    const controller = new AbortController();
    setYearsLoading(true); setYearsError(''); setYearCounts({});
    // The legacy /years endpoint omits specialization. Derive accurate
    // year counts from the existing specialization-aware approved list.
    listScopedPapers(apiClient, scope, { signal: controller.signal })
      .then(list => { if (!controller.signal.aborted) setYearCounts(yearCountsFor(list)); })
      .catch(() => { if (!controller.signal.aborted) setYearsError('Could not load year availability for this selection.'); })
      .finally(() => { if (!controller.signal.aborted) setYearsLoading(false); });
    return () => controller.abort();
  }, [level, subject, scope, yearsReload]);

  useEffect(() => {
    if (level !== 'papers' && level !== 'search') {
      setPapers([]);
      setPaperTotal(0);
      setPaperError('');
      return;
    }
    const controller = new AbortController();
    setPapersLoading(true); setPaperError(''); setPapers([]);
    const request = level === 'search'
      ? apiClient.getPapers({ per_page: 50, paper_status: 'approved', q }, { signal: controller.signal }).then(data => ({ list: data.papers || [], total: data.total }))
      : listScopedPapers(apiClient, { ...scope, year: yearParam }, { signal: controller.signal }).then(list => ({ list, total: list.length }));
    request.then(({ list, total }) => {
      if (controller.signal.aborted) return;
      setPapers(realFirst(list)); setPaperTotal(total ?? list.length);
    }).catch(() => {
      if (controller.signal.aborted) return;
      setPapers([]); setPaperError('Could not load papers right now. Please try again.');
    }).finally(() => { if (!controller.signal.aborted) setPapersLoading(false); });
    return () => controller.abort();
  }, [level, q, scope, yearParam, papersReload]);

  // Keep the input in sync when the URL changes (Back/Forward, shared link).
  useEffect(() => { setQueryDraft(q); }, [q]);

  // --- preview ------------------------------------------------------------
  useEffect(() => {
    if (!previewPaper) {
      setPreviewUrl(null);
      setPreviewError('');
      return;
    }
    let cancelled = false;
    let objectUrl;
    setPreviewUrl(null); setPreviewError('');
    const fetchPreview = async () => {
      try {
        // getFileBlob sends the auth header and enforces a deadline, so a server
        // that never answers shows an error instead of a permanent skeleton.
        const blob = await apiClient.getFileBlob(`/api/v1/papers/${previewPaper.id}/download`);
        if (!cancelled) { objectUrl = URL.createObjectURL(blob); setPreviewUrl(objectUrl); }
      } catch (e) {
        if (cancelled) return;
        if (import.meta.env.DEV) console.error('Preview fetch failed:', e);
        setPreviewError('This preview could not be loaded. You can still try downloading the paper.');
      }
    };
    fetchPreview();
    return () => { cancelled = true; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [previewPaper, previewReload]);

  // --- handlers -----------------------------------------------------------
  const handleSearch = (e) => {
    e?.preventDefault();
    const next = queryDraft.trim();
    // One search behaviour everywhere: the Search page searches papers and
    // questions together. (Old /pyq?q= links still resolve below.)
    navigate(next ? `/search?q=${encodeURIComponent(next)}` : '/search');
  };

  const handleReset = () => { setSearchParams({}); setSelectedYears([]); setAnalyzeError(''); };

  const handleBack = () => {
    const next = new URLSearchParams(searchParams);
    const deepest = [...PARAM_KEYS].reverse().find((key) => next.has(key));
    if (deepest) next.delete(deepest);
    setSearchParams(next);
  };

  const toggleYearSelect = (year) => {
    setAnalyzeError('');
    setSelectedYears((prev) => (prev.includes(year) ? prev.filter((y) => y !== year) : [...prev, year]));
  };

  const handleAnalyzeSelected = async () => {
    if (!selectedYears.length || analyzeBusy) return;
    setAnalyzeBusy(true);
    setAnalyzeError('');
    try {
      const ids = [];
      const yearsWithPapers = [];
      for (const year of selectedYears) {
        const list = await listScopedPapers(apiClient, { ...scope, year });
        // Demo placeholders have no real questions: analyze real papers only.
        const real = list.filter((p) => !isDemoPaper(p));
        if (real.length) { ids.push(...real.map((p) => p.id)); yearsWithPapers.push(year); }
      }
      if (!ids.length) {
        setAnalyzeError('Model only — no real papers yet for the selected year(s), so there is nothing real to analyze.');
        return;
      }
      if (ids.length > 6) { setAnalyzeError('Choose years containing at most six real papers, or open a paper individually.'); return; }
      navigate('/analyze', {
        state: {
          paperIds: ids,
          context: {
            stream: stream?.name,
            spec: specialization?.name,
            semester: semester?.name,
            subject: subject?.name,
            years: yearsWithPapers,
          },
        },
      });
    } catch (e) {
      setAnalyzeError(e?.message || 'Could not start the analysis. Please try again.');
    } finally {
      setAnalyzeBusy(false);
    }
  };

  const handleDownload = async (paper) => {
    try { await apiClient.authorizePaperDownload(paper.id); }
    catch (e) { console.error('Download failed:', e); alert('Download failed. Please try again.'); }
  };

  const breadcrumb = useMemo(() => {
    const trail = [{ label: 'Papers', onClick: handleReset }];
    if (level === 'search') trail.push({ label: `Search: ${q}`, onClick: null });
    if (course) trail.push({ label: course, onClick: () => setParam({ course }, { clearDeeper: true }) });
    if (stream) trail.push({ label: stream.streamLabel || displayName(stream.name), onClick: () => setParam({ course: stream.course, stream: stream.name }, { clearDeeper: true }) });
    if (specialization) trail.push({ label: specName(specialization.name), onClick: () => setParam({ specialization: specialization.name }, { clearDeeper: true }) });
    if (semester) trail.push({ label: prettySemester(semester.name), onClick: () => setParam({ semester: semester.name }, { clearDeeper: true }) });
    if (subject) trail.push({ label: displayName(subject.name), onClick: () => setParam({ subject: subject.name }, { clearDeeper: true }) });
    if (yearParam) trail.push({ label: yearParam, onClick: null });
    return trail;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [level, q, course, stream, specialization, semester, subject, yearParam]);

  const title = {
    search: `Results for “${q}”`,
    courses: 'Choose Course',
    streams: 'Choose Stream',
    specializations: 'Choose Batch Year',
    semesters: 'Choose Semester',
    subjects: 'Choose Subject',
    years: 'Select PYQ Year',
    papers: 'Papers',
  }[level];

  const container = { hidden: { opacity: 0 }, visible: { opacity: 1, transition: { staggerChildren: 0.06 } } };
  const card = { hidden: { opacity: 0, y: 20, scale: 0.95 }, visible: { opacity: 1, y: 0, scale: 1, transition: { type: 'spring', stiffness: 300, damping: 24 } }, exit: { opacity: 0, y: -20, scale: 0.95 } };

  // --- renderers ----------------------------------------------------------
  const renderStreams = () => {
    // The bundled tree always has courses, so the skeleton only shows in the
    // impossible case of an empty catalogue; the API merely refines counts.
    if (!catalog.streams.length && catalogLoading) {
      return <LoadingState label="Loading courses…" hint="Fetching the courses in the library" rows={2} />;
    }
    if (!catalog.streams.length && catalogError) {
      return (
        <ErrorState
          message={catalogError}
          onRetry={() => setCatalogReload((n) => n + 1)}
          retryBusy={catalogLoading}
        />
      );
    }
    if (!catalog.streams.length) {
      return (
        <div className="text-center py-12 bg-[#FFF6E8] rounded-xl border border-[#F0DFC4]">
          <FileText className="h-14 w-14 text-gray-500 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-[#1E2A44] mb-2">No papers published yet</h3>
          <p className="text-gray-400 mb-4">The library is empty. Upload the first question paper and it will appear here once approved.</p>
          <MagneticButton className="btn btn-primary" onClick={() => navigate('/contribute')}><Upload aria-hidden="true" /> Share a paper</MagneticButton>
        </div>
      );
    }
    return (
      <>
      {catalogError && (
        <div className="mb-5 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
          <span>Live paper counts are unavailable right now. The course list below still works.</span>
          <button
            type="button"
            onClick={() => setCatalogReload((n) => n + 1)}
            disabled={catalogLoading}
            className="underline underline-offset-2 hover:text-amber-100 disabled:opacity-60"
          >
            {catalogLoading ? 'Retrying…' : 'Retry'}
          </button>
        </div>
      )}
      <motion.div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6" variants={container} initial={false} animate="visible" exit="exit">
        {(level === 'courses'
          ? courseGroups.map((group) => ({
              key: group.course,
              title: group.course,
              meta: `${group.streams.length} stream${group.streams.length === 1 ? '' : 's'}`,
              iconName: group.course,
              onClick: () => setParam({ course: group.course }, { clearDeeper: true }),
            }))
          : (courseGroups.find((g) => slug(g.course) === slug(course))?.streams || []).map((s) => ({
              key: s.name || 'unspecified',
              title: s.streamLabel || displayName(s.name),
              meta: `${s.specializations.length} admission batch${s.specializations.length === 1 ? '' : 'es'} (Batch Year)${s.paper_count > 0 ? ` · ${paperCountLabel(s)}` : ''}`,
              iconName: s.name,
              onClick: () => setParam({ course: s.course, stream: s.name }, { clearDeeper: true }),
            }))
        ).map((item) => {
          const StreamIcon = getStreamIcon(item.iconName);
          return (
            <motion.button
              key={item.key}
              variants={card}
              className="card-nav p-8 text-center"
              onClick={item.onClick}
            >
              <div className="w-12 h-12 bg-[#FFEDD5] border border-[#FED7AA] rounded-2xl flex items-center justify-center mx-auto mb-4">
                <StreamIcon className="w-8 h-8 text-[#1E2A44]" />
              </div>
              <h3 className="text-2xl font-bold text-[#1E2A44] mb-2">{item.title}</h3>
              <p className="text-gray-400 text-sm">{item.meta}</p>
            </motion.button>
          );
        })}
      </motion.div>
      </>
    );
  };

  const renderSpecializations = () => (
    <motion.div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6" variants={container} initial={false} animate="visible" exit="exit">
      {stream.specializations.map((spec) => (
        <motion.button
          key={spec.name || 'unspecified'}
          variants={card}
          className="card-nav p-8 text-center"
          onClick={() => setParam({ specialization: spec.name }, { clearDeeper: true })}
        >
          <div className="w-12 h-12 bg-[#FFEDD5] border border-[#FED7AA] rounded-2xl flex items-center justify-center mx-auto mb-4">
            <GraduationCap className="w-8 h-8 text-[#1E2A44]" />
          </div>
          <h3 className="text-xl font-bold text-[#1E2A44] mb-2">{specName(spec.name)}</h3>
          <p className="text-gray-400 text-sm">{spec.semesters?.length ? `${spec.semesters.length} semester${spec.semesters.length === 1 ? '' : 's'}` : 'Browse subjects'}</p>
        </motion.button>
      ))}
    </motion.div>
  );

  const renderSemesters = () => (
    <motion.div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4" variants={container} initial={false} animate="visible" exit="exit">
      {specialization.semesters.map((sem) => (
        <motion.button
          key={sem.name || 'unspecified'}
          variants={card}
          className="card-nav p-6 text-center"
          onClick={() => setParam({ semester: sem.name }, { clearDeeper: true })}
        >
          <div className="w-12 h-12 bg-[#FFEDD5] border border-[#FED7AA] rounded-2xl flex items-center justify-center mx-auto mb-3">
            <BookOpen className="w-7 h-7 text-[#1E2A44]" />
          </div>
          <h3 className="text-xl font-bold text-[#1E2A44] mb-1">{prettySemester(sem.name)}</h3>
          <p className="text-gray-400 text-xs">
            {sem.paper_count ? paperCountLabel(sem, { empty: 'Browse subjects' }) : 'Browse subjects'}
          </p>
        </motion.button>
      ))}
    </motion.div>
  );

  // Papers filed without a specialization (e.g. Mathematics) must still be
  // findable from the named specialization's subject list — honestly
  // labelled, never silently claimed as belonging to it.
  const unrecordedMatches = () => {
    if (!stream || !semester || catalogLoading || catalogError) return [];
    const unrecorded = stream.specializations.find(
      (sp) => sp !== specialization && (!sp.name?.trim() || sp.name.trim().toLowerCase() === 'unspecified'),
    );
    if (!unrecorded) return [];
    const unSem = unrecorded.semesters.find((se) => slug(se.name) === slug(semester.name));
    if (!unSem) return [];
    return semester.subjects
      .filter((sub) => !sub.paper_count)
      .map((sub) => ({ sub, match: unSem.subjects.find((u) => slug(u.name) === slug(sub.name) && u.paper_count > 0) }))
      .filter(({ match }) => match)
      .map(({ sub, match }) => ({ name: sub.name, count: match.paper_count, spec: unrecorded.name }));
  };

  const renderSubjects = () => (
    <>
    {unrecordedMatches().map(({ name, count, spec }) => (
      <div key={name} className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#F0DFC4] bg-[#FFF6E8] px-4 py-3 text-sm">
        <span>{count} {name} paper{count === 1 ? '' : 's'} {count === 1 ? 'is' : 'are'} filed under “Specialization not recorded”, not {specName(specialization?.name)}.</span>
        <button type="button" className="btn btn-sm btn-primary"
          onClick={() => setSearchParams({ stream: stream.name, specialization: spec, semester: semester.name, subject: name })}>
          View {name} papers
        </button>
      </div>
    ))}
    {semester.subjects.length === 0 && (
      <div className="text-center py-10 bg-[#FFF6E8] rounded-xl border border-[#F0DFC4] px-4">
        <h3 className="text-lg font-semibold text-[#1E2A44] mb-2">No subjects collected for this semester yet</h3>
        <p className="text-gray-400 text-sm">This stream/semester is in the catalog structure, but its subjects have not been collected yet. Nothing is shown rather than guessing.</p>
      </div>
    )}
    <motion.div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" variants={container} initial={false} animate="visible" exit="exit">
      {semester.subjects.map((sub) => (
        <motion.div key={sub.name || 'unspecified'} variants={card} className="card-nav p-6 text-left">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 bg-[#FFEDD5] border border-[#FED7AA] rounded-2xl flex items-center justify-center shrink-0">
              <FileText className="w-6 h-6 text-[#1E2A44]" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-[#1E2A44] break-words">{displayName(sub.name)}</h3>
              <p className="text-gray-400 text-sm">{catalogLoading || catalogError ? 'Browse subject' : sub.paper_count ? paperCountLabel(sub) : getPyqIndex(sub.name) ? 'Paper index collected · no paper file yet' : paperCountLabel(sub)}</p>
            </div>
          </div>
          <div className="mt-4 flex gap-2">
            <button type="button" className="btn btn-sm btn-primary flex-1 justify-center min-h-[44px]" onClick={() => setParam({ subject: sub.name }, { clearDeeper: true })}><FileText aria-hidden="true" /> PYQs</button>
            <button type="button" className="btn btn-sm flex-1 justify-center min-h-[44px]" onClick={() => setSyllabusSubject(sub.name)}><BookOpen aria-hidden="true" /> Syllabus</button>
          </div>
        </motion.div>
      ))}
    </motion.div>
    </>
  );

  const renderSyllabusDialog = () => (
    <Dialog open={!!syllabusSubject} onOpenChange={(open) => { if (!open) setSyllabusSubject(null); }}>
      <DialogContent className="syllabus-dialog !w-[calc(100%-1rem)] !max-w-2xl max-h-[88dvh] overflow-y-auto overscroll-contain">
        <DialogTitle className="break-words pr-8 leading-snug">{syllabusSubject} — Syllabus</DialogTitle>
        <div className="-mt-2 flex flex-wrap items-center gap-2">
          {[displayName(stream?.name), specName(specialization?.name), prettySemester(semester?.name)].filter(Boolean).map((chip) => (
            <span key={chip} className="rounded-full border border-[#F0DFC4] bg-[#FFF6E8] px-2.5 py-1 text-xs font-medium text-gray-300">{chip}</span>
          ))}
          <button type="button" className="btn btn-sm ml-auto min-h-[44px]" onClick={() => window.print()}>
            Print / save syllabus as PDF
          </button>
        </div>
        {(() => {
          const syllabus = getSyllabus(syllabusSubject);
          const pyq = getPyqIndex(syllabusSubject);
          const units = (syllabus || []).map(parseSyllabusUnit);
          return (
            <div className="space-y-5 text-[15px] leading-7 text-gray-100">
              {syllabus ? (
                <section aria-label="Syllabus units" className="space-y-4">
                  {units.map((unit, i) => (
                    <div key={`${unit.heading}-${i}`} className="rounded-xl border border-[#F0DFC4] bg-[#FFF6E8] p-4">
                      <h3 className="text-base font-bold text-[#1E2A44] leading-snug break-words">
                        {unit.heading}{unit.title ? <span className="font-semibold text-gray-200"> — {unit.title}</span> : null}
                      </h3>
                      {unit.topics.length > 1 ? (
                        <ul className="mt-2 list-disc space-y-1.5 pl-5 marker:text-gray-500">
                          {unit.topics.map((topic) => <li key={topic} className="break-words">{topic}</li>)}
                        </ul>
                      ) : (
                        <p className="mt-1.5 break-words">{unit.topics[0] || ''}</p>
                      )}
                    </div>
                  ))}
                  <p className="text-xs leading-relaxed text-gray-500">
                    Collected syllabus for this subject title. Batch Year variants can differ slightly — if your
                    class follows a different unit list, tell us through Contribute so it can be corrected.
                  </p>
                </section>
              ) : (
                <p className="rounded-xl border border-[#F0DFC4] bg-[#FFF6E8] p-4">
                  Syllabus text for this subject is being added. The exam pattern
                  {pyq ? ' and previous-paper topics' : ''} below {pyq ? 'are' : 'is'} available now.
                </p>
              )}

              <section aria-label="Exam pattern" className="rounded-xl border border-[#F0DFC4] bg-[#FFF6E8] p-4">
                <h3 className="text-base font-bold text-[#1E2A44]">Exam pattern</h3>
                <ul className="mt-2 space-y-1">
                  {patternForSubject(syllabusSubject, stream?.name).split('. ').map((part) => (
                    <li key={part} className="break-words">{part.replace(/\.$/, '')}.</li>
                  ))}
                </ul>
              </section>

              <ModelPaperSection subject={syllabusSubject} units={units} pyq={pyq} />

              <PyqIndexSection
                pyq={pyq}
                libraryCount={semester?.subjects.find((sub) => sub.name === syllabusSubject)?.paper_count || 0}
              />
            </div>
          );
        })()}
      </DialogContent>
    </Dialog>
  );

  const renderYears = () => {
    const years = Object.keys(yearCounts).map(Number).sort((a, b) => b - a);
    return (
      <>
        {yearsLoading ? (
          <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-9 gap-3" aria-busy="true">
            {[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-32 w-full rounded-2xl" />)}
          </div>
        ) : yearsError ? (
          <ErrorState title="Unable to confirm paper availability" message={yearsError} onRetry={() => setYearsReload(n => n + 1)} />
        ) : years.length === 0 ? (
          <div className="mx-auto max-w-2xl space-y-4">
            <div className="text-center py-10 bg-[#FFF6E8] rounded-xl border border-[#F0DFC4] px-4">
              <FileText className="h-14 w-14 text-gray-500 mx-auto mb-4" />
              <h3 className="text-xl font-semibold text-[#1E2A44] mb-2">No paper files for this subject yet</h3>
              <p className="text-gray-400 mb-4">
                {getPyqIndex(subject?.name)
                  ? 'No downloadable paper file is in the library yet. What has been collected for this subject is shown below — the same index as in the Syllabus dialog.'
                  : 'No real papers yet, and no model paper for this slot. Papers appear here as soon as one is approved.'}
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                <MagneticButton className="btn btn-primary" onClick={() => navigate('/contribute')}><Upload aria-hidden="true" /> Share a paper</MagneticButton>
                {subject?.name && (
                  <button type="button" className="btn btn-secondary min-h-[44px]" onClick={() => setSyllabusSubject(subject.name)}>
                    <BookOpen size={15} aria-hidden="true"/> View syllabus &amp; model paper
                  </button>
                )}
              </div>
            </div>
            <PyqIndexSection pyq={getPyqIndex(subject?.name)} libraryCount={0} />
          </div>
        ) : (
          <motion.div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-9 gap-3" variants={container} initial={false} animate="visible" exit="exit">
            {years.map((year) => {
              const isSelected = selectedYears.includes(year);
              const count = yearCounts[year];
              return (
                <motion.div key={year} variants={card}
                  className={`card-nav p-2 text-center relative transition-colors ${isSelected ? 'ring-2 ring-brand-400 bg-brand-500/10' : ''}`}>
                  <label data-year-checkbox className="absolute top-0 right-0 z-10 cursor-pointer rounded-bl-lg bg-black/40 p-2 hover:bg-black/60 transition-colors">
                    <input type="checkbox" className="sr-only" checked={isSelected} onChange={() => toggleYearSelect(year)} aria-label={`Select ${year} for analysis`} />
                    <span className={`inline-flex items-center justify-center w-7 h-7 rounded-md border-2 transition-colors ${isSelected ? 'bg-brand-500 border-brand-400 text-[#1E2A44]' : 'border-[#F0DFC4] bg-[#FFF6E8] text-transparent hover:border-brand-300'}`}>
                      <CheckSquare className="w-5 h-5" strokeWidth={3} />
                    </span>
                  </label>
                  <button type="button" aria-label={`Browse papers from ${year}`} onClick={() => setParam({year: String(year)})} className="w-full p-2 pt-8 rounded-lg focus-visible:outline-2 focus-visible:outline-brand-300">
                  <div className="w-12 h-12 bg-linear-to-r from-orange-500 to-red-600 rounded-full flex items-center justify-center mx-auto mb-2">
                    <Calendar className="w-6 h-6 text-[#1E2A44]" />
                  </div>
                  <h3 className="text-lg font-bold text-[#1E2A44]">{year}</h3>
                  <p className="text-gray-400 text-xs mt-1">{paperCountLabel({ paper_count: count?.total ?? count, real_paper_count: count?.real, demo_paper_count: count?.demo })}</p>
                  </button>
                </motion.div>
              );
            })}
          </motion.div>
        )}

        {/* Sticky only from sm up: on phones the bar would float over the
            year cards and swallow taps meant for them. */}
        <div className="mt-6 z-20 sm:sticky sm:bottom-4">
          <div className="bg-white/95 border border-[#F0DFC4] rounded-2xl shadow-xl p-4 flex flex-col sm:flex-row items-center gap-3 backdrop-blur">
            <div className="text-[#1E2A44] font-semibold whitespace-nowrap">
              {selectedYears.length > 0 ? `${selectedYears.reduce((sum, year) => sum + (yearCounts[year]?.real || 0), 0)} real papers selected` : 'Select years to analyze'}
            </div>
            <div className="flex-1 text-xs text-gray-400 hidden sm:block">
              {selectedYears.length ? `Selected: ${selectedYears.join(', ')}` : 'Tick the checkbox on a year card, or tap a card to browse its papers.'}
            </div>
            <button onClick={handleAnalyzeSelected} disabled={selectedYears.length === 0 || analyzeBusy}
              className="btn btn-primary flex items-center gap-2 whitespace-nowrap disabled:opacity-40">
              {analyzeBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Flame className="w-4 h-4" />}
              {analyzeBusy ? 'Collecting papers...' : 'Analyze Selected Papers'}
            </button>
          </div>
          {analyzeError && <div className="mt-2 bg-red-500/10 border border-red-400/30 text-red-300 rounded-xl p-3 text-sm">{analyzeError}</div>}
        </div>
      </>
    );
  };

  const renderPapers = () => {
    if (papersLoading) {
      return <LoadingState label="Loading papers…" rows={3} />;
    }
    const heading = level === 'search' ? 'Matching papers' : displayName(subject?.name);
    const subheading = level === 'search'
      ? `${paperTotal} paper${paperTotal === 1 ? ' matches' : 's match'} your search`
      : [displayName(stream?.name), specName(specialization?.name), prettySemester(semester?.name), yearParam].filter(Boolean).join(' / ');
    return (
      <motion.div className="space-y-6" variants={container} initial={false} animate="visible" exit="exit">
        <motion.div variants={card} className="bg-linear-to-r from-brand-500 to-accent-600 rounded-2xl p-6 text-[#1E2A44]">
          <div className="flex items-center justify-between gap-4">
            <div className="min-w-0">
              <h3 className="text-2xl font-bold truncate">{heading}</h3>
              <p className="text-brand-100 text-sm truncate">{subheading}</p>
            </div>
            <div className="text-right shrink-0">
              <div className="text-2xl font-bold">{paperTotal}</div>
              <div className="text-brand-100 text-sm">{(() => { const c = splitPaperCounts(papers); return c.demo && !c.real ? 'Model only — no real papers yet' : c.demo ? `${c.real} real · ${c.demo} model` : `Paper${paperTotal === 1 ? '' : 's'}`; })()}</div>
            </div>
          </div>
        </motion.div>

        {paperError && (
          <ErrorState
            message={paperError}
            onRetry={() => setPapersReload((n) => n + 1)}
          />
        )}

        {papers.length === 0 && !paperError ? (
          <div className="text-center py-12 bg-[#FFF6E8] rounded-xl border border-[#F0DFC4]">
            <FileText className="h-16 w-16 text-gray-500 mx-auto mb-4" />
            <h3 className="text-xl font-semibold text-[#1E2A44] mb-2">No papers found</h3>
            <p className="text-gray-400 mb-4">
              {level === 'search'
                ? 'Nothing matches that search yet. Try a subject name, a year, or a shorter keyword.'
                : 'No question papers for this selection yet.'}
            </p>
            {level === 'search'
              ? <button type="button" className="btn btn-secondary" onClick={handleReset}><X aria-hidden="true" /> Clear search</button>
              : <MagneticButton className="btn btn-primary" onClick={() => navigate('/contribute')}><Upload aria-hidden="true" /> Share a paper</MagneticButton>}
          </div>
        ) : null}
        {papers.length === 0 && !paperError && level !== 'search' && getPyqIndex(subject?.name) && (
          <div className="mx-auto max-w-2xl">
            <PyqIndexSection pyq={getPyqIndex(subject?.name)} libraryCount={0} />
          </div>
        )}
        {papers.length > 0 && (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            {papers.map((paper) => (
              <SpotlightCard key={paper.id} className="group bg-[#FFF6E8] border border-[#F0DFC4] rounded-xl p-4" spotlightColor="rgba(94,234,212,0.1)">
                <motion.div variants={card}>
                  <h4 className="font-semibold mb-2 line-clamp-2">
                    <Link
                      to={`/paper/${paper.id}`}
                      className="text-[#1E2A44] group-hover:text-brand-300 transition-colors"
                    >
                      {paper.title}
                    </Link> <DemoBadge paper={paper} />
                  </h4>
                  <div className="flex items-center gap-3 text-xs text-gray-400 mb-3 flex-wrap">
                    <span className="bg-accent-500/20 text-accent-400 px-2 py-1 rounded">{paper.exam_type || 'Exam'}</span>
                    {paper.year && <span>{paper.year}</span>}
                    {paper.semester && <span>{prettySemester(paper.semester)}</span>}
                    {paper.file_size && <span>{formatFileSize(paper.file_size)}</span>}
                  </div>
                  <div className="flex gap-2">
                    <MagneticButton className="btn btn-sm btn-primary flex-1 justify-center" onClick={(e) => { e.stopPropagation(); handleDownload(paper); }}>
                      <Download className="h-4 w-4" /> <span>Download</span>
                    </MagneticButton>
                    {isDemoPaper(paper) ? (
                      <span className="btn btn-sm btn-secondary flex-1 justify-center opacity-70" title="Model paper — no real questions to analyze">Model only</span>
                    ) : (
                    <button className="btn btn-sm btn-secondary flex-1 justify-center" onClick={(e) => {
                      e.stopPropagation();
                      navigate('/analyze', {
                        state: { paperIds: [paper.id], context: { stream: paper.stream, semester: paper.semester, subject: paper.subject, years: [paper.year] } },
                      });
                    }}><Flame className="h-4 w-4" /> <span>Analyze</span></button>
                    )}
                    <button className="btn btn-icon btn-sm btn-secondary" onClick={(e) => { e.stopPropagation(); previewTrigger.current = e.currentTarget; setPreviewPaper(paper); }} aria-label={`Preview ${paper.title}`}>
                      <Eye className="h-4 w-4" />
                    </button>
                  </div>
                </motion.div>
              </SpotlightCard>
            ))}
          </div>
        )}
      </motion.div>
    );
  };

  return (
    <div className="min-h-screen py-8">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl md:text-5xl font-bold text-brand-300 mb-4">Papers</h1>
          <p className="text-xl text-gray-400 max-w-3xl mx-auto">
            Search every paper by subject, year, or course — or browse the library below
          </p>
        </div>

        {/* One search box that finds papers directly (no tree required). */}
        <form onSubmit={handleSearch} className="max-w-2xl mx-auto mb-8" role="search">
          <div className="relative flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400 w-5 h-5 pointer-events-none" aria-hidden="true" />
              <input
                type="search"
                value={queryDraft}
                onChange={(e) => setQueryDraft(e.target.value)}
                placeholder="Search papers and questions — e.g. DBMS, Mathematics"
                aria-label="Search papers and questions"
                className="w-full bg-[#FFF6E8] border border-[#F0DFC4] rounded-xl pl-12 pr-12 py-3 text-[#1E2A44] placeholder-gray-500 focus:outline-hidden focus:border-brand-500/60 min-h-[48px]"
              />
              {(queryDraft || q) && (
                <button type="button" onClick={() => { setQueryDraft(''); if (q) handleReset(); }}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-[#9A3412] p-1 rounded-md focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-brand-500"
                  aria-label="Clear search">
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>
            <button type="submit" className="btn btn-primary btn-lg w-full sm:w-auto shrink-0"><Search aria-hidden="true" /> Search</button>
          </div>
        </form>

        <StudyCallout title={q ? "Ask AI to find matching papers" : "Turn papers into an exam plan"} description={q ? "Search the same topic in chat and use matching papers for analysis." : "Choose your stream and semester, then get section-wise revision suggestions from approved papers."} mode={q ? "search" : "plan"} prompt={q ? "Find " + q : "Plan my exam"} label={q ? "Search in AI chat" : "Plan my exam"} />
        {/* Saved course selection from Home or Profile. It is only offered on
            the root level; once the student browses, the URL is the source. */}
        {level === 'courses' && hasContext && (() => {
          const savedStream = selection.stream
            ? catalog.streams.find((s) => slug(s.name) === slug(selection.stream) || slug(s.id) === slug(selection.stream))
            : null;
          const savedSpec = savedStream && selection.specialization
            ? savedStream.specializations.find((s) => (slug(s.name) === slug(selection.specialization) || slug(s.id) === slug(selection.specialization)))
            : null;
          const savedSem = savedSpec && selection.semester
            ? savedSpec.semesters.find((s) => slug(s.name) === slug(selection.semester))
            : null;
          const label = [savedStream?.name, savedSpec?.name, savedSem ? prettySemester(savedSem.name) : '']
            .filter(Boolean).join(' · ');
          if (!label) return null;
          return (
            <div className="max-w-2xl mx-auto mb-8 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-brand-500/25 bg-brand-500/10 px-4 py-3 text-sm">
              <span className="text-brand-100">Your course: <strong className="font-semibold text-[#1E2A44]">{label}</strong></span>
              <span className="flex items-center gap-3">
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={() => {
                    const params = new URLSearchParams();
                    if (selection.stream) params.set('stream', selection.stream);
                    if (selection.specialization) params.set('specialization', selection.specialization);
                    if (selection.semester) params.set('semester', selection.semester);
                    if (selection.subject) params.set('subject', selection.subject);
                    setSearchParams(params);
                  }}
                >
                  <BookOpen size={15} aria-hidden="true"/> Open my papers
                </button>
                <button
                  type="button"
                  className="text-brand-200 underline underline-offset-2 hover:text-[#9A3412]"
                  onClick={() => navigate('/profile?tab=academic')}
                >
                  Change
                </button>
              </span>
            </div>
          );
        })()}

        <div className="flex flex-col md:flex-row justify-between items-center mb-6 gap-4">
          <div className="flex items-center gap-3">
            {level !== 'courses' && (
              <button onClick={handleBack} className="btn btn-sm btn-secondary flex items-center gap-2">
                <ChevronLeft className="w-4 h-4" /> Back
              </button>
            )}
            {(level !== 'courses' || q) && <button onClick={handleReset} className="btn btn-sm btn-danger"><RotateCcw aria-hidden="true" /> Reset</button>}
          </div>
        </div>

        {/* The breadcrumb starts with “PYQ Hub”, which is already the page h1 —
            on the root level it would only repeat the title, so it is hidden
            until the visitor has drilled into the tree. */}
        {level !== 'courses' && (
        <div className="flex items-center gap-2 mb-6 text-sm text-gray-400 flex-wrap">
          {breadcrumb.map((crumb, i) => (
            <React.Fragment key={`${crumb.label}-${i}`}>
              {i > 0 && <ChevronRight className="w-3 h-3" aria-hidden="true" />}
              {crumb.onClick && i !== breadcrumb.length - 1 ? (
                <button type="button" onClick={crumb.onClick} className="hover:text-[#9A3412] transition-colors">{crumb.label}</button>
              ) : (
                <span className={i === breadcrumb.length - 1 ? 'font-medium text-[#1E2A44]' : ''}>{crumb.label}</span>
              )}
            </React.Fragment>
          ))}
        </div>
        )}

        <motion.h2 className="text-2xl md:text-3xl font-bold text-[#1E2A44] text-center mb-8" key={level} initial={false} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>{title}</motion.h2>

        {(() => {
          const sampleOnlyPapers = (level === 'papers' || level === 'search') && !papersLoading && papers.length > 0 && papers.every((paper) => isDemoPaper(paper));
          const yearRows = Object.values(yearCounts);
          const sampleOnlyYears = level === 'years' && !yearsLoading && yearRows.length > 0 && yearRows.every((row) => !row.real);
          if (!sampleOnlyPapers && !sampleOnlyYears) return null;
          return (
            <div className="max-w-2xl mx-auto mb-8 flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm">
              <p className="flex-1 text-amber-100">Model only here — no real papers yet for this selection.</p>
              <Link to="/contribute" className="btn btn-sm btn-primary shrink-0 justify-center"><Upload aria-hidden="true" /> Have a real paper? Upload it</Link>
            </div>
          );
        })()}

        <AnimatePresence mode="wait">
          {level === 'search' && renderPapers()}
          {(level === 'courses' || level === 'streams') && renderStreams()}
          {level === 'specializations' && renderSpecializations()}
          {level === 'semesters' && renderSemesters()}
          {level === 'subjects' && renderSubjects()}
          {level === 'years' && renderYears()}
          {level === 'papers' && renderPapers()}
        </AnimatePresence>
      </div>

      {renderSyllabusDialog()}

      <Dialog open={Boolean(previewPaper)} onOpenChange={open => { if (!open) setPreviewPaper(null); }}>
        {previewPaper && (
          <DialogContent aria-describedby={undefined} hideClose
            onCloseAutoFocus={event => { event.preventDefault(); previewTrigger.current?.focus(); }}
            className="!w-[calc(100%-1rem)] !max-w-4xl !h-[85dvh] !p-0 !gap-0 !flex !flex-col overflow-hidden !bg-surface-container">
              <div className="flex items-center justify-between gap-3 px-4 sm:px-6 py-4 border-b border-[#F0DFC4]">
                <DialogTitle className="min-w-0 break-words">{previewPaper.title} <DemoBadge paper={previewPaper} /></DialogTitle>
                <button type="button" onClick={() => setPreviewPaper(null)} className="btn btn-icon btn-secondary shrink-0" aria-label="Close preview"><X className="h-5 w-5" aria-hidden="true" /></button>
              </div>
              <div className="flex-1 min-h-0 overflow-hidden rounded-b-2xl">
                {previewUrl ? <iframe src={previewUrl} className="w-full h-full border-0" title={previewPaper.title} /> : previewError ? (
                  <ErrorState message={previewError} className="m-4" onRetry={() => { setPreviewUrl(null); setPreviewReload(n => n + 1); }} />
                ) : (
                  <LoadingState label="Loading paper preview…" rows={3} className="m-4 !w-auto" />
                )}
              </div>
          </DialogContent>
        )}
      </Dialog>
    </div>
  );
};

export default PYQNavigator;

