import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, CheckCircle, Bookmark, MessageCircle, FileText, History } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreamIcon } from '../data/streamIcons';
import { useAcademicContext } from '../contexts/AcademicContext';
import AcademicPicker from '../components/AcademicPicker';
import { academicLabel, academicLink, academicScope, cachedAcademicCatalog, listScopedPapers, mergeAcademicCatalog, rememberAcademicCatalog, resolveAcademic, scopedStudyPrompt, validateCatalog } from '../lib/academicCatalog';
import { listSavedPapers, subscribeSavedPapers } from '../lib/savedPapers';
import { studyLink, studyNavigation } from '../lib/studyLinks';
import DemoBadge from '../components/DemoBadge';
import { isDemoPaper, isKnownSampleOnly, paperCountLabel, realFirst } from '../lib/demoPaper.js';
import './HomePage.css';

const tools = [
  { Icon: Layers, name: 'Analyze PYQs', desc: 'Repeated questions, marks and years for your subject.', mode: 'analysis' },
  { Icon: GraduationCap, name: 'Plan my exam', desc: 'A revision plan from your papers.', mode: 'plan' },
  { Icon: MessageCircle, name: 'Ask a doubt', desc: 'Ask the AI assistant a subject question.', mode: 'doubt' },
];
const countText = new Intl.NumberFormat('en-IN');
const number = n => countText.format(n || 0);
const subjectCount = catalog => new Set(catalog.flatMap(s => s.specializations.flatMap(sp => sp.semesters.flatMap(se => se.subjects.filter(sub => (sub.real_paper_count ?? sub.paper_count) > 0).map(sub => sub.name.toLowerCase()))))).size;

function PaperList({ papers, empty, loading, error, expectedCount, onRetry }) {
  if (loading) return <div role="status" aria-busy="true">
    <span className="sr-only">Loading recent papers…</span>
    <ul className="study-paper-list" aria-hidden="true">
      {Array.from({length: Math.min(3, Math.max(1, expectedCount || 3))}, (_, index) => <li key={index} className="study-paper-placeholder">
        <span className="skeleton h-5 w-5" /><span className="min-w-0"><span className="skeleton block h-4 w-3/4 mb-2" /><span className="skeleton block h-3 w-1/2" /></span><span className="skeleton h-4 w-4" />
      </li>)}
    </ul>
  </div>;
  if (error) return <p className="study-list-state" role="status">Recent papers could not be loaded. <button type="button" onClick={onRetry}>Retry</button> or <Link to="/pyq">browse the library</Link>.</p>;
  if (!papers.length) return <p className="study-list-state">{empty}</p>;
  return <ul className="study-paper-list">{papers.map(paper => <li key={paper.id}><Link to={'/paper/' + encodeURIComponent(paper.id)} viewTransition><FileText size={20} aria-hidden="true"/><span><strong>{paper.title || 'Question paper'}</strong> <DemoBadge paper={paper} /><small>{[paper.subject, paper.year, paper.specialization].filter(Boolean).join(' · ')}</small></span><ArrowRight size={16} aria-hidden="true"/></Link></li>)}</ul>;
}

