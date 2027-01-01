import { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

// Only KaTeX-generated markup is rendered. Never trust source HTML.
export default function MathFormula({ source, display = false, raw }) {
  const rendered = useMemo(() => {
    try {
      return katex.renderToString(source.trim(), {
        displayMode: display, throwOnError: true, trust: false,
        maxExpand: 200, maxSize: 20, output: 'htmlAndMathml',
      });
    } catch { return null; }
  }, [source, display]);
  return rendered
    ? <span className={display ? 'block max-w-full overflow-x-auto py-1' : 'inline-block max-w-full align-middle'} dangerouslySetInnerHTML={{ __html: rendered }} />
    : <span className="whitespace-pre-wrap">{raw ?? source}</span>;
}
