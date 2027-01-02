import React, { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

// Lightweight Markdown and KaTeX renderer for chat answers.
// Supports: headings, bold/italic/inline code, fenced code blocks with a
// copy button, unordered/ordered lists, tables, and links. Everything is
// rendered through React elements, except KaTeX's own generated markup.
// KaTeX runs with trust disabled and bounded expansion; raw answers never become HTML.

function MathFormula({ source, display = false, raw }) {
  const rendered = useMemo(() => {
    try {
      return katex.renderToString(source.trim(), {
        displayMode: display, throwOnError: true, trust: false,
        maxExpand: 200, maxSize: 20, output: 'htmlAndMathml',
      });
    } catch {
      return null; // Preserve malformed or partially streamed input.
    }
  }, [source, display]);
  return rendered
    ? <span className={display ? 'block max-w-full overflow-x-auto py-1' : 'inline-block max-w-full'} dangerouslySetInnerHTML={{ __html: rendered }} />
    : <span className="whitespace-pre-wrap">{raw}</span>;
}

function InlineText({ text }) {
  const nodes = useMemo(() => {
    const parts = [];
    // Order matters: inline code first (protects its content from further parsing).
    const regex = /(`[^`\n]+`)|(\$\$[\s\S]+?\$\$)|(\\\[[\s\S]+?\\\])|(\\\([^\n]+?\\\))|(\$(?!\s|\$)[^$\n]+?\$)|(\*\*[^*\n]+\*\*)|(\*[^*\n]+\*)|(\[[^\]\n]+\]\((?:https?:\/\/|\/)[^\s)]+\))/g;
    let lastIndex = 0;
    let match;
    let key = 0;
    while ((match = regex.exec(text)) !== null) {
      if (match.index > lastIndex) parts.push(text.slice(lastIndex, match.index));
      const token = match[0];
      if (token.startsWith('`')) {
        parts.push(<code key={key++} className="px-1.5 py-0.5 rounded bg-[#FFF6E8] text-brand-200 text-[0.85em] font-mono">{token.slice(1, -1)}</code>);
      } else if (token.startsWith('$$') || token.startsWith('\\[')) {
        parts.push(<MathFormula key={key++} source={token.slice(2, -2)} display raw={token} />);
      } else if (token.startsWith('\\(')) {
        parts.push(<MathFormula key={key++} source={token.slice(2, -2)} raw={token} />);
      } else if (token.startsWith('$')) {
        parts.push(<MathFormula key={key++} source={token.slice(1, -1)} raw={token} />);
      } else if (token.startsWith('**')) {
        parts.push(<strong key={key++} className="font-semibold text-[#1E2A44]"><InlineText text={token.slice(2, -2)} /></strong>);
      } else if (token.startsWith('*')) {
        parts.push(<em key={key++} className="italic"><InlineText text={token.slice(1, -1)} /></em>);
      } else {
        const label = token.slice(1, token.indexOf(']'));
        const href = token.slice(token.indexOf('(') + 1, -1);
        parts.push(<a key={key++} href={href} target="_blank" rel="noopener noreferrer" className="text-brand-300 underline underline-offset-2 hover:text-brand-200">{label}</a>);
      }
      lastIndex = match.index + token.length;
    }
    if (lastIndex < text.length) parts.push(text.slice(lastIndex));
    return parts;
  }, [text]);
  return <>{nodes}</>;
}

function CodeBlock({ code, lang }) {
  const [copied, setCopied] = React.useState(false);
  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard unavailable */ }
  };
  return (
    <div className="my-2 rounded-lg border border-[#F0DFC4] overflow-hidden bg-black/40">
      <div className="flex items-center justify-between px-3 py-1.5 bg-[#FFF6E8] border-b border-[#F0DFC4]">
        <span className="text-[11px] uppercase tracking-wider text-gray-400">{lang || 'code'}</span>
        <button
          type="button"
          onClick={onCopy}
          className="min-h-8 rounded-md px-2 py-1 text-xs text-gray-300 hover:bg-[#FFEDD5] hover:text-[#9A3412] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-300"
          aria-label="Copy code"
        >
          {copied ? 'Copied!' : 'Copy'}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-xs leading-relaxed"><code className="font-mono text-brand-100 whitespace-pre">{code}</code></pre>
    </div>
  );
}

