import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Zap, Target, Upload, ArrowRight, Play, CheckCircle, MessageCircle, GraduationCap } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';
import AuroraGradient from '../components/ui/AuroraGradient';
import { studyLink } from '../lib/studyLinks';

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
    navigate(query.trim() ? '/search?q=' + encodeURIComponent(query.trim()) : '/pyq');
  }

  return (
    <div className="min-h-screen">
      <section className="relative overflow-hidden border-b border-white/10">
        <AuroraGradient />
        <div className={`${wrap} py-9 sm:py-14 lg:py-20 grid lg:grid-cols-[1.15fr_0.85fr] gap-10 items-center`}>
          <motion.div initial={reducedMotion ? false : { y: 12 }} animate={{ y: 0 }} transition={{ duration: 0.45 }}>
            <p className="text-sm text-[#D2BBFF] font-medium mb-4">Built for Osmania University students</p>
            <h1 className="text-4xl sm:text-5xl lg:text-[3.65rem] font-bold leading-[1.1] tracking-tight text-white mb-4">
              Your exam preparation,<br className="hidden sm:block" /> made personal.
            </h1>
            <p className="text-base sm:text-lg leading-relaxed text-[#E8DFEE] max-w-xl mb-6">
              Choose your course and semester. SmartPYQ AI turns available previous-year papers into section-wise revision plans, important questions and practice — with evidence you can check.
            </p>
            <div className="flex flex-wrap gap-3 mb-6"><Link to={studyLink("plan")} className={`btn btn-primary ${focus}`}><GraduationCap className="h-5 w-5" aria-hidden="true" /> Plan My Exam</Link><Link to={studyLink("doubt")} className={`btn btn-secondary ${focus}`}><MessageCircle className="h-4 w-4" aria-hidden="true" /> Ask a doubt</Link></div>
            <form onSubmit={search} className="flex items-center gap-2 max-w-xl mb-4">
              <label className="relative flex-1 min-w-0">
                <Search aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-[#CCC3D8]" />
                <input type="search" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Search papers" className={`w-full rounded-xl bg-white/[0.06] border border-white/20 py-3.5 pl-10 pr-3 text-white placeholder:text-[#CCC3D8] ${focus}`} />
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
          <motion.div className="relative rounded-2xl border border-brand-400/25 bg-[#15121B] p-5 sm:p-7 shadow-xl" initial={reducedMotion ? false : { y: 16 }} animate={{ y: 0 }} transition={{ duration: 0.45 }}>
            <div className="flex items-center gap-3 border-b border-white/10 pb-4 mb-5">
              <img src="/logo-mark.webp" alt="" className="h-10 w-10 object-contain" />
              <div><h2 className="text-lg font-semibold text-white">SmartPYQ AI</h2><p className="text-xs text-gray-400">Example exam plan conversation</p></div>
            </div>
            <p className="max-w-[92%] rounded-xl rounded-tl-sm border border-white/10 bg-white/5 p-3 text-sm text-gray-200 mb-3">Which course and semester are you studying?</p>
            <p className="ml-auto w-fit rounded-xl rounded-tr-sm border border-brand-400/30 bg-brand-500/20 p-3 text-sm text-white mb-3">B.Sc MSCS, Semester 5</p>
            <div className="rounded-xl rounded-tl-sm border border-white/10 bg-white/5 p-4">
              <p className="text-sm font-semibold text-white mb-3">Your revision plan</p>
              {['Subjects with available papers', 'Section A & B important questions', 'Model paper and guided practice'].map(label => <div key={label} className="flex gap-2 items-center text-sm text-gray-200 py-1.5"><CheckCircle className="h-4 w-4 text-brand-300 shrink-0" aria-hidden="true" />{label}</div>)}
              <p className="text-xs text-gray-400 mt-3 border-t border-white/10 pt-3">Historical preparation suggestions, not guaranteed exam questions.</p>
            </div>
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
        <h2 id="tools-title" className="text-2xl sm:text-3xl font-bold text-white mb-2">Study with SmartPYQ AI</h2>
        <p className="text-[#CCC3D8] mb-5">One assistant. Choose how you want to prepare.</p>
        <div className="divide-y divide-white/10 rounded-2xl border border-outline-variant bg-surface-container overflow-hidden">
          {[
            {Icon: GraduationCap, title:'Exam plan', desc:'Choose a stream, semester and subject. Get important questions and suggested model papers.', mode:'plan'},
            {Icon: Zap, title:'Analyze PYQs', desc:'Find repeats, marks and year-wise evidence from available approved papers.', mode:'analysis'},
            {Icon: Target, title:'Practice', desc:'Revise one question at a time, reveal answers and mark what needs practice.', mode:'practice'},
            {Icon: Search, title:'Search the library', desc:'Find papers and extracted questions by subject, topic or year.', mode:'search'},
            {Icon: MessageCircle, title:'Ask any subject', desc:'Get step-by-step solutions, Hindi or English exam answers, and downloadable notes.', mode:'doubt'},
          ].map(({Icon,title,desc,mode}) => <Link key={mode} to={studyLink(mode)} className={`flex items-center gap-4 p-4 sm:p-5 hover:bg-white/5 ${focus}`}><Icon className="h-6 w-6 shrink-0 text-brand-300" aria-hidden="true"/><div className="flex-1 min-w-0"><h3 className="font-semibold text-white">{title}</h3><p className="text-sm text-[#CCC3D8] mt-1">{desc}</p></div><ArrowRight className="h-5 w-5 shrink-0 text-brand-300" aria-hidden="true"/></Link>)}
        </div>
      </section>

      <section className={`${wrap} pb-12 sm:pb-16`}>
        <div className={`${card} border-brand-500/25 p-6 sm:p-8 flex flex-col sm:flex-row gap-5 sm:items-center sm:justify-between`}>
          <div className="flex items-start gap-4"><span className="p-3 rounded-xl bg-brand-500/15 text-brand-300"><Upload className="h-6 w-6" /></span><div><h2 className="text-xl sm:text-2xl font-bold text-white mb-2">Help grow the paper library</h2><p className="text-[#CCC3D8] max-w-xl leading-relaxed text-sm sm:text-base">Share an original Osmania University paper. After approval and question extraction, it automatically improves the AI assistant’s analysis, search and practice library.</p></div></div>
          <Link to="/my-papers" className={`btn btn-primary whitespace-nowrap shrink-0 ${focus}`}><Upload className="h-4 w-4" /> Contribute a Paper</Link>
        </div>
      </section>
    </div>
  );
}

