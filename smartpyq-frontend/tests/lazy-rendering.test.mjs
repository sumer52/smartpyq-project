import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=p=>readFileSync(new URL('../src/'+p,import.meta.url),'utf8');
test('math renderer is optional, raw fallback remains available and KaTeX stays bounded and untrusted',()=>{
 for(const file of ['components/MathText.jsx','components/chat/ChatMarkdown.jsx']) {
  assert.doesNotMatch(source(file),/import katex|katex\.min\.css/);
  assert.match(source(file),/LazyMathFormula/);
 }
 assert.match(source('components/LazyMathFormula.jsx'),/lazy\(\(\) => import\('\.\/MathFormula'\)/);
 assert.match(source('components/LazyMathFormula.jsx'),/fallback={<RawFormula/);
 assert.match(source('components/MathFormula.jsx'),/trust: false/);
 assert.match(source('components/MathFormula.jsx'),/maxExpand: 200, maxSize: 20/);
});
test('library route no longer downloads animation and dialog runtime before paper selection',()=>{
 assert.match(source('App.jsx'),/const PYQPage = lazyWithRetry/);
 assert.doesNotMatch(source('components/PYQNavigator.jsx'),/framer-motion|MagneticButton|SpotlightCard|import \{ Dialog/);
 assert.match(source('components/PYQNavigator.jsx'),/previewPaper && <Suspense/);
 assert.match(source('components/PaperPreviewDialog.jsx'),/DialogContent/);
});
