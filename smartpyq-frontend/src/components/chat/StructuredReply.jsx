import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import MathText from '../MathText';
import DemoBadge from '../DemoBadge';
import { BACKEND_URL } from '../../lib/backendUrl';
import { downloadTextFile, predictedPaperMarkdown } from '../../lib/chatPhase2';

// Adaptive Generative UI registry. The backend returns validated typed
// components (never arbitrary HTML/JS); anything unrecognised is dropped
// and the plain-text fallback stands. Validation here is hand-rolled
// (no extra dependency): type allowlist + shape checks per component.
const TYPES = new Set([
  'text', 'explanation', 'question_list', 'table', 'chart', 'mathematics',
  'code_block', 'revision_checklist', 'study_plan', 'flashcards', 'quiz',
  'predicted_paper', 'quick_replies', 'warning', 'progress_report',
  'flowchart', 'math_graph', 'pdf_preview',
]);

// Localized component chrome (labels only; evidence text is never altered).
const LABELS = {
  en: { copy: 'Copy', copied: 'Copied', reveal: 'Tap to reveal', flip: 'Tap to flip back',
    aiGenerated: '(AI-generated, not a PYQ)', score: 'Score', answered: 'answered',
    input: 'Input', output: 'Output', complexity: 'Complexity', examTip: 'Exam tip',
    basedOn: 'Based on', marks: 'marks', askedIn: (n) => `asked in ${n} papers`,
    exactRepeat: 'exact repeat', sourcePaper: 'Source paper', sortBy: (c) => `Sort by ${c}`,
    preview: 'Preview PDF', hidePreview: 'Hide preview', openPaper: 'Open paper page',
    download: 'Download PDF', previewFailed: 'Preview could not load. Use Download PDF instead.',
    exportPredicted: 'Export predicted paper (.md)', dataTable: 'Data table' },
  hi: { copy: 'कॉपी करें', copied: 'कॉपी हो गया', reveal: 'देखने के लिए टैप करें', flip: 'वापस पलटने के लिए टैप करें',
    aiGenerated: '(AI द्वारा बनाया गया, PYQ नहीं)', score: 'स्कोर', answered: 'उत्तर दिए',
    input: 'इनपुट', output: 'आउटपुट', complexity: 'जटिलता', examTip: 'परीक्षा टिप',
    basedOn: 'आधार', marks: 'अंक', askedIn: (n) => `${n} पेपरों में पूछा गया`,
    exactRepeat: 'सटीक दोहराव', sourcePaper: 'स्रोत पेपर', sortBy: (c) => `${c} के अनुसार क्रम`,
    preview: 'PDF प्रीव्यू', hidePreview: 'प्रीव्यू छिपाएँ', openPaper: 'पेपर पेज खोलें',
    download: 'PDF डाउनलोड करें', previewFailed: 'प्रीव्यू लोड नहीं हो सका। PDF डाउनलोड करें।',
    exportPredicted: 'अनुमानित पेपर एक्सपोर्ट करें (.md)', dataTable: 'डेटा तालिका' },
  hinglish: { copy: 'Copy karo', copied: 'Copy ho gaya', reveal: 'Dekhne ke liye tap karo', flip: 'Wapas flip karne ke liye tap karo',
    aiGenerated: '(AI-generated, PYQ nahi)', score: 'Score', answered: 'answered',
    input: 'Input', output: 'Output', complexity: 'Complexity', examTip: 'Exam tip',
    basedOn: 'Based on', marks: 'marks', askedIn: (n) => `${n} papers mein poochha gaya`,
    exactRepeat: 'exact repeat', sourcePaper: 'Source paper', sortBy: (c) => `${c} se sort karo`,
    preview: 'PDF preview', hidePreview: 'Preview chhupao', openPaper: 'Paper page kholo',
    download: 'PDF download karo', previewFailed: 'Preview load nahi ho saka. PDF download karo.',
    exportPredicted: 'Predicted paper export karo (.md)', dataTable: 'Data table' },
  te: { copy: 'కాపీ చేయండి', copied: 'కాపీ అయింది', reveal: 'చూడటానికి నొక్కండి', flip: 'వెనుకకు తిప్పడానికి నొక్కండి',
    aiGenerated: '(AI రూపొందించింది, PYQ కాదు)', score: 'స్కోర్', answered: 'సమాధానం ఇచ్చారు',
    input: 'ఇన్‌పుట్', output: 'అవుట్‌పుట్', complexity: 'సంక్లిష్టత', examTip: 'పరీక్ష చిట్కా',
    basedOn: 'ఆధారం', marks: 'మార్కులు', askedIn: (n) => `${n} పేపర్లలో అడిగారు`,
    exactRepeat: 'ఖచ్చితమైన పునరావృత్తి', sourcePaper: 'మూల పేపర్', sortBy: (c) => `${c} ప్రకారం క్రమం`,
    preview: 'PDF ప్రివ్యూ', hidePreview: 'ప్రివ్యూ దాచండి', openPaper: 'పేపర్ పేజీ తెరవండి',
    download: 'PDF డౌన్‌లోడ్ చేయండి', previewFailed: 'ప్రివ్యూ లోడ్ కాలేదు. PDF డౌన్‌లోడ్ చేయండి.',
    exportPredicted: 'ఊహించిన పేపర్ ఎగుమతి చేయండి (.md)', dataTable: 'డేటా పట్టిక' },
};
const labelsFor = (language) => LABELS[language] || LABELS.en;

