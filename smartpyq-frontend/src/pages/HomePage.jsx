import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, Play, CheckCircle, Bookmark, Target, MessageCircle, FileText, History } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';
import { useAcademicContext } from '../contexts/AcademicContext';
import AcademicPicker from '../components/AcademicPicker';
import { academicLabel, academicLink, academicScope, cachedAcademicCatalog, listScopedPapers, mergeAcademicCatalog, rememberAcademicCatalog, resolveAcademic, scopedStudyPrompt, validateCatalog } from '../lib/academicCatalog';
import { listSavedPapers, subscribeSavedPapers } from '../lib/savedPapers';
import { listLocalPractice, subscribeLocalPractice } from '../lib/practiceHistory';
import { studyLink, paperStudyPrompt } from '../lib/studyLinks';
import './HomePage.css';

const tools = [
  { Icon: GraduationCap, name: 'Plan my exam', desc: 'Build section-wise revision and model-paper suggestions.', mode: 'plan' },
  { Icon: Layers, name: 'Analyze PYQs', desc: 'Compare repeated questions, marks and source years.', mode: 'analysis' },
  { Icon: Target, name: 'Practice questions', desc: 'Revise actual questions from your selected papers.', mode: 'practice' },
  { Icon: MessageCircle, name: 'Ask a doubt', desc: 'Ask any subject or attach up to 6 images, PDFs or notes.', mode: 'doubt' },
  { Icon: Search, name: 'Find papers with AI', desc: 'Describe what you need in a conversation.', mode: 'search' },
];
const countText = new Intl.NumberFormat('en-IN');
const number = n => countText.format(n || 0);
const paperText = n => `${number(n)} ${n === 1 ? 'paper' : 'papers'}`;
const subjectCount = catalog => new Set(catalog.flatMap(s => s.specializations.flatMap(sp => sp.semesters.flatMap(se => se.subjects.filter(sub => sub.paper_count > 0).map(sub => sub.name.toLowerCase()))))).size;

function PaperList({ papers, empty, loading, error, expectedCount }) {
  if (loading) return <div role="status" aria-busy="true">
    <span className="sr-only">Loading recent papers…</span>
    <ul className="study-paper-list" aria-hidden="true">
      {Array.from({length: Math.min(3, Math.max(1, expectedCount || 3))}, (_, index) => <li key={index} className="study-paper-placeholder">
        <span className="skeleton h-5 w-5" /><span className="min-w-0"><span className="skeleton block h-4 w-3/4 mb-2" /><span className="skeleton block h-3 w-1/2" /></span><span className="skeleton h-4 w-4" />
      </li>)}
    </ul>
  </div>;
  if (error) return <p className="study-list-state" role="status">Recent papers could not be loaded. <Link to="/pyq">Browse the library</Link>.</p>;
  if (!papers.length) return <p className="study-list-state">{empty}</p>;
  return <ul className="study-paper-list">{papers.map(paper => <li key={paper.id}><Link to={'/paper/' + encodeURIComponent(paper.id)} viewTransition><FileText size={20} aria-hidden="true"/><span><strong>{paper.title || 'Question paper'}</strong><small>{[paper.subject, paper.year, paper.specialization].filter(Boolean).join(' · ')}</small></span><ArrowRight size={16} aria-hidden="true"/></Link></li>)}</ul>;
}

