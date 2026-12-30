import { useEffect, useState, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, BookOpen, Layers, GraduationCap, Bot, Upload, ArrowRight, Play, CheckCircle, Bookmark, Target, MessageCircle } from 'lucide-react';
import { apiClient } from '../lib/api';
import { useSmartPYQIntroSafe } from '../components/intro/IntroExperienceContext';

import { studyLink } from '../lib/studyLinks';
import { academicOptions, academicQuery, changeSelection, contextPrompt, emptySelection, validYears, validateSelection } from '../lib/homeAcademic';
import { formatFileSize, isSamplePaper } from '../lib/paperPresentation';
import { isPaperSaved, toggleSavedPaper } from '../lib/savedPapers';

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
  const [query, setQuery] = useState('');
  const [library, setLibrary] = useState({ papers: 0, subjects: 0, counts: {}, samples: null, nonSamples: null, streams: [] });
  const [status, setStatus] = useState('loading');
  const [reload, setReload] = useState(0);
  const [selection, setSelection] = useState(emptySelection);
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
        if (papers > 0) {
          let saved;
          try { saved = JSON.parse(localStorage.getItem('smartpyq.home-academic.v1') || '{}'); } catch { saved = {}; }
          setSelection(validateSelection(streams, saved));
        }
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
            <h1 id="home-title">Your Exams.<br />Your Strategy.</h1>
            <p className="study-description">Discover previous-year papers and practice samples separately. Use the paper library and AI-powered study tools to plan your revision with available source evidence.</p>
            <div className="study-main-actions">
              <Link to="/pyq" viewTransition className="study-primary"><BookOpen size={19} aria-hidden="true" /> Explore Question Papers</Link>
              <Link to={studyLink('doubt',contextPrompt('Help me study',selection))} viewTransition className="study-link"><MessageCircle size={18} aria-hidden="true" /> Ask AI Tutor</Link>
            </div>
            <form onSubmit={search} className="study-search" role="search" aria-label="Search papers and questions">
              <Search size={21} aria-hidden="true" />
              <input type="search" name="q" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers and questions" placeholder="Search a subject or topic" />
              <button type="submit" className="study-primary">Search <ArrowRight size={17} aria-hidden="true" /></button>
            </form>
            <div className="study-search-suggestions study-hero-suggestions" aria-label="Suggested searches">{status === 'ready' && (Array.from(new Set(library.streams.flatMap(s=>s.specializations||[]).flatMap(sp=>sp.semesters||[]).flatMap(se=>se.subjects||[]).filter(s=>s.paper_count>0 && s.name).map(s=>s.name))).slice(0,3).map(name=><Link key={name} to={'/search?q='+encodeURIComponent(name)}>{name}</Link>))}</div>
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
          </div>

          <section className="study-desk" aria-labelledby="desk-title">
            <div className="study-desk__top">
              <div className="study-desk__mark"><img src="/smartpyq-mark.svg" width="40" height="40" alt="" /></div>
              <div><h2 id="desk-title">Your AI study desk</h2><p>One assistant, five ways to prepare.</p></div>
            </div>
            <div className="study-desk__paper">
              {tools.map(({ Icon, name, desc, mode }) =>
                <Link key={mode} to={studyLink(mode,contextPrompt(mode==='search'?'Find question papers':name,selection))} viewTransition className={'study-desk__row' + (mode === 'plan' ? ' study-desk__row--primary' : '')}>
                  <Icon size={21} aria-hidden="true" /><div><strong>{name}</strong><span>{desc}</span></div><ArrowRight size={17} aria-hidden="true" />
                </Link>
              )}
            </div>
            <div className="study-desk__footer">
              <Link to="/profile?tab=saved" viewTransition><Bookmark size={16} aria-hidden="true" /> Saved papers</Link>
              <Link to="/ai" viewTransition><Bot size={17} aria-hidden="true" /> Open AI assistant</Link>
            </div>
          </section>
        </div>
      </section>

      <AcademicCatalog streams={library.streams} status={status} navigate={navigate} selection={selection} setSelection={setSelection} />
      {status === 'ready' && <section className={wrap + ' study-section'} aria-labelledby="course-title">
        <div className="study-section__head"><div><h2 id="course-title">Browse available courses</h2><p>Live approved catalogue, including clearly marked samples.</p></div><Link to="/pyq" viewTransition className="study-link">All papers <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <div className="study-course-grid">{library.streams.filter(s=>s.paper_count>0).map(course=><Link key={course.name} to={'/pyq?'+academicQuery({stream:course.name})} className="study-course"><span className="study-course__icon"><GraduationCap size={24} aria-hidden="true" /></span><span className="study-course__text"><strong>{course.name}</strong><span>{countText.format(course.paper_count)} entries · {course.specializations?.length || 0} specializations</span></span><ArrowRight size={16} aria-hidden="true"/></Link>)}</div>
      </section>}
      <RecentPapers catalogStatus={status} totalNonSamples={library.nonSamples}/>
      <HelpSection/>
      <section className={wrap + ' study-section study-bottom'} aria-label="Contribute to SmartPYQ">
        <div className="study-contribute"><div className="study-contribute__icon"><Upload size={25} aria-hidden="true" /></div><div><h2>Help grow the paper library</h2><p>Share an original Osmania University paper. Once approved and its questions extracted, the paper automatically improves AI search, analysis, exam plans and practice.</p></div><Link to="/my-papers" viewTransition className="study-primary">Contribute a paper <ArrowRight size={17} aria-hidden="true" /></Link></div>
        <p className="study-note">AI-generated answers may need checking. Revision and model papers are based on available historical evidence—not guaranteed exam questions.</p>
      </section>
    </div>
  );
}

