import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Zap, Target, Bot, Upload, ArrowRight, Play, CheckCircle } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';
import AuroraGradient from '../components/ui/AuroraGradient';
import { requestChatToggle } from '../lib/chatLauncher';

const courses = Object.entries(getStreams()).map(([key, course]) => ({ key, ...course }));
const wrap = 'relative mx-auto w-full max-w-6xl px-4 sm:px-6 lg:px-8';
const card = 'rounded-2xl border border-outline-variant bg-surface-container';
const focus = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-300 focus-visible:ring-offset-2 focus-visible:ring-offset-[#15121B]';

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
    <div className="min-h-screen">
      <section className="relative overflow-hidden border-b border-white/10">
        <AuroraGradient />
        <div className={`${wrap} py-9 sm:py-14 lg:py-20 grid lg:grid-cols-[1.15fr_0.85fr] gap-10 items-center`}>
          <motion.div initial={reducedMotion ? false : { y: 12 }} animate={{ y: 0 }} transition={{ duration: 0.45 }}>
            <p className="text-sm text-[#D2BBFF] font-medium mb-4">Built for Osmania University students</p>
            <h1 className="text-4xl sm:text-5xl lg:text-[3.65rem] font-bold leading-[1.1] tracking-tight text-white mb-4">
              Learn smarter.<br /><span className="text-brand-300">Prepare better.</span>
            </h1>
            <p className="text-base sm:text-lg leading-relaxed text-[#E8DFEE] max-w-xl mb-6">
              Find previous-year question papers (PYQs), explore past exam patterns, practise questions and get AI-powered study assistance — all in one place.
            </p>
            <form onSubmit={search} className="flex items-center gap-2 max-w-xl mb-4">
              <label className="relative flex-1 min-w-0">
                <Search aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-[#CCC3D8]" />
                <input type="search" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers, subjects, and courses" placeholder="Search subject or course" className={`w-full rounded-xl bg-white/[0.06] border border-white/20 py-3.5 pl-10 pr-3 text-white placeholder:text-[#CCC3D8] ${focus}`} />
              </label>
              <button type="submit" className={`btn btn-primary whitespace-nowrap ${focus}`}><Search className="h-4 w-4" aria-hidden="true" /> Search</button>
            </form>
            <div className="flex flex-wrap gap-x-5 gap-y-3 items-center text-sm">
              <Link to="/pyq" className={`btn btn-secondary ${focus}`}><BookOpen className="h-4 w-4" /> Browse Papers</Link>
              {replayIntro && <button onClick={replayIntro} className={`inline-flex items-center gap-2 text-[#D2BBFF] hover:text-white rounded ${focus}`}><Play className="h-4 w-4" /> Replay Intro</button>}
            </div>
            <div className="mt-6 flex flex-wrap items-center gap-3 text-sm text-[#CCC3D8]" aria-live="polite">
              {status === 'loading' && <span>Checking paper library…</span>}
              {status === 'ready' && <><CheckCircle className="h-4 w-4 text-green-400" aria-hidden="true" /><span><strong className="text-white">{library.papers}</strong> approved paper{library.papers === 1 ? '' : 's'}</span><span aria-hidden="true">·</span><span><strong className="text-white">{library.subjects}</strong> subject{library.subjects === 1 ? '' : 's'}</span></>}
              {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers" className="underline text-[#D2BBFF]">Contribute a paper</Link>.</span>}
              {status === 'error' && <span>Library availability could not be loaded. <button onClick={() => setReload(n => n + 1)} className="underline text-[#D2BBFF]">Retry</button></span>}
            </div>
          </motion.div>
          <motion.div className={`hidden lg:block ${card} p-7`} initial={reducedMotion ? false : { y: 16 }} animate={{ y: 0 }} transition={{ duration: 0.55 }}>
            <h2 className="font-semibold text-white text-xl mb-5">Your exam preparation</h2>
            {[{Icon: BookOpen, name: 'Find papers', desc: 'Choose a course, semester and subject.'}, {Icon: Zap, name: 'Explore exam patterns', desc: 'Review available past-paper evidence.'}, {Icon: Target, name: 'Practise questions', desc: 'Build confidence in your topics.'}].map(({Icon, name, desc}) => <div key={name} className="flex gap-4 items-start border-t border-white/10 py-5"><div className="rounded-xl bg-brand-500/15 p-3 text-brand-300"><Icon className="h-5 w-5" /></div><div><h3 className="font-semibold text-white mb-1">{name}</h3><p className="text-sm text-[#CCC3D8]">{desc}</p></div></div>)}
          </motion.div>
        </div>
      </section>

      <section className={`${wrap} py-9 sm:py-12`} aria-labelledby="course-title">
        <div className="flex items-center justify-between gap-3 mb-5"><h2 id="course-title" className="text-2xl sm:text-3xl font-bold text-white">Browse by Course</h2><Link to="/pyq" className={`text-sm text-[#D2BBFF] inline-flex items-center gap-1 ${focus}`}>All papers <ArrowRight className="h-4 w-4" /></Link></div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 sm:gap-4">
          {courses.map(course => {
            const count = library.counts[course.displayName] || 0;
            const available = status === 'ready' && count > 0;
            const Icon = getStreamIcon(course.key);
            return <motion.button key={course.key} type="button" disabled={!available} onClick={() => navigate('/pyq?stream=' + encodeURIComponent(course.key))} whileHover={available && !reducedMotion ? { y: -3 } : undefined} className={`${card} p-4 sm:p-5 text-left ${focus} ${available ? 'hover:border-brand-400/60 cursor-pointer' : 'cursor-default'}`}><span className="inline-flex p-3 rounded-xl bg-brand-500/15 text-brand-300 mb-3"><Icon className="h-5 w-5" /></span><strong className="block text-lg text-white">{course.displayName}</strong><span className="block mt-1 text-sm text-[#CCC3D8]">{status === 'loading' ? 'Checking…' : status === 'error' ? 'Unavailable' : available ? `${count} paper${count === 1 ? '' : 's'} available` : 'Coming soon'}</span></motion.button>;
          })}
        </div>
      </section>

      <section className={`${wrap} pb-10 sm:pb-14`} aria-labelledby="tools-title">
        <h2 id="tools-title" className="text-2xl sm:text-3xl font-bold text-white mb-5">Study Tools</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <Link to="/intelligence" className={`${card} p-5 sm:p-6 group hover:border-brand-400/60 ${focus}`}><Zap className="h-6 w-6 text-brand-300 mb-4" /><h3 className="text-lg font-semibold text-white mb-2">AI Question Analysis</h3><p className="text-[#CCC3D8] text-sm leading-relaxed mb-4">Find repeated questions, related topics and historical patterns when reviewed papers are available. Past patterns do not guarantee future questions.</p><span className="inline-flex items-center gap-2 text-sm text-[#D2BBFF]">Explore AI Analysis <ArrowRight className="h-4 w-4" /></span></Link>
          <Link to="/practice" className={`${card} p-5 sm:p-6 group hover:border-brand-400/60 ${focus}`}><Target className="h-6 w-6 text-brand-300 mb-4" /><h3 className="text-lg font-semibold text-white mb-2">Practice Questions</h3><p className="text-[#CCC3D8] text-sm leading-relaxed mb-4">Use available questions to revise important concepts and track your preparation.</p><span className="inline-flex items-center gap-2 text-sm text-[#D2BBFF]">Start Practising <ArrowRight className="h-4 w-4" /></span></Link>
          <button type="button" onClick={requestChatToggle} className={`${card} p-5 sm:p-6 text-left hover:border-brand-400/60 ${focus}`}><Bot className="h-6 w-6 text-brand-300 mb-4" /><h3 className="text-lg font-semibold text-white mb-2">AI Study Assistant</h3><p className="text-[#CCC3D8] text-sm leading-relaxed mb-4">Ask for explanations, study guidance and help understanding difficult topics.</p><span className="inline-flex items-center gap-2 text-sm text-[#D2BBFF]">Ask SmartPYQ <ArrowRight className="h-4 w-4" /></span></button>
        </div>
      </section>

      <section className={`${wrap} pb-12 sm:pb-16`}>
        <div className={`${card} border-brand-500/25 p-6 sm:p-8 flex flex-col sm:flex-row gap-5 sm:items-center sm:justify-between`}>
          <div className="flex items-start gap-4"><span className="p-3 rounded-xl bg-brand-500/15 text-brand-300"><Upload className="h-6 w-6" /></span><div><h2 className="text-xl sm:text-2xl font-bold text-white mb-2">Help grow the paper library</h2><p className="text-[#CCC3D8] max-w-xl leading-relaxed text-sm sm:text-base">Have an Osmania University question paper? Share a PDF or image for review and help other students prepare.</p></div></div>
          <Link to="/my-papers" className={`btn btn-primary whitespace-nowrap shrink-0 ${focus}`}><Upload className="h-4 w-4" /> Contribute a Paper</Link>
        </div>
      </section>
    </div>
  );
}