export default function ChatMarkdown({ content }) {
  const blocks = useMemo(() => {
    const out = [];
    const lines = String(content || '').split('\n');
    let i = 0;
    let key = 0;
    while (i < lines.length) {
      const line = lines[i];
      // Fenced code block
      const fence = line.match(/^```(\w*)\s*$/);
      if (fence) {
        const lang = fence[1] || '';
        const codeLines = [];
        i += 1;
        while (i < lines.length && !/^```\s*$/.test(lines[i])) {
          codeLines.push(lines[i]);
          i += 1;
        }
        i += 1; // skip closing fence
        out.push(<CodeBlock key={key++} code={codeLines.join('\n')} lang={lang} />);
        continue;
      }
      // Standalone display math may span multiple lines (matrices, align, cases).
      const trimmed = line.trim();
      const opener = trimmed.startsWith('$$') ? '$$' : trimmed.startsWith('\\[') ? '\\[' : null;
      if (opener) {
        const closer = opener === '$$' ? '$$' : '\\]';
        let end = i;
        let body = line.trimStart().slice(opener.length);
        while (!body.includes(closer) && end + 1 < lines.length) {
          end += 1;
          body += '\n' + lines[end];
        }
        const closeAt = body.indexOf(closer);
        if (closeAt !== -1) {
          const raw = opener + body.slice(0, closeAt + closer.length);
          out.push(<MathFormula key={key++} source={body.slice(0, closeAt)} display raw={raw} />);
          const rest = body.slice(closeAt + closer.length).trim();
          if (rest) out.push(<p key={key++}><InlineText text={rest} /></p>);
          i = end + 1;
          continue;
        }
      }
      // Table: header row + separator row
      if (/^\s*\|.*\|\s*$/.test(line) && i + 1 < lines.length && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
        const parseRow = (row) => row.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
        const headers = parseRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) {
          rows.push(parseRow(lines[i]));
          i += 1;
        }
        out.push(
          <div key={key++} className="my-2 overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr>{headers.map((h, hi) => <th key={hi} className="border border-[#F0DFC4] bg-[#FFF6E8] px-2 py-1.5 text-left font-semibold text-[#1E2A44]">{h}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((r, ri) => (
                  <tr key={ri}>{r.map((c, ci) => <td key={ci} className="border border-[#F0DFC4] px-2 py-1.5 text-gray-200"><InlineText text={c} /></td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        continue;
      }
      // Headings
      const heading = line.match(/^(#{1,4})\s+(.*)$/);
      if (heading) {
        const level = heading[1].length;
        const cls = level <= 2 ? 'text-base font-bold text-[#1E2A44]' : 'text-sm font-semibold text-[#1E2A44]';
        out.push(<p key={key++} className={`${cls} mt-3 mb-1 first:mt-0`}><InlineText text={heading[2]} /></p>);
        i += 1;
        continue;
      }
      // Unordered list (collect consecutive items)
      if (/^\s*[-*•]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*•]\s+/, ''));
          i += 1;
        }
        out.push(
          <ul key={key++} className="my-1.5 space-y-1 list-disc list-outside ml-4">
            {items.map((it, ii) => <li key={ii} className="text-sm text-gray-100"><InlineText text={it} /></li>)}
          </ul>
        );
        continue;
      }
      // Ordered list
      if (/^\s*\d+[.)]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*\d+[.)]\s+/, ''));
          i += 1;
        }
        out.push(
          <ol key={key++} className="my-1.5 space-y-1 list-decimal list-outside ml-4">
            {items.map((it, ii) => <li key={ii} className="text-sm text-gray-100"><InlineText text={it} /></li>)}
          </ol>
        );
        continue;
      }
      // Blank line
      if (!line.trim()) {
        i += 1;
        continue;
      }
      // Paragraph (collect until blank line / block start)
      const paraLines = [];
      while (
        i < lines.length && lines[i].trim() &&
        !/^```/.test(lines[i]) && !/^#{1,4}\s/.test(lines[i]) &&
        !/^\s*[-*•]\s+/.test(lines[i]) && !/^\s*\d+[.)]\s+/.test(lines[i]) &&
        !/^\s*\|.*\|\s*$/.test(lines[i]) && !/^\s*(?:\$\$|\\\[)/.test(lines[i])
      ) {
        paraLines.push(lines[i]);
        i += 1;
      }
      if (!paraLines.length) {
        paraLines.push(lines[i]);
        i += 1;
      }
      out.push(<p key={key++} className="text-sm text-gray-100 leading-relaxed whitespace-pre-wrap"><InlineText text={paraLines.join('\n')} /></p>);
    }
    return out;
  }, [content]);

  return <div className="space-y-0.5">{blocks}</div>;
}
