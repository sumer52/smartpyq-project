import { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, Play, CheckCircle, Bookmark, Target, MessageCircle } from 'lucide-react';
import { apiClient } from '../lib/api';
import { getStreams } from '../data/pyqData';
import { getStreamIcon } from '../data/streamIcons';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';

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

export default function HomePage() {
  const navigate = useNavigate();
  const replayIntro = useSmartPYQIntroSafe()?.replayIntro ?? null;
  const reducedMotion = useReducedMotion();
  const [query, setQuery] = useState('');
  const [library, setLibrary] = useState({ papers: 0, subjects: 0, counts: {}, samples: null, nonSamples: null, streams: [] });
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
        setLibrary({ papers, subjects: subjects.size, counts, samples: Number.isFinite(catalog?.sample_count) ? catalog.sample_count : null, nonSamples: Number.isFinite(catalog?.non_sample_count) ? catalog.non_sample_count : null, streams });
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
        <div className="study-academic-grid" aria-hidden="true" />
        <div className={wrap + ' study-hero__grid'}>
          <motion.div className="study-hero__copy" initial={reducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
            <p className="study-eyebrow"><BookOpen size={17} aria-hidden="true" /> Osmania University exam preparation</p>
            <h1 id="home-title">Your Exams.<br />Your Strategy.</h1>
            <p className="study-description">Discover previous-year papers and practice samples separately. Use the paper library and AI-powered study tools to plan your revision with available source evidence.</p>
            <div className="study-main-actions">
              <Link to="/pyq" viewTransition className="study-primary"><BookOpen size={19} aria-hidden="true" /> Explore Question Papers</Link>
              <Link to={studyLink('doubt')} viewTransition className="study-link"><MessageCircle size={18} aria-hidden="true" /> Ask AI Tutor</Link>
            </div>
            <form onSubmit={search} className="study-search" role="search" aria-label="Search papers and questions">
              <Search size={21} aria-hidden="true" />
              <input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Search a subject or topic" />
              <button type="submit" className="study-primary">Search <ArrowRight size={17} aria-hidden="true" /></button>
            </form>
            <div className="study-hero__actions">
              <Link to="/pyq" viewTransition className="study-link"><BookOpen size={18} aria-hidden="true" /> Browse all papers <ArrowRight size={15} aria-hidden="true" /></Link>
              {replayIntro && <button onClick={replayIntro} type="button" className="study-quiet"><Play size={16} aria-hidden="true" /> Watch intro</button>}
            </div>
            <div className="study-status" role="status" aria-live="polite">
              {status === 'loading' && <span>Checking paper library…</span>}
              {status === 'ready' && <><CheckCircle size={17} className="text-success" aria-hidden="true" /><span><strong>{countText.format(library.papers)}</strong> library entries</span><span className="study-status__separator" /><span><strong>{countText.format(library.subjects)}</strong> {library.subjects === 1 ? 'subject' : 'subjects'}</span>{library.samples !== null && <span>{library.samples} sample • {library.nonSamples} non-sample</span>}{library.samples === null && <span>Source breakdown unavailable</span>}</>}
              {status === 'empty' && <span>No approved papers yet. <Link to="/my-papers">Contribute a paper</Link>.</span>}
              {status === 'error' && <span>Couldn't load library availability. <button type="button" onClick={() => setReload(n => n + 1)}>Retry</button></span>}
            </div>
          </motion.div>

          <aside className="study-desk" aria-labelledby="desk-title">
            <div className="study-desk__top">
              <div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt="" /></div>
              <div><h2 id="desk-title">Your AI study desk</h2><p>One assistant, five ways to prepare.</p></div>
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

      <section className={wrap + ' study-section'} aria-labelledby="course-title">
        <div className="study-section__head"><div><h2 id="course-title">Browse by course</h2><p>Choose your degree to see available papers.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <div className="study-course-grid">
          {courses.map(course => {
            const count = library.counts[course.displayName] || 0;
            const available = status === 'ready' && count > 0;
            const Icon = getStreamIcon(course.key);
            return <button key={course.key} type="button" disabled={!available} onClick={() => navigate('/pyq?stream=' + encodeURIComponent(course.key), { viewTransition: true })} className="study-course"><span className="study-course__icon"><Icon size={24} aria-hidden="true" /></span><span className="study-course__text"><strong>{course.displayName}</strong><span>{status === 'loading' ? 'Checking…' : status === 'error' ? 'Unavailable' : available ? countText.format(count) + (count === 1 ? ' library entry' : ' library entries') : 'No entries yet'}</span></span>{available && <ArrowRight className="study-course__arrow" size={16} aria-hidden="true" />}</button>;
          })}
        </div>
      </section>

      <AcademicCatalog streams={library.streams} status={status} navigate={navigate} />
      <section className={wrap + ' study-section study-bottom'} aria-label="Contribute to SmartPYQ">
        <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true" /></div><div><h2>Help grow the paper library</h2><p>Share an original Osmania University paper. Once approved and its questions extracted, the paper automatically improves AI search, analysis, exam plans and practice.</p></div><Link to="/my-papers" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <p className="study-note">AI-generated answers may need checking. Revision and model papers are based on available historical evidence—not guaranteed exam questions.</p>
      </section>
    </div>
  );
}

function AcademicCatalog({ streams, status, navigate }) {
  const [selection, setSelection] = useState({stream:'',spec:'',sem:'',subject:''});
  const available = streams.filter(x => x.paper_count > 0);
  const course = available.find(x => x.name === selection.stream);
  const specs = course?.specializations?.filter(x=>x.paper_count>0)||[];
  const spec = specs.find(x=>x.name===selection.spec);
  const semesters = spec?.semesters?.filter(x=>x.paper_count>0)||[];
  const semester = semesters.find(x=>x.name===selection.sem);
  const subjects = semester?.subjects?.filter(x=>x.paper_count>0)||[];
  function choose(key,val){const order=['stream','spec','sem','subject'];setSelection(old=>({...old,[key]:val,...Object.fromEntries(order.slice(order.indexOf(key)+1).map(k=>[k,'']))}));}
  const go=()=>{const q=new URLSearchParams({stream:selection.stream,specialization:selection.spec,semester:selection.sem,subject:selection.subject});navigate('/pyq?'+q);};
  return <section className="study-wrap study-section" aria-labelledby="academic-heading">
    <div className="study-section__head"><div><h2 id="academic-heading">Find your semester papers</h2><p>Choose from the library's available academic records.</p></div></div>
    {status==='ready' ? <div className="study-academic-panel"><div className="study-academic-fields">
      {[['stream','Course',available],['spec','Specialization',specs],['sem','Semester',semesters],['subject','Subject',subjects]].map(([key,label,items])=><label key={key}>{label}<select value={selection[key]} onChange={e=>choose(key,e.target.value)} disabled={!items.length}><option value="">Select {label.toLowerCase()}</option>{items.map(x=><option key={x.name} value={x.name}>{x.name}</option>)}</select></label>)}
    </div><div className="study-main-actions"><button className="study-primary" disabled={!selection.subject} onClick={go}>Find Question Papers <ArrowRight size={17}/></button><button className="study-quiet" onClick={()=>setSelection({stream:'',spec:'',sem:'',subject:''})}>Clear selection</button></div></div> : <p role="status">Academic choices are {status==='loading'?'loading…':status==='error'?'temporarily unavailable.': 'not available yet.'}</p>}
    <div className="study-prep-panel"><h2>Start a study session</h2><p>Choose a prompt or use your own question. Historical insights depend on available non-sample sources.</p><div className="study-prompt-list">{['Explain inheritance in Java','Solve a matrix problem','Show repeated questions in my subject'].map(prompt=><Link key={prompt} to={studyLink('doubt',prompt)} className="study-link">{prompt}<ArrowRight size={16}/></Link>)}</div></div>
  </section>;
}
