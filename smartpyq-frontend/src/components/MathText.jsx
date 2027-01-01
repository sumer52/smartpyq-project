import React, { useMemo } from 'react';
import LazyMathFormula from './LazyMathFormula';
import { tokenizeMath } from '../lib/mathText';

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
          ? <LazyMathFormula key={i} source={segment.value} display={segment.display} />
          : <Plain key={i} text={segment.value} terms={terms} />
      ))}
    </>
  );
}
