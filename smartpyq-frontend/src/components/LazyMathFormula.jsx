import { lazy, Suspense } from 'react';

// No KaTeX on the welcome page or in plain-text replies. Preserve raw
// text if the optional renderer is loading or cannot be downloaded.
const RawFormula = ({ raw, source }) => <span className="whitespace-pre-wrap">{raw ?? source}</span>;
const Formula = lazy(() => import('./MathFormula').catch(() => ({ default: RawFormula })));

export default function LazyMathFormula(props) {
  return <Suspense fallback={<RawFormula {...props} />}><Formula {...props} /></Suspense>;
}