const SELECTION_KEY = 'smartpyq.home-academic.v1';

function AcademicCatalog({ streams, status, navigate, selection, setSelection }) {
  const { courses, specs, semesters, subjects } = academicOptions(streams, selection);
  const { stream, spec, sem, subject, year } = selection;
  const [yearState,setYearState] = useState({ key:'', rows:[], status:'idle' });
  const [retryYears,setRetryYears] = useState(0);
  const [prompt,setPrompt]=useState('');
  const contextKey = JSON.stringify([stream,spec,sem,subject]);
  const yearsReady = yearState.key===contextKey && yearState.status==='ready';
  const years = yearsReady ? yearState.rows : [];
  const yearStatus = !subject ? 'idle' : yearState.key===contextKey ? yearState.status : 'loading';
  useEffect(()=>{
    if(status==='ready') {
      try { localStorage.setItem(SELECTION_KEY,JSON.stringify(selection)); } catch { /* preference storage optional */ }
    }
  },[selection,status]);
  useEffect(()=>{
    if (!subject || status!=='ready') return;
    let active=true;
    setYearState({key:contextKey,rows:[],status:'loading'});
    apiClient.getYearAvailability({stream,specialization:spec,semester:sem,subject})
      .then(data=>{
        if(!active)return;
        const rows=validYears(data?.year_counts);
        setYearState({key:contextKey,rows,status:'ready'});
        setSelection(old=>old.year&&!rows.some(r=>String(r.year)===old.year)?{...old,year:''}:old);
      })
      .catch(()=>{if(active)setYearState({key:contextKey,rows:[],status:'error'})});
    return ()=>{active=false};
  },[contextKey,stream,spec,sem,subject,status,retryYears,setSelection]);
  const choose=(key,value)=>setSelection(old=>changeSelection(old,key,value));
  const validYear = !year || years.some(r=>String(r.year)===year);
  const safeSelection = validYear ? selection : {...selection,year:''};
  const go=()=>navigate('/pyq?'+academicQuery(safeSelection));
  const prompts = [
    ['Explain this topic','doubt'], ['Solve a mathematical problem','doubt'], ['Show repeated questions','analysis'],
    ['Generate exam-ready answers','doubt'], ['Prepare a revision summary','plan'],
  ];
  return <section className="study-wrap study-section" aria-labelledby="academic-heading">
    <div className="study-section__head"><div><h2 id="academic-heading">Find your semester papers</h2><p>Choose from available Osmania University academic records.</p></div><span className="study-quiet">Osmania University</span></div>
    {status==='ready' ? <div className="study-academic-panel"><div className="study-academic-fields">
      {[[ 'stream','Course',courses],['spec','Specialization',specs],['sem','Semester',semesters],['subject','Subject',subjects]].map(([key,label,items])=><label key={key}>{label}<select value={selection[key]} onChange={e=>choose(key,e.target.value)} disabled={!items.length}><option value="">Select {label.toLowerCase()}</option>{items.map(x=><option key={x.name} value={x.name}>{x.name} ({x.paper_count})</option>)}</select></label>)}
      <label>Year (optional)<select value={validYear ? year : ''} onChange={e=>choose('year',e.target.value)} disabled={!yearsReady||!years.length}><option value="">All years</option>{years.map(r=><option key={r.year} value={r.year}>{r.year} ({r.paper_count} {r.paper_count===1?'entry':'entries'}{Number.isFinite(r.sample_count)?', '+r.sample_count+' sample':''})</option>)}</select></label>
    </div>
    {subject && <p className="study-note" role="status">{yearStatus==='loading'?'Checking available years…':yearStatus==='error'?<>Year availability temporarily unavailable. <button type="button" onClick={()=>setRetryYears(n=>n+1)}>Retry</button></>:years.length?`${years.length} examination year${years.length===1?'':'s'} listed; samples are not historical evidence.`:'No years currently listed for this subject.'}</p>}
    <div className="study-main-actions"><button className="study-primary" disabled={!subject||!validYear} onClick={go}>Find Question Papers <ArrowRight size={17} aria-hidden="true"/></button><button className="study-quiet" onClick={()=>setSelection(emptySelection())}>Clear selection</button></div>
    {!!semesters.length && spec && <details className="study-subject-links"><summary>Browse {spec} semesters</summary><div className="study-search-suggestions">{semesters.map(node=><Link key={node.name} to={'/pyq?'+academicQuery({...selection,sem:node.name,subject:'',year:''})}>{node.name} · {node.subjects?.length||0} subjects · {node.paper_count} entries</Link>)}</div></details>}
    {!!subjects.length && <details className="study-subject-links"><summary>Browse available subjects</summary><div className="study-search-suggestions">{subjects.map(node=><Link key={node.name} to={'/pyq?'+academicQuery({...selection,subject:node.name,year:''})}>{node.name} · {node.paper_count} entries</Link>)}</div></details>}
    </div> : <p role="status">Academic choices are {status==='loading'?'loading…':status==='error'?'temporarily unavailable.': 'not available yet.'}</p>}
    <div className="study-prep-panel"><h2>Start a study session</h2><p>{subject?`Study context: ${subject} · ${sem}`:'Choose a prompt or ask your own question.'} Historical insights depend on available non-sample sources.</p>
      <form className="study-search study-ask-form" onSubmit={e=>{e.preventDefault();if(prompt.trim())navigate(studyLink('doubt',contextPrompt(prompt.trim(),safeSelection)));}}><MessageCircle size={19} aria-hidden="true"/><input value={prompt} onChange={e=>setPrompt(e.target.value)} aria-label="Your question for AI tutor" placeholder="Ask the AI tutor" maxLength={2800}/><button className="study-primary" disabled={!prompt.trim()}>Ask <ArrowRight size={17} aria-hidden="true"/></button></form>
      <div className="study-prompt-list">{prompts.map(([text,mode])=><Link key={text} to={studyLink(mode,contextPrompt(text,safeSelection))} className="study-link">{text}<ArrowRight size={16} aria-hidden="true"/></Link>)}</div><Link to={studyLink('doubt',contextPrompt('Help me solve a question from a PDF or image',safeSelection))} className="study-link"><Upload size={18} aria-hidden="true"/> Scan and solve in the AI tutor</Link>
    </div>
  </section>;
}

