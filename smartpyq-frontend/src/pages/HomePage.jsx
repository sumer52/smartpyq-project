import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, Play, CheckCircle, Bookmark, Target, MessageCircle } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';
import './HomePage.css';
import { studyLink } from '../lib/studyLinks';

const courses = Object.entries(getStreams()).map(([key, course]) => ({ key, ...course }));
const tools = [
  { Icon: GraduationCap, name: 'Plan my exam', desc: 'Choose course and semester; get Section A/B revision questions and model papers.', mode: 'plan' },
  { Icon: Layers, name: 'Analyze PYQs', desc: 'See repeated questions, marks and year-wise source evidence.', mode: 'analysis' },
  { Icon: Target, name: 'Practice questions', desc: 'Revise one question at a time; review and track progress.', mode: 'practice' },
  { Icon: Search, name: 'Search the paper library', desc: 'Find papers and extracted questions by topic or year.', mode: 'search' },
  { Icon: MessageCircle, name: 'Ask any subject', desc: 'Attach up to 6 PDFs, images or notes; get step-by-step answers in Hindi or English.', mode: 'doubt' },
];
const wrap = 'study-wrap';
const countText = new Intl.NumberFormat('en-IN');
const normalizeStream = name => String(name || '').toLowerCase().replace(/[^a-z0-9]/g, '');

