// Phase 2 AI chat helpers: local conversation history, language detection,
// feedback and Markdown export. History lives only in this browser
// (localStorage) — the backend chat endpoints stay stateless and no
// conversation is uploaded or stored server-side.
export const HISTORY_KEY = 'smartpyq.ai-history.v1';
export const LANGUAGE_KEY = 'smartpyq.ai-language.v1';
export const MAX_CONVERSATIONS = 50;
export const MAX_MESSAGES = 200;
export const LANGUAGES = [
  { id: 'auto', label: 'Auto' },
  { id: 'en', label: 'English' },
  { id: 'hi', label: 'हिन्दी' },
  { id: 'hinglish', label: 'Hinglish' },
  { id: 'te', label: 'తెలుగు' },
];

const HINGLISH = /\b(kya|kaise|kyun|kyu|hai|hain|nahi|nahin|batao|samjhao|samjha|chahiye|mujhe|mera|meri|padhai|pariksha|mein|karo|karna|hoga|wala|wali|kitna|kitne|kab|kaun|aur|bhi|toh|matlab)\b/i;

export function detectLanguage(text, selected = 'auto') {
  if (['en', 'hi', 'hinglish', 'te'].includes(selected)) return selected;
  const sample = String(text || '');
  if (/[\u0C00-\u0C7F]/.test(sample)) return 'te';
  if (/[\u0900-\u097F]/.test(sample)) return 'hi';
  if (HINGLISH.test(sample)) return 'hinglish';
  return 'en';
}

export const LANGUAGE_INSTRUCTION = {
  en: '',
  hi: 'Reply in Hindi (Devanagari script), keeping technical terms and paper titles as they are.',
  hinglish: 'Reply in Hinglish (Hindi in Roman script, simple words), keeping technical terms and paper titles as they are.',
  te: 'Reply in Telugu, keeping technical terms and paper titles as they are.',
};

const cleanText = (value, max) => String(value ?? '').slice(0, max);

// Only plain, renderable message data is persisted: no File objects, no
// functions, bounded sizes so localStorage cannot grow without limit.
export function sanitizeMessage(message) {
  if (!message || !['user', 'ai'].includes(message.type)) return null;
  const content = cleanText(message.content, 30000);
  if (!content && !message.structured) return null;
  const clean = {
    id: message.id,
    type: message.type,
    content,
    timestamp: cleanText(message.timestamp, 40) || new Date().toISOString(),
  };
  if (message.isError) clean.isError = true;
  if (message.feedback === 'up' || message.feedback === 'down') clean.feedback = message.feedback;
  if (Array.isArray(message.attachmentNames)) {
    clean.attachmentNames = message.attachmentNames.slice(0, 6).map((n) => cleanText(n, 200));
  }
  if (Array.isArray(message.suggestions)) {
    clean.suggestions = message.suggestions.slice(0, 6).map((s) => cleanText(s, 300));
  }
  if (message.structured && Array.isArray(message.structured.components)) {
    try {
      const raw = JSON.stringify(message.structured);
      if (raw.length <= 60000) clean.structured = JSON.parse(raw);
    } catch { /* structured payload is optional decoration */ }
  }
  return clean;
}

export function sanitizeContext(context) {
  const c = context && typeof context === 'object' ? context : {};
  const selection = c.selection && typeof c.selection === 'object' ? c.selection : {};
  return {
    selection: {
      stream: cleanText(selection.stream, 120),
      specialization: cleanText(selection.specialization, 120),
      semester: cleanText(selection.semester, 60),
      subject: cleanText(selection.subject, 200),
      year: cleanText(selection.year, 10),
    },
    language: ['auto', 'en', 'hi', 'hinglish', 'te'].includes(c.language) ? c.language : 'auto',
    studyMode: cleanText(c.studyMode, 30) || 'auto',
    sessionId: cleanText(c.sessionId, 80),
    studyState: c.studyState && typeof c.studyState === 'object' ? c.studyState : null,
  };
}

export function conversationTitle(messages, fallback = 'New chat') {
  const first = (messages || []).find((m) => m.type === 'user' && m.content?.trim());
  if (!first) return fallback;
  const title = first.content.trim().replace(/\s+/g, ' ');
  return title.length > 60 ? `${title.slice(0, 57)}…` : title;
}