export function validateStructured(payload) {
  if (!payload || !Array.isArray(payload.components)) return [];
  return payload.components.filter((c) => {
    if (!c || !TYPES.has(c.type) || typeof c !== 'object') return false;
    if (c.type === 'pdf_preview') {
      return Number.isInteger(c.paper_id) && c.paper_id > 0 && typeof c.title === 'string';
    }
    if (c.type === 'flowchart') {
      if (!Array.isArray(c.nodes) || !c.nodes.length || c.nodes.length > 30) return false;
      const ids = new Set(c.nodes.map((n) => n?.id));
      return ids.size === c.nodes.length
        && c.nodes.every((n) => /^[A-Za-z0-9_-]{1,40}$/.test(n.id) && typeof n.label === 'string')
        && (c.edges || []).every((e) => ids.has(e.source) && ids.has(e.target) && e.source !== e.target);
    }
    if (c.type === 'math_graph') {
      return Array.isArray(c.series) && c.series.length >= 1 && c.series.length <= 4
        && c.series.every((s) => Array.isArray(s.points) && s.points.length >= 1
          && s.points.every((pt) => Number.isFinite(pt.x) && Number.isFinite(pt.y)));
    }
    return true;
  });
}

function Table({ component, labels = LABELS.en }) {
  const [sortKey, setSortKey] = useState(null);
  const rows = [...(component.rows || [])];
  if (sortKey !== null) {
    rows.sort((a, b) => String(a[sortKey]).localeCompare(String(b[sortKey]), undefined, { numeric: true }));
  }
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <div style={{ overflowX: 'auto' }}>
        <table className="structured-table">
          <thead>
            <tr>{(component.columns || []).map((col, i) => (
              <th key={col}>
                <button type="button" onClick={() => setSortKey(i)} aria-label={labels.sortBy(col)}>{col}</button>
              </th>
            ))}</tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>{row.map((cell, j) => <td key={j}><MathText text={String(cell)} /></td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function Chart({ component }) {
  const bars = component.bars || [];
  const max = Math.max(1, ...bars.map((b) => Number(b.value) || 0));
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <div role="img" aria-label={`${component.title}: ${bars.map((b) => `${b.label} ${b.value}`).join(', ')}`}>
        {bars.map((bar) => (
          <div key={bar.label} className="structured-bar-row">
            <span className="structured-bar-label">{bar.label}</span>
            <span className="structured-bar-track">
              <span className="structured-bar" style={{ width: `${Math.round(((Number(bar.value) || 0) / max) * 100)}%` }} />
            </span>
            <span className="structured-bar-value">{bar.value}{component.unit ? ` ${component.unit}` : ''}</span>
          </div>
        ))}
      </div>
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function QuestionList({ component, labels = LABELS.en }) {
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <ul className="structured-questions">
        {(component.questions || []).map((q, i) => (
          <li key={q.question_id || i} className="structured-question">
            <p><MathText text={q.text} /> <DemoBadge isDemo={Boolean(q.is_demo)} /></p>
            <p className="structured-note">
              {[q.subject, q.year, q.marks ? `${q.marks} ${labels.marks}` : null,
                q.frequency > 1 ? labels.askedIn(q.frequency) : null,
                q.relation === 'exact_repeat' ? labels.exactRepeat : null]
                .filter(Boolean).join(' · ')}
              {q.citation?.paper_id && (
                <> · <Link to={`/paper/${q.citation.paper_id}`}>{q.citation.paper_title || labels.sourcePaper}</Link></>
              )}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Checklist({ component }) {
  const [done, setDone] = useState(() => new Set());
  const toggle = (i) => setDone((prev) => {
    const next = new Set(prev);
    if (next.has(i)) next.delete(i); else next.add(i);
    return next;
  });
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <ul className="structured-checklist">
        {(component.items || []).map((item, i) => (
          <li key={i}>
            <label>
              <input type="checkbox" checked={done.has(i)} onChange={() => toggle(i)} />
              <span style={done.has(i) ? { textDecoration: 'line-through' } : undefined}>{item.label}</span>
            </label>
            {item.detail && <p className="structured-note">{item.detail}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Flashcards({ component, labels = LABELS.en }) {
  const [open, setOpen] = useState(() => new Set());
  const toggle = (i) => setOpen((prev) => {
    const next = new Set(prev);
    if (next.has(i)) next.delete(i); else next.add(i);
    return next;
  });
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <div className="structured-flashcards">
        {(component.cards || []).map((card, i) => (
          <button key={i} type="button" className="structured-flashcard" onClick={() => toggle(i)}
            aria-expanded={open.has(i)}>
            <MathText text={open.has(i) ? card.back : card.front} />
            <span className="structured-note">{open.has(i) ? labels.flip : labels.reveal}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function Quiz({ component, labels = LABELS.en }) {
  const [picked, setPicked] = useState({});
  const questions = component.questions || [];
  const answered = Object.keys(picked).length;
  const score = questions.filter((q, i) => picked[i] === q.answer_index).length;
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      {questions.map((q, i) => (
        <div key={i} className="structured-quiz-q">
          <p><MathText text={q.question} />{q.source === 'ai_generated' && <span className="structured-note"> {labels.aiGenerated}</span>}</p>
          <div className="structured-quiz-options">
            {(q.options || []).map((option, j) => {
              const state = picked[i] === undefined ? '' : j === q.answer_index ? ' is-correct' : picked[i] === j ? ' is-wrong' : '';
              return (
                <button key={j} type="button" className={`structured-quiz-option${state}`}
                  onClick={() => setPicked((p) => ({ ...p, [i]: j }))}>
                  <MathText text={option} />
                </button>
              );
            })}
          </div>
          {picked[i] !== undefined && q.explanation && <p className="structured-note">{q.explanation}</p>}
        </div>
      ))}
      {answered > 0 && <p className="structured-note">{labels.score}: {score}/{answered} {labels.answered}</p>}
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function CodeBlock({ component, labels = LABELS.en }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="structured-block">
      <div className="structured-code-head">
        <span>{component.language}</span>
        <button type="button" onClick={() => {
          navigator.clipboard?.writeText(component.code).then(() => setCopied(true)).catch(() => {});
        }}>{copied ? labels.copied : labels.copy}</button>
      </div>
      <pre className="structured-code"><code>{component.code}</code></pre>
      {component.sample_input && <p className="structured-note">{labels.input}: {component.sample_input}</p>}
      {component.sample_output && <p className="structured-note">{labels.output}: {component.sample_output}</p>}
      {component.complexity && <p className="structured-note">{labels.complexity}: {component.complexity}</p>}
    </div>
  );
}


function Flowchart({ component }) {
  const byId = new Map((component.nodes || []).map((n) => [n.id, n]));
  const next = new Map((component.edges || []).map((e) => [e.source, e]));
  // Render in edge order from the first node; leftovers keep listed order.
  const ordered = [];
  const seen = new Set();
  let cursor = component.nodes?.[0];
  while (cursor && !seen.has(cursor.id)) {
    ordered.push(cursor); seen.add(cursor.id);
    const edge = next.get(cursor.id);
    cursor = edge ? byId.get(edge.target) : null;
  }
  for (const node of component.nodes || []) if (!seen.has(node.id)) ordered.push(node);
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <ol className="structured-flow" aria-label={component.text_alternative || component.title || 'Flowchart'}>
        {ordered.map((node, i) => (
          <li key={node.id} className={`structured-flow-node is-${node.kind || 'step'}`}>
            <span>{node.label}</span>
            {i < ordered.length - 1 && <span className="structured-flow-arrow" aria-hidden="true">↓</span>}
          </li>
        ))}
      </ol>
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function MathGraph({ component, labels }) {
  const series = component.series || [];
  const points = series.flatMap((s) => s.points || []);
  const xs = points.map((pt) => pt.x); const ys = points.map((pt) => pt.y);
  const minX = Math.min(...xs); const maxX = Math.max(...xs);
  const minY = Math.min(0, ...ys); const maxY = Math.max(...ys, minY + 1);
  const W = 320; const H = 160; const PAD = 28;
  const px = (x) => PAD + ((x - minX) / Math.max(1, maxX - minX)) * (W - PAD * 2);
  const py = (y) => H - PAD - ((y - minY) / (maxY - minY)) * (H - PAD * 2);
  const alt = component.text_alternative
    || points.map((pt) => `${pt.label || pt.x}: ${pt.y}`).join('; ');
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <svg className="structured-graph" viewBox={`0 0 ${W} ${H}`} role="img"
        aria-label={`${component.title || 'Graph'}. ${alt}`}>
        <line x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} stroke="currentColor" opacity="0.4" />
        <line x1={PAD} y1={PAD} x2={PAD} y2={H - PAD} stroke="currentColor" opacity="0.4" />
        {series.map((s, i) => (
          <g key={i}>
            {s.points.length > 1 && (
              <polyline fill="none" stroke="var(--text-accent, #C7BBA4)" strokeWidth="2"
                points={s.points.map((pt) => `${px(pt.x)},${py(pt.y)}`).join(' ')} />
            )}
            {s.points.map((pt, j) => (
              <g key={j}>
                <circle cx={px(pt.x)} cy={py(pt.y)} r="3.5" fill="var(--text-accent, #C7BBA4)" />
                <text x={px(pt.x)} y={H - PAD + 16} textAnchor="middle" fontSize="10" fill="currentColor">{pt.label || pt.x}</text>
                <text x={px(pt.x)} y={py(pt.y) - 8} textAnchor="middle" fontSize="10" fill="currentColor">{pt.y}</text>
              </g>
            ))}
          </g>
        ))}
      </svg>
      {(component.x_label || component.y_label) && (
        <p className="structured-note">{[component.x_label, component.y_label].filter(Boolean).join(' · ')}</p>
      )}
      <details>
        <summary>{labels.dataTable}</summary>
        <table className="structured-table">
          <thead><tr><th>{component.x_label || 'x'}</th><th>{component.y_label || 'y'}</th></tr></thead>
          <tbody>{points.map((pt, i) => (
            <tr key={i}><td>{pt.label || pt.x}</td><td>{pt.y}</td></tr>
          ))}</tbody>
        </table>
      </details>
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function PdfPreview({ component, labels }) {
  const [blobUrl, setBlobUrl] = useState('');
  const [state, setState] = useState('idle'); // idle | loading | open | error
  const urlRef = useRef('');
  useEffect(() => () => { if (urlRef.current) URL.revokeObjectURL(urlRef.current); }, []);
  // The download URL is built from the validated paper id against the
  // configured backend origin only — never from payload data. The PDF is
  // fetched as a blob so the preview frame stays same-origin/blob under CSP.
  const downloadUrl = `${BACKEND_URL}/api/v1/papers/${component.paper_id}/download`;
  const toggle = async () => {
    if (state === 'open') { setState('idle'); return; }
    if (blobUrl) { setState('open'); return; }
    setState('loading');
    try {
      const response = await fetch(downloadUrl);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      urlRef.current = URL.createObjectURL(blob);
      setBlobUrl(urlRef.current);
      setState('open');
    } catch {
      setState('error');
    }
  };
  return (
    <div className="structured-block structured-pdf">
      <h4>{component.title} <DemoBadge isDemo={Boolean(component.is_demo)} /></h4>
      <p className="structured-note">
        {[component.subject, component.semester, component.year].filter(Boolean).join(' · ')}
      </p>
      {component.is_demo && component.notice && (
        <p className="structured-note" role="note">{component.notice}</p>
      )}
      <div className="structured-pdf-actions">
        <button type="button" className="btn btn-sm btn-secondary" onClick={toggle}
          disabled={state === 'loading'} aria-expanded={state === 'open'}>
          {state === 'open' ? labels.hidePreview : labels.preview}
        </button>
        <a className="btn btn-sm btn-ghost" href={downloadUrl} target="_blank" rel="noopener noreferrer">{labels.download}</a>
        <Link className="btn btn-sm btn-ghost" to={`/paper/${component.paper_id}`}>{labels.openPaper}</Link>
      </div>
      {state === 'error' && <p className="structured-note" role="alert">{labels.previewFailed}</p>}
      {state === 'open' && blobUrl && (
        <iframe className="structured-pdf-frame" src={blobUrl} title={component.title} />
      )}
    </div>
  );
}

export default function StructuredReply({ payload, onQuickReply, language }) {
  const labels = labelsFor(language || payload?.language);
  const components = validateStructured(payload);
  if (!components.length) return null;
  return (
    <div className="structured-reply">
      {components.map((component, i) => {
        switch (component.type) {
          case 'text':
          case 'explanation':
            return (
              <div key={i} className="structured-block">
                {component.title && <h4>{component.title}</h4>}
                <p><MathText text={component.markdown} /></p>
                {!!component.steps?.length && (
                  <ol>{component.steps.map((step, j) => <li key={j}><MathText text={step} /></li>)}</ol>
                )}
                {component.exam_tip && <p className="structured-note">{labels.examTip}: {component.exam_tip}</p>}
              </div>
            );
          case 'warning':
            return <div key={i} className="structured-block structured-warning" role="note"><MathText text={component.markdown} /></div>;
          case 'table': return <Table key={i} component={component} labels={labels} />;
          case 'chart': return <Chart key={i} component={component} />;
          case 'question_list': return <QuestionList key={i} component={component} labels={labels} />;
          case 'mathematics':
            return (
              <div key={i} className="structured-block">
                <MathText text={`$${component.latex}$`} />
                {component.caption && <p className="structured-note">{component.caption}</p>}
              </div>
            );
          case 'code_block': return <CodeBlock key={i} component={component} labels={labels} />;
          case 'revision_checklist': return <Checklist key={i} component={component} />;
          case 'flashcards': return <Flashcards key={i} component={component} labels={labels} />;
          case 'quiz': return <Quiz key={i} component={component} labels={labels} />;
          case 'study_plan':
            return (
              <div key={i} className="structured-block">
                {component.title && <h4>{component.title}</h4>}
                {(component.days || []).map((day) => (
                  <div key={day.day} className="structured-plan-day">
                    <strong>{day.day}: {day.focus}</strong>
                    <ul>{(day.tasks || []).map((task, j) => <li key={j}>{task}</li>)}</ul>
                  </div>
                ))}
                {component.note && <p className="structured-note">{component.note}</p>}
              </div>
            );
          case 'predicted_paper':
            return (
              <div key={i} className="structured-block structured-predicted">
                <h4>{component.title}</h4>
                <p className="structured-warning">{component.label}</p>
                {(component.sections || []).map((section) => (
                  <div key={section.name}>
                    <strong>{section.name}{section.marks ? ` — ${section.marks} ${labels.marks}` : ''}</strong>
                    <ol>{(section.questions || []).map((q, j) => <li key={j}><MathText text={q} /></li>)}</ol>
                    {section.rationale && <p className="structured-note">{section.rationale}</p>}
                  </div>
                ))}
                {component.based_on && <p className="structured-note">{labels.basedOn}: {component.based_on}</p>}
                <button type="button" className="btn btn-sm btn-secondary structured-export"
                  onClick={() => downloadTextFile('smartpyq-predicted-paper.md', predictedPaperMarkdown(component))}>
                  {labels.exportPredicted}
                </button>
              </div>
            );
          case 'progress_report':
            return (
              <div key={i} className="structured-block">
                {component.title && <h4>{component.title}</h4>}
                <ul>{(component.rows || []).map((row, j) => (
                  <li key={j}>{row.label}: <strong>{row.value}</strong></li>
                ))}</ul>
                {component.note && <p className="structured-note">{component.note}</p>}
              </div>
            );
          case 'quick_replies':
            return (
              <div key={i} className="structured-quick-replies">
                {(component.options || []).map((option) => (
                  <button key={option} type="button" className="btn btn-sm btn-ghost btn-pill"
                    onClick={() => onQuickReply?.(option)}>{option}</button>
                ))}
              </div>
            );
          case 'flowchart': return <Flowchart key={i} component={component} />;
          case 'math_graph': return <MathGraph key={i} component={component} labels={labels} />;
          case 'pdf_preview': return <PdfPreview key={i} component={component} labels={labels} />;
          default:
            return null;
        }
      })}
    </div>
  );
}
