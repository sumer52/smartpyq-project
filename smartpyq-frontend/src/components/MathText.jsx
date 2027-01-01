import React, { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { tokenizeMath } from '../lib/mathText';

// Renders question text with maths typeset safely: KaTeX with trust
// disabled and bounded expansion; malformed maths falls back to the raw
// text (never HTML from the source). `terms` highlights search matches in
// the plain-text segments only.
function Formula({ source, display }) {
  const rendered = useMemo(() => {
    try {
      return katex.renderToString(source, {
        displayMode: display, throwOnError: true, trust: false,
        maxExpand: 200, maxSize: 20, output: 'htmlAndMathml',
      });
    } catch {
      return null;
    }
  }, [source, display]);
  if (!rendered) return <span>{source}</span>;
  return (
    <span
      className={display ? 'block max-w-full overflow-x-auto py-1' : 'inline-block max-w-full align-middle'}
      dangerouslySetInnerHTML={{ __html: rendered }}
    />
  );
}

const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function Plain({ text, terms }) {
  const list = (terms || []).filter(Boolean);
  if (!list.length) return text;
  const pattern = new RegExp(`(${list.map(escapeRegExp).join('|')})`, 'gi');
  const lowered = new Set(list.map((t) => t.toLowerCase()));
  return text.split(pattern).map((part, i) => (
    lowered.has(part.toLowerCase())
      ? <mark key={i} className="rounded bg-amber-200/70 px-0.5 text-inherit">{part}</mark>
      : <React.Fragment key={i}>{part}</React.Fragment>
  ));
}

export default function MathText({ text, terms }) {
  const segments = useMemo(() => tokenizeMath(text), [text]);
  return (
    <>
      {segments.map((segment, i) => (
        segment.type === 'math'
          ? <Formula key={i} source={segment.value} display={segment.display} />
          : <Plain key={i} text={segment.value} terms={terms} />
      ))}
    </>
  );
}
