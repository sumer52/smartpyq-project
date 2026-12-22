import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Zap, Target, Bot, Upload, ArrowRight, Play, FileText, ChevronRight } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';

const courses = Object.entries(getStreams()).map(([key, course]) => ({ key, ...course }));
const normalize = (value) => String(value || '').toLowerCase().replace(/[^a-z0-9]/g, '');
const number = new Intl.NumberFormat('en-IN');
const tools = [
  { title: 'Find repeated questions', description: 'Compare reviewed papers and see the years behind each match.', href: '/intelligence', Icon: Zap },
  { title: 'Practice exam questions', description: 'Revise from the question bank and available teacher answers.', href: '/practice', Icon: Target },
  { title: 'Ask the study assistant', description: 'Get step-by-step explanations and export study answers as PDFs.', href: '/ai', Icon: Bot },
];

export default function HomePage() {
  const navigate = useNavigate();
  const intro = useSmartPYQIntroSafe();
  const replayIntro = intro?.replayIntro ?? null;
  const tiltFrame = useRef(0);
  const tiltStage = useRef(null);

  // Pointer-driven depth: only one composited update per animation frame.
  // The stage itself never transforms, so its hitbox stays stable.
  const resetTilt = () => {
    cancelAnimationFrame(tiltFrame.current);
    tiltFrame.current = 0;
    const stage = tiltStage.current;
    if (!stage) return;
    stage.style.removeProperty('--desk-tilt-x');
    stage.style.removeProperty('--desk-tilt-y');
  };

  const tiltLibrary = (event) => {
    if (event.pointerType !== 'mouse' ||
        !window.matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)').matches) return;
    const { clientX, clientY } = event;
    if (tiltFrame.current) cancelAnimationFrame(tiltFrame.current);
    tiltFrame.current = requestAnimationFrame(() => {
      const stage = tiltStage.current;
      if (!stage) return;
      const rect = stage.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const clamp = (n) => Math.min(1, Math.max(-1, n));
      stage.style.setProperty('--desk-tilt-x', (clamp((clientY - rect.top) / rect.height * 2 - 1) * -7).toFixed(2) + 'deg');
      stage.style.setProperty('--desk-tilt-y', (clamp((clientX - rect.left) / rect.width * 2 - 1) * 7).toFixed(2) + 'deg');
      tiltFrame.current = 0;
    });
  };

  useEffect(() => () => cancelAnimationFrame(tiltFrame.current), []);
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
          counts[normalize(s.name)] = Number(s.paper_count) || 0;
          (s.specializations || []).forEach(sp => (sp.semesters || []).forEach(se =>
            (se.subjects || []).forEach(sub => { if (sub?.name) subjects.add(sub.name); })));
        });
        const papers = Number.isFinite(catalog?.paper_count) ? catalog.paper_count :
          streams.reduce((sum, s) => sum + (Number(s.paper_count) || 0), 0);
        setLibrary({ papers, subjects: subjects.size, counts });
        setStatus(papers > 0 ? 'ready' : 'empty');
      } catch (error) {
        if (active) setStatus('error');
      }
    })();
    return () => { active = false; };
  }, [reload]);

  function search(event) {
    event.preventDefault();
    navigate(query.trim() ? '/pyq?q=' + encodeURIComponent(query.trim()) : '/pyq');
  }


  return (
    <div className="study-home" data-motion-ready={intro?.introActive ? "false" : "true"}>
      <section className="study-hero study-wrap" aria-labelledby="study-title">
        <div className="study-hero-copy">
          <p className="study-context"><BookOpen aria-hidden="true" size={17} /> Osmania University · Exam preparation</p>
          <h1 id="study-title">Past papers.<br />Better preparation.</h1>
          <p className="study-intro">Find previous-year question papers, compare repeated questions and practise for your semester exams — all in one place.</p>
          <form onSubmit={search} role="search" className="study-search">
            <div className="study-search-field">
              <Search aria-hidden="true" size={20} />
              <input type="search" name="q" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and subjects" placeholder="Mathematics, DBMS, B.Sc…" autoComplete="off" />
            </div>
            <button type="submit" className="study-primary">Search papers</button>
          </form>
          <div className="study-hero-actions">
            <Link to="/pyq" viewTransition className="study-plain-link"><BookOpen size={18} aria-hidden="true" /> Browse all papers <ArrowRight size={16} aria-hidden="true" /></Link>
            {replayIntro && <button type="button" className="study-plain-link" onClick={replayIntro}><Play size={17} aria-hidden="true" /> Replay Intro</button>}
          </div>
          <p className="study-access">Free to browse and practise. No student account needed.</p>
        </div>

        <div className="study-library-stage" ref={tiltStage} onPointerMove={tiltLibrary} onPointerLeave={resetTilt} onPointerCancel={resetTilt} onFocusCapture={resetTilt}>
          <div className="study-library-deck">
            <div className="study-library-sheet study-library-sheet--back" aria-hidden="true" />
            <div className="study-library-sheet study-library-sheet--middle" aria-hidden="true" />
            <div className="study-library" aria-labelledby="study-library-title">
          <div className="study-library-heading">
            <FileText size={22} aria-hidden="true" />
            <div><h2 id="study-library-title">Question paper library</h2><p>Select your course to find papers.</p></div>
          </div>
          <div className="study-library-status" role="status" aria-live="polite">
            {status === 'loading' && <span>Checking paper availability…</span>}
            {status === 'ready' && <span><strong>{number.format(library.papers)}</strong> approved papers <span aria-hidden="true">/</span> <strong>{number.format(library.subjects)}</strong> subjects</span>}
            {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers">Contribute a paper</Link>.</span>}
            {status === 'error' && <span>Paper counts unavailable. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
          </div>
          <div className="study-course-list">
            {courses.map(course => {
              const count = library.counts[normalize(course.displayName)] || 0;
              const Icon = getStreamIcon(course.key);
              return (
                <Link key={course.key} to={'/pyq?stream=' + encodeURIComponent(course.key)} viewTransition className="study-course">
                  <span className="study-course-icon"><Icon size={20} aria-hidden="true" /></span>
                  <span className="study-course-text"><strong>{course.displayName}</strong><small>{status === 'loading' || status === 'error' ? 'Browse subjects' : count > 0 ? number.format(count) + ' paper' + (count === 1 ? '' : 's') + ' available' : 'No approved papers yet'}</small></span>
                  <ChevronRight size={19} aria-hidden="true" />
                </Link>
              );
            })}
          </div>
          <div className="study-library-foot"><span>Course → Semester → Subject → Year</span><Link to="/pyq">Open library <ArrowRight size={15} aria-hidden="true" /></Link></div>
            </div>
          </div>
        </div>
      </section>

      <section className="study-wrap study-workflow" aria-labelledby="study-tools-title">
        <div className="study-section-head"><h2 id="study-tools-title">Make every study session count.</h2><p>Use the tools that match what you need to revise.</p></div>
        <div className="study-tools">
          {tools.map(({ title, description, href, Icon }, index) => (
            <Link key={href} to={href} viewTransition className={index === 0 ? 'study-tool study-tool-feature' : 'study-tool'}>
              <Icon size={24} aria-hidden="true" className="study-tool-icon" />
              <div><h3>{title}</h3><p>{description}</p>{index === 0 && <small>Past patterns are evidence, not exam predictions.</small>}</div>
              <ArrowRight size={19} aria-hidden="true" className="study-tool-arrow" />
            </Link>
          ))}
        </div>
      </section>

      <section className="study-wrap study-contribute" aria-labelledby="study-contribute-title">
        <div><h2 id="study-contribute-title">Have an old question paper?</h2><p>Share a PDF or image for review and help grow the library for other students.</p></div>
        <Link to="/my-papers" viewTransition className="study-outline"><Upload size={18} aria-hidden="true" /> Contribute a paper</Link>
      </section>
    </div>
  );
}