export default function HomePage() {
  const navigate = useNavigate();
  const replayIntro = useSmartPYQIntroSafe()?.replayIntro ?? null;
  const { selection, update, clear } = useAcademicContext();
  const [query, setQuery] = useState('');
  const [raw, setRaw] = useState(cachedAcademicCatalog);
  const [status, setStatus] = useState('loading');
  const [reload, setReload] = useState(0);
  const [recent, setRecent] = useState([]);
  const [recentStatus, setRecentStatus] = useState('loading');
  const [shelfNear, setShelfNear] = useState(false);
  const shelfRef = useRef(null);
  const [saved, setSaved] = useState(listSavedPapers);
  const [practice, setPractice] = useState(listLocalPractice);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');
  const startRef = useRef(null);
  const scopeRequest = useRef(null);
  const streams = useMemo(() => mergeAcademicCatalog(raw), [raw]);
  const resolved = useMemo(() => resolveAcademic(streams, selection), [streams, selection]);
  const papers = raw ? (Number.isFinite(Number(raw.paper_count)) ? Number(raw.paper_count) : streams.reduce((sum, row) => sum + row.paper_count, 0)) : 0;
  const totalSubjects = useMemo(() => subjectCount(streams), [streams]);
  const selectedCount = (resolved.subject || resolved.semester || resolved.specialization || resolved.stream)?.paper_count || 0;
  const label = academicLabel(resolved);
  const ready = status === 'ready' || status === 'empty';

  useEffect(() => subscribeSavedPapers(() => setSaved(listSavedPapers())), []);
  useEffect(() => subscribeLocalPractice(() => setPractice(listLocalPractice())), []);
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
      setRecent(data.papers.filter(p => p?.id != null && (!p.status || p.status === 'approved')).slice(0, 3));
      setRecentStatus('ready');
    }).catch(() => { if (active) setRecentStatus('error'); });
    return () => { active = false; controller.abort(); };
  }, [status, shelfNear]);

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
    if (mode === 'search') { navigate(studyLink(mode, resolved.stream ? scopedStudyPrompt(mode, resolved) : '')); return; }
    const required = ['stream','specialization','semester', ...(mode === 'plan' ? [] : ['subject'])];
    const missing = required.find(key => !resolved[key]);
    if (missing) { focusMissing(missing, 'Choose your ' + (missing === 'stream' ? 'course' : missing) + ' to continue.'); return; }
    if (!ready) { setNotice('Paper availability is not confirmed yet. Retry the library check, or open the general AI assistant.'); return; }
    if (!selectedCount) { setNotice('No approved papers for this selection yet. Choose another subject or contribute a paper.'); return; }
    if (mode === 'plan') {
      navigate(studyLink(mode, scopedStudyPrompt(mode, resolved)), { viewTransition: true }); return;
    }
    const controller = new AbortController(); scopeRequest.current = controller; setBusy(mode);
    try {
      const matching = await listScopedPapers(apiClient, academicScope(resolved), { signal: controller.signal });
      if (controller.signal.aborted) return;
      const ids = matching.sort((a,b) => Number(b.year || 0) - Number(a.year || 0)).slice(0,6).map(p => p.id);
      if (!ids.length) { setNotice('No matching approved papers were found. Refresh availability or choose a different subject.'); return; }
      // Explicit IDs are authoritative; no ambiguous program or subject inference.
      navigate(studyLink(mode, paperStudyPrompt(mode === 'analysis' ? 'Analyze' : 'Practice', ids)), { viewTransition: true });
    } catch (error) {
      if (!controller.signal.aborted) setNotice('Unable to load papers for this selection. Please retry.');
    } finally { if (!controller.signal.aborted) setBusy(''); }
  }

  return <div className="study-home">
    <section className="study-hero" aria-labelledby="home-title">
      <div className="study-wrap study-hero__grid">
        <div className="study-hero__copy">
          <p className="study-eyebrow"><BookOpen size={17} aria-hidden="true"/> Osmania University exam preparation</p>
          <h1 id="home-title">Study with a plan.<br/><span>Prepare with evidence.</span></h1>
          <p className="study-description">Find previous-year papers, identify repeated questions and turn them into focused revision with your AI study assistant.</p>
          <div className="study-main-actions">
            <button type="button" className="study-primary" disabled={Boolean(busy)} onClick={() => start('plan')}><GraduationCap size={19} aria-hidden="true"/> Plan my exam <ArrowRight size={16} aria-hidden="true"/></button>
            <Link to={studyLink('doubt')} viewTransition className="study-link"><MessageCircle size={18} aria-hidden="true"/> Ask a doubt</Link>
          </div>
          <form onSubmit={search} className="study-search" role="search" aria-label="Search papers and questions">
            <Search size={21} aria-hidden="true"/><input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Subject, topic or year" maxLength={200}/>
            <button type="submit" className="study-primary">Search <ArrowRight size={17} aria-hidden="true"/></button>
          </form>
          <div className="study-hero__actions">
            <Link to="/pyq" viewTransition className="study-link"><BookOpen size={18} aria-hidden="true"/> Browse all papers <ArrowRight size={15} aria-hidden="true"/></Link>
            {replayIntro && <button onClick={replayIntro} type="button" className="study-quiet"><Play size={16} aria-hidden="true"/> Watch intro</button>}
          </div>
          <div className="study-status" role="status" aria-live="polite">
            {status === 'loading' && <span>Checking paper availability…</span>}
            {status === 'ready' && <><CheckCircle size={17} className="text-success" aria-hidden="true"/><span><strong>{number(papers)}</strong> approved {papers === 1 ? 'paper' : 'papers'}</span><span className="study-status__separator"/><span><strong>{number(totalSubjects)}</strong> {totalSubjects === 1 ? 'subject' : 'subjects'}</span></>}
            {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers">Contribute a paper</Link>.</span>}
            {status === 'error' && <span>Couldn't load library availability. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
          </div>
          {label && <div className="study-resume"><History size={20} aria-hidden="true"/><div><h2>Continue studying</h2><p>{label}</p></div><Link to={academicLink(resolved)} className="study-link">Open my papers <ArrowRight size={15} aria-hidden="true"/></Link></div>}
        </div>
        <section className="study-section study-courses" aria-labelledby="course-title">
          <div className="study-section__head"><div><h2 id="course-title">Browse by course</h2><p>Find original papers by degree.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true"/></Link></div>
          <div className="study-course-grid">{streams.map(course => {
            const available = ready && course.paper_count > 0;
            const knownEmpty = ready && !course.paper_count;
            const Icon = getStreamIcon(course.id);
            return <Link key={course.id} to={'/pyq?stream=' + encodeURIComponent(course.id)} viewTransition className="study-course" data-available={available ? 'yes' : knownEmpty ? 'empty' : 'unknown'}><span className="study-course__icon"><Icon size={24} aria-hidden="true"/></span><span className="study-course__text"><strong>{course.name}</strong><span>{available ? paperText(course.paper_count) : knownEmpty ? 'No approved papers yet' : 'Browse course'}</span></span><ArrowRight className="study-course__arrow" size={16} aria-hidden="true"/></Link>;
          })}</div>
        </section>
        <aside className="study-desk" aria-labelledby="desk-title" ref={startRef}>
          <div className="study-desk__top"><div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt=""/></div><div><h2 id="desk-title">Your study desk</h2><p>Select your academic details once.</p></div></div>
          <AcademicPicker streams={streams} resolved={resolved} update={changeAcademic} showCounts={ready}/>
          <div className="study-selection-status" role="status">{label ? <><span>{ready ? selectedCount ? paperText(selectedCount) + ' for your selection' : 'No approved papers for this selection' : 'Availability not confirmed'}</span><button type="button" onClick={() => { scopeRequest.current?.abort(); clear(); setBusy(''); setNotice(''); }}>Clear selection</button></> : <span>Your selection is remembered in this browser.</span>}</div>
          {notice && <p className="study-guide-notice" role="alert">{notice}</p>}
          {ready && resolved.subject && selectedCount === 1 && <p className="study-evidence">One paper is enough for review, not enough to establish repetition across years.</p>}
          <div className="study-desk__paper" aria-busy={Boolean(busy)}>{tools.map(({ Icon, name, desc, mode }) => <button key={mode} type="button" onClick={() => start(mode)} disabled={Boolean(busy)} className={'study-desk__row' + (mode === 'plan' ? ' study-desk__row--primary' : '')}><Icon size={21} aria-hidden="true"/><div><strong>{busy === mode ? 'Finding approved papers…' : name}</strong><span>{desc}</span></div><ArrowRight size={17} aria-hidden="true"/></button>)}</div>
          <div className="study-desk__footer"><Link to="/practice" viewTransition><Target size={16} aria-hidden="true"/> General practice</Link><Link to="/ai" viewTransition><Bot size={17} aria-hidden="true"/> Open AI assistant</Link></div>
        </aside>
      </div>
    </section>
    <section ref={shelfRef} onFocus={() => setShelfNear(true)} className="study-wrap study-section study-shelves" aria-label="Paper collection">
      <div className="study-shelf">
        <div className="study-section__head"><div><h2>Recently added papers</h2><p>Latest approved additions to the library.</p></div><Link to="/pyq" className="study-link">View library <ArrowRight size={15} aria-hidden="true"/></Link></div>
        <PaperList papers={recent} expectedCount={papers} loading={recentStatus === 'loading'} error={recentStatus === 'error'} empty="No approved papers have been added yet."/>
      </div>
      <div className="study-shelf">
        <div className="study-section__head"><div><h2>Saved papers</h2><p>Keep frequently used papers close.</p></div><Link to="/profile?tab=saved" className="study-link"><Bookmark size={16} aria-hidden="true"/> View saved</Link></div>
        <PaperList papers={saved.slice(0,3)} empty="Save a paper from its details page to see it here."/>
        {practice.length > 0 && <Link to="/profile?tab=activity" className="study-progress-link"><Target size={18} aria-hidden="true"/> {practice.filter(p => p.status === 'reviewed').length} reviewed · {practice.filter(p => p.status === 'attempted').length} need practice <ArrowRight size={15} aria-hidden="true"/></Link>}
      </div>
    </section>
    <section className="study-wrap study-section study-bottom" aria-label="Contribute to SmartPYQ">
      <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true"/></div><div><h2>Help grow the paper library</h2><p>Share an original Osmania University paper. Approved and processed papers improve AI search, analysis, exam plans and practice.</p></div><Link to="/my-papers" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true"/></Link></div>
      <p className="study-note">AI-generated answers may need checking. Revision and model papers are based on available historical evidence—not guaranteed exam questions.</p>
    </section>
  </div>;
}