export function sanitizeConversation(raw) {
  if (!raw || typeof raw !== 'object' || !raw.id) return null;
  const messages = (Array.isArray(raw.messages) ? raw.messages : [])
    .map(sanitizeMessage).filter(Boolean).slice(-MAX_MESSAGES);
  if (!messages.some((m) => m.type === 'user')) return null;
  return {
    id: cleanText(raw.id, 80),
    title: cleanText(raw.title, 120) || conversationTitle(messages),
    messages,
    context: sanitizeContext(raw.context),
    updatedAt: cleanText(raw.updatedAt, 40) || new Date().toISOString(),
  };
}

export function loadHistory(storage) {
  try {
    const raw = JSON.parse(storage?.getItem(HISTORY_KEY) || '[]');
    if (!Array.isArray(raw)) return [];
    return raw.map(sanitizeConversation).filter(Boolean)
      .sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)))
      .slice(0, MAX_CONVERSATIONS);
  } catch {
    return [];
  }
}

export function saveHistory(storage, conversations) {
  try {
    const clean = (conversations || []).map(sanitizeConversation).filter(Boolean)
      .slice(0, MAX_CONVERSATIONS);
    storage?.setItem(HISTORY_KEY, JSON.stringify(clean));
    return clean;
  } catch {
    return conversations || []; // quota/private mode: keep in-memory state
  }
}

// Insert or replace one conversation, newest first, capped.
export function upsertConversation(conversations, conversation) {
  const clean = sanitizeConversation(conversation);
  if (!clean) return conversations || [];
  const rest = (conversations || []).filter((c) => c.id !== clean.id);
  return [clean, ...rest].slice(0, MAX_CONVERSATIONS);
}

export function renameConversation(conversations, id, title) {
  const name = cleanText(title, 120).trim();
  if (!name) return conversations || [];
  return (conversations || []).map((c) => (c.id === id ? { ...c, title: name } : c));
}

export function deleteConversation(conversations, id) {
  return (conversations || []).filter((c) => c.id !== id);
}

export function searchConversations(conversations, query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return conversations || [];
  return (conversations || []).filter((c) =>
    c.title.toLowerCase().includes(q)
    || c.messages.some((m) => m.content.toLowerCase().includes(q)));
}

export function toggleFeedback(message, value) {
  if (!['up', 'down'].includes(value)) return message;
  return { ...message, feedback: message.feedback === value ? undefined : value };
}

function structuredMarkdown(structured) {
  const lines = [];
  for (const component of structured?.components || []) {
    if (component.type === 'warning' && component.markdown) lines.push(`> ${component.markdown}`);
    if (component.type === 'predicted_paper') lines.push(predictedPaperMarkdown(component));
    if (component.type === 'pdf_preview') {
      lines.push(`- Paper: ${component.title}${component.is_demo ? ' (Sample)' : ''}`
        + `${component.year ? ` · ${component.year}` : ''} — /paper/${component.paper_id}`);
      if (component.is_demo && component.notice) lines.push(`  ${component.notice}`);
    }
    if (component.type === 'table' && component.rows?.length) {
      lines.push(`**${component.title || 'Table'}**`);
      lines.push(`| ${(component.columns || []).join(' | ')} |`);
      lines.push(`| ${(component.columns || []).map(() => '---').join(' | ')} |`);
      for (const row of component.rows) lines.push(`| ${row.join(' | ')} |`);
    }
  }
  return lines.join('\n');
}

export function predictedPaperMarkdown(component) {
  const lines = [`## ${component.title || 'Predicted practice paper'}`];
  // The honesty label always travels with the export.
  lines.push(`> ${component.label || 'AI practice prediction — not a real Osmania University paper and not a guarantee.'}`);
  for (const section of component.sections || []) {
    lines.push('', `### ${section.name}${section.marks ? ` — ${section.marks} marks` : ''}`);
    (section.questions || []).forEach((q, i) => lines.push(`${i + 1}. ${q}`));
    if (section.rationale) lines.push('', section.rationale);
  }
  if (component.based_on) lines.push('', `Based on: ${component.based_on}`);
  return lines.join('\n');
}

export function conversationMarkdown(conversation) {
  const title = conversation?.title || 'SmartPYQ AI chat';
  const lines = [`# ${title}`, '', '_Exported from SmartPYQ AI. Sample papers stay labelled Sample; predicted papers are practice predictions, not real papers._'];
  for (const message of conversation?.messages || []) {
    if (message.id === 1) continue;
    lines.push('', message.type === 'user' ? '## You' : '## SmartPYQ AI', '', message.content || '');
    const extra = structuredMarkdown(message.structured);
    if (extra) lines.push('', extra);
  }
  return lines.join('\n').trim() + '\n';
}

export function downloadTextFile(filename, text) {
  const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
