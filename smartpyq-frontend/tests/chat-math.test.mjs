import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { buildSync } from 'esbuild';
import React from 'react';
import { renderToPipeableStream } from 'react-dom/server';
import { Writable } from 'node:stream';

const dir = mkdtempSync(join(process.cwd(), '.test-chat-'));
try {
  const outfile = join(dir, 'chat.cjs');
  buildSync({
    stdin: { contents: readFileSync('src/components/chat/ChatMarkdown.jsx', 'utf8').replace("import 'katex/dist/katex.min.css';", ''), loader: 'jsx', resolveDir: join(process.cwd(),'src/components/chat') }, outfile,
    bundle: true, platform: 'node', format: 'cjs', jsx: 'automatic',
    external: ['react'], loader: { '.css': 'empty' },
  });
  const ChatMarkdown = createRequire(import.meta.url)(outfile).default;
  const render = content => new Promise((resolve, reject) => {
    let html='';
    const stream = renderToPipeableStream(React.createElement(ChatMarkdown, { content }), {
      onAllReady() {
        stream.pipe(new Writable({write(chunk,enc,done){html+=chunk.toString();done();},final(done){resolve(html);done();}}));
      },
      onError: reject,
    });
  });
  const expressions = [
    String.raw`Fraction: \(\frac{1}{2}\)`,
    String.raw`$$\int_0^1 x^2\,dx=\frac13$$`,
    String.raw`\[
\begin{bmatrix}1&2\\3&4\end{bmatrix}
\]`,
    String.raw`**Final answer: \(x=2\)**`,
    '$x^2$',
  ];
  for (const expression of expressions) assert.match(await render(expression), /class="katex"/);
  assert.doesNotMatch(await render('Unfinished $$x^'), /class="katex"/);
  assert.match(await render('| orphan | row |'), /orphan/);
  assert.match(await render('~~~not a fence'), /not a fence/);
  assert.doesNotMatch(await render('`$x$`'), /class="katex"/);
  assert.doesNotMatch(await render(String.raw`\(\href{javascript:alert(1)}{x}\)`), /href="javascript:/);
  console.log('Math rendering: 10 cases passed');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