export default function HomePage() {
  const navigate = useNavigate();
  const replayIntro = useSmartPYQIntroSafe()?.replayIntro ?? null;
  const [query, setQuery] = useState('');
  const [library, setLibrary] = useState({ papers: 0, subjects: 0, counts: {} });
  const [status, setStatus] = useState('loading');
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    setStatus('loading');
    (async () => {
      try {
        const catalog = await apiClient.getPaperCatalog();
        if (!active) return;
        const streams = Array.isArray(catalog?.streams) ? catalog.streams : [];
        const counts = {};
        const subjects = new Set();
        streams.forEach(s => {
          counts[normalizeStream(s.name)] = Number(s.paper_count) || 0;
          (s.specializations || []).forEach(sp => (sp.semesters || []).forEach(se =>
            (se.subjects || []).forEach(sub => { if (sub?.name) subjects.add(sub.name); })));
        });
        const papers = Number.isFinite(catalog?.paper_count) ? catalog.paper_count :
          streams.reduce((sum, s) => sum + (Number(s.paper_count) || 0), 0);
        setLibrary({ papers, subjects: subjects.size, counts });
        setStatus(papers > 0 ? 'ready' : 'empty');
      } catch {
        if (active) setStatus('error');
      }
    })();
    return () => { active = false; };
  }, [reload]);

  function search(event) {
    event.preventDefault();
    navigate(query.trim() ? '/search?q=' + encodeURIComponent(query.trim()) : '/pyq', { viewTransition: true });
  }

  return (
    <div className="study-home">
      <section className="study-hero" aria-labelledby="home-title">
        <div className={wrap + ' study-hero__grid'}>
          <div className="study-hero__copy">
            <p className="study-eyebrow"><BookOpen size={17} aria-hidden="true" /> Osmania University exam preparation</p>
            <h1 id="home-title">Study with a plan.<br /><span>Prepare with evidence.</span></h1>
            <p className="study-description">Find Osmania University previous-year papers, identify repeated questions and turn them into focused revision with your AI study assistant.</p>
            <div className="study-main-actions">
              <Link to={studyLink('plan')} viewTransition className="study-primary"><GraduationCap size={19} aria-hidden="true" /> Plan my exam <ArrowRight size={16} aria-hidden="true" /></Link>
              <Link to={studyLink('doubt')} viewTransition className="study-link"><MessageCircle size={18} aria-hidden="true" /> Ask a doubt</Link>
            </div>
            <form onSubmit={search} className="study-search" role="search" aria-label="Search papers and questions">
              <Search size={21} aria-hidden="true" />
              <input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Subject or topic" />
              <button type="submit" className="study-primary">Search <ArrowRight size={17} aria-hidden="true" /></button>
            </form>
            <div className="study-hero__actions">
              <Link to="/pyq" viewTransition className="study-link"><BookOpen size={18} aria-hidden="true" /> Browse all papers <ArrowRight size={15} aria-hidden="true" /></Link>
              {replayIntro && <button onClick={replayIntro} type="button" className="study-quiet"><Play size={16} aria-hidden="true" /> Watch intro</button>}
            </div>
            <div className="study-status" role="status" aria-live="polite">
              {status === 'loading' && <span>Checking paper availability…</span>}
              {status === 'ready' && <><CheckCircle size={17} className="text-success" aria-hidden="true" /><span><strong>{countText.format(library.papers)}</strong> approved {library.papers === 1 ? 'paper' : 'papers'}</span><span className="study-status__separator" /><span><strong>{countText.format(library.subjects)}</strong> {library.subjects === 1 ? 'subject' : 'subjects'}</span></>}
              {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers">Contribute a paper</Link>.</span>}
              {status === 'error' && <span>Couldn't load library availability. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
            </div>
          </div>

          <section className="study-section study-courses" aria-labelledby="course-title">
            <div className="study-section__head"><div><h2 id="course-title">Browse by course</h2><p>Start with your degree.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true" /></Link></div>
            <div className="study-course-grid">
              {courses.map(course => {
                const count = library.counts[normalizeStream(course.displayName)] || 0;
                const available = status === 'ready' && count > 0;
                const knownEmpty = (status === 'ready' || status === 'empty') && count === 0;
                const Icon = getStreamIcon(course.key);
                return <Link key={course.key} to={'/pyq?stream=' + encodeURIComponent(course.key)} viewTransition className="study-course" data-available={available ? 'yes' : knownEmpty ? 'empty' : 'unknown'}><span className="study-course__icon"><Icon size={24} aria-hidden="true" /></span><span className="study-course__text"><strong>{course.displayName}</strong><span>{available ? countText.format(count) + (count === 1 ? ' paper' : ' papers') : knownEmpty ? 'No approved papers yet' : 'Browse course'}</span></span><ArrowRight className="study-course__arrow" size={16} aria-hidden="true" /></Link>;
              })}
            </div>
          </section>

          <aside className="study-desk" aria-labelledby="desk-title">
            <div className="study-desk__top">
              <div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt="" /></div>
              <div><h2 id="desk-title">AI study desk</h2><p>Choose how you want to prepare.</p></div>
            </div>
            <div className="study-desk__paper">
              {tools.map(({ Icon, name, desc, mode }) =>
                <Link key={mode} to={studyLink(mode)} viewTransition className={'study-desk__row' + (mode === 'plan' ? ' study-desk__row--primary' : '')}>
                  <Icon size={21} aria-hidden="true" /><div><strong>{name}</strong><span>{desc}</span></div><ArrowRight size={17} aria-hidden="true" />
                </Link>
              )}
            </div>
            <div className="study-desk__footer">
              <Link to="/profile?tab=saved" viewTransition><Bookmark size={16} aria-hidden="true" /> Saved papers</Link>
              <Link to="/ai" viewTransition><Bot size={17} aria-hidden="true" /> Open AI assistant</Link>
            </div>
          </aside>
        </div>
      </section>


      <section className={wrap + ' study-section study-bottom'} aria-label="Contribute to SmartPYQ">
        <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true" /></div><div><h2>Help grow the paper library</h2><p>Share an original Osmania University paper. Once approved and its questions extracted, the paper automatically improves AI search, analysis, exam plans and practice.</p></div><Link to="/my-papers" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <p className="study-note">AI-generated answers may need checking. Revision and model papers are based on available historical evidence—not guaranteed exam questions.</p>
      </section>
    </div>
  );
}