function RecentPapers({catalogStatus,totalNonSamples}) {
  const ref=useRef(null);
  const [visible,setVisible]=useState(false);
  const [result,setResult]=useState({status:'loading',papers:[],total:0});
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    if(visible)return;
    if(typeof IntersectionObserver==='undefined'){setVisible(true);return;}
    const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){setVisible(true);observer.disconnect();}},{rootMargin:'240px'});
    if(ref.current)observer.observe(ref.current);
    return()=>observer.disconnect();
  },[visible]);
  useEffect(()=>{
    if(!visible||catalogStatus!=='ready')return;
    let active=true;
    setResult({status:'loading',papers:[],total:0});
    apiClient.getPapers({per_page:20}).then(data=>{if(active)setResult({status:'ready',papers:(data?.papers||[]).filter(p=>p.status==='approved'),total:data?.total||0});})
      .catch(()=>{if(active)setResult({status:'error',papers:[],total:0});});
    return()=>{active=false};
  },[visible,catalogStatus,retry]);
  const nonSamples=result.papers.filter(p=>p.is_demo===false&&!isSamplePaper(p)).slice(0,3);
  const samples=result.papers.filter(isSamplePaper).slice(0,3);
  return <section ref={ref} className="study-wrap study-section" aria-labelledby="recent-title">
    <div className="study-section__head"><div><h2 id="recent-title">Recently added papers</h2><p>Latest approved library entries. Approval is not proof of original exam authenticity.</p></div><Link to="/pyq" className="study-link">View all papers <ArrowRight size={17}/></Link></div>
    {catalogStatus==='error'?<p>Paper availability is temporarily unavailable.</p>:catalogStatus==='empty'?<p>No approved papers yet.</p>:result.status==='loading'?<p role="status">Loading recent papers…</p>:result.status==='error'?<p role="status">Could not load recent papers. <button className="study-quiet" onClick={()=>setRetry(n=>n+1)}>Retry</button></p>:<>
      {nonSamples.length ? <div className="study-recent-grid">{nonSamples.map(p=><RecentCard key={p.id} paper={p}/>)}</div>:<p className="study-note">{totalNonSamples===0?'No approved non-sample papers are currently available.': 'No explicitly non-sample papers among the latest 20 entries.'} Historical exam claims are withheld.</p>}
      {samples.length>0&&<details className="study-subject-links"><summary>Sample practice papers (not official exam history)</summary><div className="study-recent-grid">{samples.map(p=><RecentCard key={p.id} paper={p}/>)}</div></details>}
    </>}
  </section>
}
function RecentCard({paper}) {
  const [saved,setSaved]=useState(()=>isPaperSaved(paper.id));
  const [download,setDownload]=useState('idle');
  const sample=isSamplePaper(paper);
  async function startDownload(){
    if(download==='loading')return;
    setDownload('loading');
    try {await apiClient.authorizePaperDownload(paper.id);setDownload('idle');}catch{setDownload('error');}
  }
  return <article className="study-recent-card">
    <span className={sample?'sample-paper-label':'study-paper-source'}>{sample?'Sample · not official exam history':'Approved non-sample · authenticity not independently verified'}</span>
    <h3>{paper.subject||paper.title}</h3><p>{[paper.stream,paper.specialization,paper.semester,paper.year].filter(Boolean).join(' · ')}</p><p>{[paper.exam_type,formatFileSize(paper.file_size)].filter(Boolean).join(' · ')}</p>
    <div className="study-recent-actions"><Link className="study-link" to={'/paper/'+paper.id}>Preview</Link><button className="study-quiet" disabled={download==='loading'} onClick={startDownload}>{download==='loading'?'Downloading…':'Download'}</button><button className="study-quiet" aria-pressed={saved} onClick={()=>setSaved(toggleSavedPaper(paper))}><Bookmark size={16} aria-hidden="true"/>{saved?'Saved':'Bookmark'}</button></div>
    {download==='error'&&<p role="alert">Download unavailable. Try again or report the issue.</p>}
  </article>
}
function HelpSection() {
  const faq=[
    ['Are predicted papers official?','No. Generated practice papers are study aids, not official examinations or guaranteed predictions.'],
    ['Are all question papers verified?','Approved entries can include samples. Source labels identify samples; approval alone does not establish authenticity.'],
    ['Can I download question papers?','Open a paper to preview and download its available PDF.'],
    ['How are repeated questions identified?','SmartPYQ analyzes extracted question text across available non-sample papers; the evidence may be limited or incomplete.'],
    ['Can I trust AI-generated answers?','Review them against your syllabus and authoritative material. AI answers can be incorrect.']
  ];
  return <section className="study-wrap study-section" aria-labelledby="help-heading">
    <div className="study-section__head"><div><h2 id="help-heading">How SmartPYQ works</h2><p>Three steps from your course to focused revision.</p></div></div>
    <ol className="study-recent-grid study-steps">{['Choose your course and subject','Explore available papers and source evidence','Prepare with the AI study assistant'].map((item,i)=><li key={item} className="study-recent-card"><span className="study-step-number">0{i+1}</span>{item}</li>)}</ol>
    <div className="study-prep-panel"><h2>Frequently asked questions</h2>{faq.map(([q,a])=><details className="study-subject-links" key={q}><summary>{q}</summary><p>{a}</p></details>)}<div className="study-main-actions"><Link to="/faq" className="study-link">All FAQs</Link><Link to="/report-issue" className="study-link">Report an incorrect question or broken PDF</Link><Link to="/contact" className="study-link">Suggest a feature or missing subject</Link></div></div>
  </section>
}
