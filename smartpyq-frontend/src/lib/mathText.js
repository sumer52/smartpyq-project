// Split question text into plain and maths segments.
//
// Extracted PYQ text often carries bare LaTeX without $...$ delimiters
// (e.g. "Evaluate \frac{1}{2} + \sqrt{x}"), which used to render as raw
// backslash text on Search and paper pages. Delimited maths ($$, $, \(..\),
// \[..\]) and bare LaTeX commands/scripts are recognised; everything else
// stays plain text. Pure and unit-tested (tests/math-text.test.mjs).

const COMMANDS = [
  'frac', 'dfrac', 'tfrac', 'sqrt', 'int', 'iint', 'oint', 'sum', 'prod',
  'lim', 'infty', 'partial', 'nabla', 'alpha', 'beta', 'gamma', 'delta',
  'epsilon', 'theta', 'lambda', 'mu', 'pi', 'sigma', 'phi', 'omega',
  'leq', 'geq', 'neq', 'approx', 'equiv', 'times', 'cdot', 'div', 'pm',
  'mp', 'rightarrow', 'leftarrow', 'Rightarrow', 'Leftrightarrow', 'to',
  'in', 'notin', 'subset', 'cup', 'cap', 'emptyset', 'forall', 'exists',
  'log', 'ln', 'sin', 'cos', 'tan', 'sec', 'cosec', 'cot', 'exp', 'min',
  'max', 'det', 'text', 'mathrm', 'mathbf', 'mathit', 'vec', 'hat', 'bar',
  'overline', 'underline', 'left', 'right', 'begin', 'end', 'binom',
  'angle', 'triangle', 'perp', 'parallel', 'degree', 'prime',
];

// One bare LaTeX unit: \command with optional [..]/{..} groups and
// ^script/_script suffixes, or a plain base with a ^/_ script (x^2, a_n).
const BARE = new RegExp(
  String.raw`\\(?:${COMMANDS.join('|')})\b(?:\s*\[[^\]\n]*\]|\s*\{[^{}\n]*(?:\{[^{}\n]*\}[^{}\n]*)*\})*(?:\s*[\^_]\s*(?:\{[^{}\n]*\}|[A-Za-z0-9+\-]))*` +
  String.raw`|[A-Za-z0-9)\]]\s*[\^_]\s*(?:\{[^{}\n]+\}|-?[A-Za-z0-9]+)`,
  'g',
);
const DELIMITED = /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([^\n]+?\\\)|\$(?!\s|\$)[^$\n]+?\$/g;
const ENV = /\\begin\{[a-zA-Z*]+\}[\s\S]*?\\end\{[a-zA-Z*]+\}/g;

function pushPlain(out, text) {
  if (!text) return;
  // Bare commands inside a plain stretch.
  let last = 0;
  for (const match of text.matchAll(BARE)) {
    if (match.index > last) out.push({ type: 'text', value: text.slice(last, match.index) });
    out.push({ type: 'math', value: match[0].trim(), display: false });
    last = match.index + match[0].length;
  }
  if (last < text.length) out.push({ type: 'text', value: text.slice(last) });
}

export function tokenizeMath(input) {
  const text = String(input ?? '');
  const out = [];
  // Environments first, then delimited, then bare.
  const spans = [];
  for (const match of text.matchAll(ENV)) spans.push({ start: match.index, end: match.index + match[0].length, value: match[0], display: true });
  for (const match of text.matchAll(DELIMITED)) {
    const start = match.index; const end = start + match[0].length;
    if (spans.some((s) => start >= s.start && end <= s.end)) continue;
    const raw = match[0];
    const display = raw.startsWith('$$') || raw.startsWith('\\[');
    const inner = raw.startsWith('$$') || raw.startsWith('\\[') || raw.startsWith('\\(') ? raw.slice(2, -2) : raw.slice(1, -1);
    spans.push({ start, end, value: inner.trim() || raw, display, delimited: true });
  }
  spans.sort((a, b) => a.start - b.start);
  let last = 0;
  for (const span of spans) {
    if (span.start < last) continue;
    pushPlain(out, text.slice(last, span.start));
    out.push({ type: 'math', value: span.value, display: span.display });
    last = span.end;
  }
  pushPlain(out, text.slice(last));
  return out.filter((s) => s.value !== '');
}

export const hasMath = (input) => tokenizeMath(input).some((s) => s.type === 'math');
