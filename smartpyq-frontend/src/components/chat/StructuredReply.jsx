import { useState } from 'react';
import { Link } from 'react-router-dom';
import MathText from '../MathText';
import DemoBadge from '../DemoBadge';

// Adaptive Generative UI registry. The backend returns validated typed
// components (never arbitrary HTML/JS); anything unrecognised is dropped
// and the plain-text fallback stands. Validation here is hand-rolled
// (no extra dependency): type allowlist + shape checks per component.
const TYPES = new Set([
  'text', 'explanation', 'question_list', 'table', 'chart', 'mathematics',
  'code_block', 'revision_checklist', 'study_plan', 'flashcards', 'quiz',
  'predicted_paper', 'quick_replies', 'warning', 'progress_report',
]);

export function validateStructured(payload) {
  if (!payload || !Array.isArray(payload.components)) return [];
  return payload.components.filter(
    (c) => c && TYPES.has(c.type) && typeof c === 'object',
  );
}

function Table({ component }) {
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
                <button type="button" onClick={() => setSortKey(i)} aria-label={`Sort by ${col}`}>{col}</button>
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

function QuestionList({ component }) {
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      <ul className="structured-questions">
        {(component.questions || []).map((q, i) => (
          <li key={q.question_id || i} className="structured-question">
            <p><MathText text={q.text} /> <DemoBadge paper={q} /></p>
            <p className="structured-note">
              {[q.subject, q.year, q.marks ? `${q.marks} marks` : null,
                q.frequency > 1 ? `asked in ${q.frequency} papers` : null,
                q.relation === 'exact_repeat' ? 'exact repeat' : null]
                .filter(Boolean).join(' · ')}
              {q.citation?.paper_id && (
                <> · <Link to={`/paper/${q.citation.paper_id}`}>{q.citation.paper_title || 'Source paper'}</Link></>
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

function Flashcards({ component }) {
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
            <span className="structured-note">{open.has(i) ? 'Tap to flip back' : 'Tap to reveal'}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function Quiz({ component }) {
  const [picked, setPicked] = useState({});
  const questions = component.questions || [];
  const answered = Object.keys(picked).length;
  const score = questions.filter((q, i) => picked[i] === q.answer_index).length;
  return (
    <div className="structured-block">
      {component.title && <h4>{component.title}</h4>}
      {questions.map((q, i) => (
        <div key={i} className="structured-quiz-q">
          <p><MathText text={q.question} />{q.source === 'ai_generated' && <span className="structured-note"> (AI-generated, not a PYQ)</span>}</p>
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
      {answered > 0 && <p className="structured-note">Score: {score}/{answered} answered</p>}
      {component.note && <p className="structured-note">{component.note}</p>}
    </div>
  );
}

function CodeBlock({ component }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="structured-block">
      <div className="structured-code-head">
        <span>{component.language}</span>
        <button type="button" onClick={() => {
          navigator.clipboard?.writeText(component.code).then(() => setCopied(true)).catch(() => {});
        }}>{copied ? 'Copied' : 'Copy'}</button>
      </div>
      <pre className="structured-code"><code>{component.code}</code></pre>
      {component.sample_input && <p className="structured-note">Input: {component.sample_input}</p>}
      {component.sample_output && <p className="structured-note">Output: {component.sample_output}</p>}
      {component.complexity && <p className="structured-note">Complexity: {component.complexity}</p>}
    </div>
  );
}

export default function StructuredReply({ payload, onQuickReply }) {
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
                {component.exam_tip && <p className="structured-note">Exam tip: {component.exam_tip}</p>}
              </div>
            );
          case 'warning':
            return <div key={i} className="structured-block structured-warning" role="note"><MathText text={component.markdown} /></div>;
          case 'table': return <Table key={i} component={component} />;
          case 'chart': return <Chart key={i} component={component} />;
          case 'question_list': return <QuestionList key={i} component={component} />;
          case 'mathematics':
            return (
              <div key={i} className="structured-block">
                <MathText text={`$${component.latex}$`} />
                {component.caption && <p className="structured-note">{component.caption}</p>}
              </div>
            );
          case 'code_block': return <CodeBlock key={i} component={component} />;
          case 'revision_checklist': return <Checklist key={i} component={component} />;
          case 'flashcards': return <Flashcards key={i} component={component} />;
          case 'quiz': return <Quiz key={i} component={component} />;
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
                    <strong>{section.name}{section.marks ? ` — ${section.marks} marks` : ''}</strong>
                    <ol>{(section.questions || []).map((q, j) => <li key={j}><MathText text={q} /></li>)}</ol>
                    {section.rationale && <p className="structured-note">{section.rationale}</p>}
                  </div>
                ))}
                {component.based_on && <p className="structured-note">Based on: {component.based_on}</p>}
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
          default:
            return null;
        }
      })}
    </div>
  );
}