export default function HomePage() {
  const navigate = useNavigate();
  const { selection, update, clear } = useAcademicContext();
  const [query, setQuery] = useState('');
  const [raw, setRaw] = useState(cachedAcademicCatalog);
  const [status, setStatus] = useState('loading');
  const [reload, setReload] = useState(0);
  const [recent, setRecent] = useState([]);
  const [recentStatus, setRecentStatus] = useState('loading');
  const [recentReload, setRecentReload] = useState(0);
  const [shelfNear, setShelfNear] = useState(false);
  const shelfRef = useRef(null);
  const [saved, setSaved] = useState(listSavedPapers);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');
  const startRef = useRef(null);
  const scopeRequest = useRef(null);
  const streams = useMemo(() => mergeAcademicCatalog(raw), [raw]);
  const resolved = useMemo(() => resolveAcademic(streams, selection), [streams, selection]);
  const papers = raw ? (Number.isFinite(Number(raw.paper_count)) ? Number(raw.paper_count) : streams.reduce((sum, row) => sum + row.paper_count, 0)) : 0;
  const realPapers = raw?.real_paper_count == null ? null : Number(raw.real_paper_count);
  const demoPapers = raw?.demo_paper_count == null ? null : Number(raw.demo_paper_count);
  const totalSubjects = useMemo(() => subjectCount(streams), [streams]);
  const selectedNode = resolved.subject || resolved.semester || resolved.specialization || resolved.stream;
  const selectedCount = selectedNode?.paper_count || 0;
  const label = academicLabel(resolved);
  const ready = status === 'ready' || status === 'empty';

  useEffect(() => subscribeSavedPapers(() => setSaved(listSavedPapers())), []);
  useEffect(() => () => scopeRequest.current?.abort(), []);
  useEffect(() => {
    let active = true;
    setStatus('loading'); setRecentStatus('loading');
    apiClient.getPaperCatalog().then(validateCatalog).then(data => {
      if (!active) return;
      rememberAcademicCatalog(data); setRaw(data);
      const n = Number(data.paper_count) || data.streams.reduce((sum, stream) => sum + (Number(stream.paper_count) || 0), 0);
      setStatus(n ? 'ready' : 'empty');
    }).catch(() => { if (active) { setStatus('error'); setRecentStatus('error'); } });
    return () => { active = false; };
  }, [reload]);

  // Do not compete with the hero/course picker for rendering or network on
  // a phone. Fetch the recent shelf as the reader approaches it; desktop
  // and keyboard navigation still get the normal content/loading state.
  useEffect(() => {
    if (!shelfRef.current || shelfNear) return;
    if (typeof IntersectionObserver === 'undefined') { setShelfNear(true); return; }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        setShelfNear(true);
        observer.disconnect();
      }
    }, { rootMargin: '240px 0px' });
    observer.observe(shelfRef.current);
    return () => observer.disconnect();
  }, [shelfNear]);
  useEffect(() => {
    if (status === 'empty') { setRecent([]); setRecentStatus('ready'); return; }
    if (status !== 'ready' || !shelfNear) return;
    let active = true;
    const controller = new AbortController();
    setRecentStatus('loading');
    apiClient.getPapers({ page: 1, per_page: 3, paper_status: 'approved' }, { signal: controller.signal }).then(data => {
      if (!active) return;
      if (!Array.isArray(data?.papers)) throw new Error('Invalid paper list');
      setRecent(realFirst(data.papers.filter(p => p?.id != null && (!p.status || p.status === 'approved'))).slice(0, 3));
      setRecentStatus('ready');
    }).catch(() => { if (active) setRecentStatus('error'); });
    return () => { active = false; controller.abort(); };
  }, [status, shelfNear, recentReload]);

  function search(event) {
    event.preventDefault();
    const value = query.trim();
    if (value) navigate('/search?q=' + encodeURIComponent(value), { viewTransition: true });
    else navigate('/search', { viewTransition: true });
  }
  function focusMissing(key, message) {
    setNotice(message);
    const control = startRef.current?.querySelector('[data-academic-field="' + key + '"]');
    control?.focus();
  }
  function changeAcademic(patch) {
    scopeRequest.current?.abort(); setBusy(''); setNotice(''); update(patch);
  }
  async function start(mode) {
    if (busy) return;
    setNotice('');
    if (mode === 'doubt') { navigate(studyLink(mode)); return; }
    const required = ['stream','specialization','semester', ...(mode === 'plan' ? [] : ['subject'])];
    const missing = required.find(key => !resolved[key]);
    if (missing) { focusMissing(missing, 'Choose your ' + (missing === 'stream' ? 'course' : missing) + ' to continue.'); return; }
    if (!ready) { setNotice('Paper availability is not confirmed yet. Retry the library check, or open the general AI assistant.'); return; }
    if (!selectedCount) { setNotice('No papers for this selection yet — no real papers and no sample paper. Choose another subject or contribute a paper.'); return; }
    if (isKnownSampleOnly(selectedNode)) {
      setNotice('Sample only — no real papers yet for this selection. Exam plans and repetition analysis need real papers. You can ask a general study question or contribute an original paper.');
      return;
    }
    if (mode === 'plan') {
      const nav = studyNavigation(mode, scopedStudyPrompt(mode, resolved)); navigate(nav.to, { state: nav.state, viewTransition: true }); return;
    }
    const controller = new AbortController(); scopeRequest.current = controller; setBusy(mode);
    try {
      const matching = await listScopedPapers(apiClient, academicScope(resolved), { signal: controller.signal });
      if (controller.signal.aborted) return;
      // Demo placeholders have no real questions to analyze.
      const ids = matching.filter(p => !isDemoPaper(p)).sort((a,b) => Number(b.year || 0) - Number(a.year || 0)).slice(0,6).map(p => p.id);
      if (!ids.length) { setNotice(matching.length ? 'Sample only — no real papers yet for this selection, so there is nothing real to analyze. Browse the sample paper in the library.' : 'No matching approved papers were found. Refresh availability or choose a different subject.'); return; }
      // Real sections, results first. Paper selection travels in router
      // state only — never in the URL or in a visible prompt.
      navigate('/analyze', { state: { paperIds: ids, subject: resolved.subject?.name }, viewTransition: true });
    } catch (error) {
      if (!controller.signal.aborted) setNotice('Unable to load papers for this selection. Please retry.');
    } finally { if (!controller.signal.aborted) setBusy(''); }
  }

  return <div className="study-home">
    <section className="study-hero" aria-labelledby="home-title">
      <div className="study-wrap study-hero__grid">
        <div className="study-hero__copy">
                  <h1 id="home-title">Osmania University previous-year papers</h1>
          <p className="study-description">Browse papers, search questions, and see which questions repeat.</p>
          <div className="study-main-actions">
            <Link to="/pyq" viewTransition className="study-primary"><BookOpen size={19} aria-hidden="true"/> Browse papers</Link>
            <Link to="/repeated-questions" viewTransition className="study-link"><Layers size={18} aria-hidden="true"/> Repeated questions</Link>
          </div>
          <form onSubmit={search} className="study-search" role="search" aria-label="Search papers and questions">
            <Search size={21} aria-hidden="true"/><input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Subject, topic or year" maxLength={200}/>
            <button type="submit" className="study-primary">Search <ArrowRight size={17} aria-hidden="true"/></button>
          </form>
          <div className="study-status" role="status" aria-live="polite">
            {status === 'loading' && <span>Checking paper availability…</span>}
            {status === 'ready' && <>{realPapers == null
              ? <span><strong>{number(papers)}</strong> approved {papers === 1 ? 'paper' : 'papers'} — real/sample split not available</span>
              : <><span className="study-real-count"><CheckCircle size={17} aria-hidden="true"/><strong>{number(realPapers)}</strong> real approved {realPapers === 1 ? 'paper' : 'papers'}</span><span><strong>{number(totalSubjects)}</strong> {totalSubjects === 1 ? 'subject' : 'subjects'} with real papers</span>{demoPapers > 0 && <span className="study-sample-count"><strong>{number(demoPapers)}</strong> sample {demoPapers === 1 ? 'paper' : 'papers'} — not actual exam papers</span>}</>}
              {demoPapers > 0 && <Link to="/contribute" viewTransition>Have a real paper? Upload it</Link>}</>}
            {status === 'empty' && <span>No papers yet — no real papers and no sample papers. <Link to="/contribute">Contribute a paper</Link>.</span>}
            {status === 'error' && <span>Couldn't load library availability. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
          </div>
          {label && <div className="study-resume"><History size={20} aria-hidden="true"/><div><h2>Continue studying</h2><p>{label}</p></div><Link to={academicLink(resolved)} className="study-link">Open my papers <ArrowRight size={15} aria-hidden="true"/></Link></div>}
        </div>
        <section className="study-section study-courses" aria-labelledby="course-title">
          <div className="study-section__head"><div><h2 id="course-title">Browse by course</h2><p>Find original papers by degree. Sample-only slots are labelled.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true"/></Link></div>
          <div className="study-course-grid">{streams.map(course => {
            const available = ready && course.paper_count > 0;
            const knownEmpty = ready && !course.paper_count;
            const Icon = getStreamIcon(course.id);
            const inner = <><span className="study-course__icon"><Icon size={24} aria-hidden="true"/></span><span className="study-course__text"><strong>{course.name}</strong><span>{available ? paperCountLabel(course) : knownEmpty ? 'Coming soon — no papers yet' : 'Browse course'}</span></span>{!knownEmpty && <ArrowRight className="study-course__arrow" size={16} aria-hidden="true"/>}</>;
            return knownEmpty
              ? <div key={course.id} className="study-course study-course--empty" aria-disabled="true">{inner}</div>
              : <Link key={course.id} to={'/pyq?stream=' + encodeURIComponent(course.id)} viewTransition className="study-course" data-available={available ? 'yes' : 'unknown'}>{inner}</Link>;
          })}</div>
        </section>
        <aside className="study-desk" aria-labelledby="desk-title" ref={startRef}>
          <div className="study-desk__top"><div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt=""/></div><div><h2 id="desk-title">Your study desk</h2><p>Select your academic details once.</p></div></div>
          <AcademicPicker streams={streams} resolved={resolved} update={changeAcademic} showCounts={ready}/>
          <div className="study-selection-status" role="status">{label ? <><span>{ready ? selectedCount ? paperCountLabel(selectedNode) + ' for your selection' : 'No papers for this selection yet' : 'Availability not confirmed'}</span><button type="button" onClick={() => { scopeRequest.current?.abort(); clear(); setBusy(''); setNotice(''); }}>Clear selection</button></> : <span>Your selection is remembered in this browser.</span>}</div>
          {notice && <p className="study-guide-notice" role="alert">{notice}</p>}
          {ready && isKnownSampleOnly(selectedNode) && <p className="study-evidence">Sample only — no real papers yet. <Link to="/contribute">Contribute an original paper</Link> or ask a general doubt.</p>}
          {ready && resolved.subject && selectedNode?.real_paper_count === 1 && <p className="study-evidence">One real paper is enough for review, not enough to establish repetition across years.</p>}
          <div className="study-desk__paper" aria-busy={Boolean(busy)}>{tools.map(({ Icon, name, desc, mode }) => <button key={mode} type="button" onClick={() => start(mode)} disabled={Boolean(busy)} className={'study-desk__row' + (mode === 'plan' ? ' study-desk__row--primary' : '')}><Icon size={21} aria-hidden="true"/><div><strong>{busy === mode ? 'Finding approved papers…' : name}</strong><span>{desc}</span></div><ArrowRight size={17} aria-hidden="true"/></button>)}</div>
          <div className="study-desk__footer"><Link to="/repeated-questions" viewTransition><Layers size={16} aria-hidden="true"/> Repeated Questions</Link><Link to="/ai" viewTransition><Bot size={17} aria-hidden="true"/> Open AI assistant</Link></div>
        </aside>
      </div>
    </section>
    <section ref={shelfRef} onFocus={() => setShelfNear(true)} className="study-wrap study-section study-shelves" aria-label="Paper collection">
      <div className="study-shelf">
        <div className="study-section__head"><div><h2>Recently added papers</h2><p>Real papers first; sample papers carry a Sample tag.</p></div><Link to="/pyq" className="study-link">View library <ArrowRight size={15} aria-hidden="true"/></Link></div>
        <PaperList papers={recent} expectedCount={papers} onRetry={() => status === 'error' ? setReload(n => n + 1) : setRecentReload(n => n + 1)} loading={recentStatus === 'loading'} error={recentStatus === 'error'} empty="No papers have been added yet."/>
      </div>
      <div className="study-shelf">
        <div className="study-section__head"><div><h2>Saved papers</h2><p>Keep frequently used papers close.</p></div><Link to="/profile?tab=saved" className="study-link"><Bookmark size={16} aria-hidden="true"/> View saved</Link></div>
        <PaperList papers={saved.slice(0,3)} empty="Save a paper from its details page to see it here."/>
      </div>
    </section>
    <section className="study-wrap study-section study-bottom" aria-label="Contribute to SmartPYQ">
      <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true"/></div><div><h2>Have a real paper? Upload it</h2><p>Share an original Osmania University question paper. An admin reviews every upload before it becomes public — no account needed.</p></div><Link to="/contribute" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true"/></Link></div>
      <p className="study-note">AI-generated answers may need checking. Revision and model papers are based on available historical evidence—not guaranteed exam questions.</p>
    </section>
  </div>;
}
