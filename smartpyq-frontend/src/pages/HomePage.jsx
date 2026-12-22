import { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, Play, CheckCircle, Bookmark, FileText } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';
import AuroraGradient from '../components/ui/AuroraGradient';
import { requestChatToggle } from '../lib/chatLauncher';

const courses = Object.entries(getStreams()).map(([key, course]) => ({ key, ...course }));
const tools = [
  { Icon: Layers, name: 'Question intelligence', desc: 'Explore repeated questions and past exam patterns.', href: '/intelligence' },
  { Icon: GraduationCap, name: 'Practice questions', desc: 'Revise topics and work through available questions.', href: '/practice' },
  { Icon: Bot, name: 'AI study assistant', desc: 'Get help understanding difficult concepts.', href: '/ai' },
];
const wrap = 'study-wrap';
const countText = new Intl.NumberFormat('en-IN');

export default function HomePage() {
  const navigate = useNavigate();
  const replayIntro = useSmartPYQIntroSafe()?.replayIntro ?? null;
  const reducedMotion = useReducedMotion();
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
          counts[s.name] = Number(s.paper_count) || 0;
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
    navigate(query.trim() ? '/pyq?q=' + encodeURIComponent(query.trim()) : '/pyq', { viewTransition: true });
  }

  return (
    <div className="study-home">
      <section className="study-hero" aria-labelledby="home-title">
        <AuroraGradient />
        <div className={wrap + ' study-hero__grid'}>
          <motion.div className="study-hero__copy" initial={reducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
            <p className="study-eyebrow"><BookOpen size={17} aria-hidden="true" /> Osmania University exam preparation</p>
            <h1 id="home-title">Past papers.<br /><span>Better preparation.</span></h1>
            <p className="study-description">Find previous-year question papers, uncover recurring topics and practise with AI-powered study assistance. Start with your course and subject.</p>
            <form onSubmit={search} className="study-search" role="search" aria-label="Search question papers">
              <Search size={21} aria-hidden="true" />
              <input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search subject or course" placeholder="Search Mathematics, B.Sc, Statistics…" />
              <button type="submit" className="study-primary">Search papers <ArrowRight size={17} aria-hidden="true" /></button>
            </form>
            <div className="study-hero__actions">
              <Link to="/pyq" viewTransition className="study-link"><BookOpen size={18} aria-hidden="true" /> Browse all papers <ArrowRight size={15} aria-hidden="true" /></Link>
              {replayIntro && <button onClick={replayIntro} type="button" className="study-quiet"><Play size={16} aria-hidden="true" /> Watch intro</button>}
            </div>
            <div className="study-status" role="status" aria-live="polite">
              {status === 'loading' && <span>Checking paper library…</span>}
              {status === 'ready' && <><CheckCircle size={17} className="text-success" aria-hidden="true" /><span><strong>{countText.format(library.papers)}</strong> approved {library.papers === 1 ? 'paper' : 'papers'}</span><span className="study-status__separator" /><span><strong>{countText.format(library.subjects)}</strong> {library.subjects === 1 ? 'subject' : 'subjects'}</span></>}
              {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers">Contribute a paper</Link>.</span>}
              {status === 'error' && <span>Couldn't load library availability. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
            </div>
          </motion.div>

          <aside className="study-desk" aria-labelledby="desk-title">
            <div className="study-desk__top">
              <div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt="" /></div>
              <div><h2 id="desk-title">Your study desk</h2><p>Choose what to work on next.</p></div>
            </div>
            <div className="study-desk__paper">
              <Link to="/pyq" viewTransition className="study-desk__row study-desk__row--primary">
                <FileText size={22} aria-hidden="true" />
                <div><strong>Find question papers</strong><span>Course, semester and subject</span></div>
                <ArrowRight size={17} aria-hidden="true" />
              </Link>
              {tools.map(({ Icon, name, desc, href }) =>
                <Link key={href} to={href} viewTransition className="study-desk__row">
                  <Icon size={21} aria-hidden="true" /><div><strong>{name}</strong><span>{desc}</span></div><ArrowRight size={17} aria-hidden="true" />
                </Link>
              )}
            </div>
            <div className="study-desk__footer">
              <Link to="/profile?tab=saved" viewTransition><Bookmark size={16} aria-hidden="true" /> Saved papers</Link>
              <button onClick={requestChatToggle} type="button"><Bot size={17} aria-hidden="true" /> Ask a question</button>
            </div>
          </aside>
        </div>
      </section>

      <section className={wrap + ' study-section'} aria-labelledby="course-title">
        <div className="study-section__head"><div><h2 id="course-title">Browse by course</h2><p>Choose your degree to see available papers.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <div className="study-course-grid">
          {courses.map(course => {
            const count = library.counts[course.displayName] || 0;
            const available = status === 'ready' && count > 0;
            const Icon = getStreamIcon(course.key);
            return <button key={course.key} type="button" disabled={!available} onClick={() => navigate('/pyq?stream=' + encodeURIComponent(course.key), { viewTransition: true })} className="study-course"><span className="study-course__icon"><Icon size={24} aria-hidden="true" /></span><span className="study-course__text"><strong>{course.displayName}</strong><span>{status === 'loading' ? 'Checking…' : status === 'error' ? 'Unavailable' : available ? countText.format(count) + (count === 1 ? ' paper' : ' papers') + ' available' : 'Coming soon'}</span></span>{available && <ArrowRight className="study-course__arrow" size={16} aria-hidden="true" />}</button>;
          })}
        </div>
      </section>

      <section className={wrap + ' study-section study-bottom'} aria-label="Contribute to SmartPYQ">
        <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true" /></div><div><h2>Help grow the paper library</h2><p>Have an Osmania University question paper? Share a PDF or image for review and help other students prepare.</p></div><Link to="/my-papers" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <p className="study-note">AI-generated guidance is not teacher-verified. Past exam patterns do not guarantee future questions.</p>
      </section>
    </div>
  );
}
