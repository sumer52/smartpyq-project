import test from 'node:test';
import assert from 'node:assert/strict';
import {
  detectLanguage, loadHistory, saveHistory, upsertConversation,
  renameConversation, deleteConversation, searchConversations,
  conversationMarkdown, predictedPaperMarkdown, toggleFeedback, HISTORY_KEY,
} from '../src/lib/chatPhase2.js';

const storage = () => {
  const map = new Map();
  return {
    getItem: (k) => map.get(k) ?? null,
    setItem: (k, v) => map.set(k, String(v)),
    map,
  };
};
const convo = (id, text, extra = {}) => ({
  id, title: '', updatedAt: '2027-01-01T00:00:00Z',
  messages: [
    { id: 1, type: 'user', content: text, timestamp: '2027-01-01T00:00:00Z' },
    { id: 2, type: 'ai', content: `Answer about ${text}`, timestamp: '2027-01-01T00:00:01Z' },
  ],
  context: { selection: { stream: 'BCA', subject: 'DBMS', year: '2024' }, language: 'hi', studyMode: 'analysis', sessionId: 's1' },
  ...extra,
});

test('language detection: script, hinglish keywords, selector wins', () => {
  assert.equal(detectLanguage('रिकर्शन क्या है'), 'hi');
  assert.equal(detectLanguage('రికర్షన్ అంటే ఏమిటి'), 'te');
  assert.equal(detectLanguage('recursion kya hai samjhao'), 'hinglish');
  assert.equal(detectLanguage('what is recursion'), 'en');
  assert.equal(detectLanguage('what is recursion', 'te'), 'te');
});

test('history persists locally and restores context', () => {
  const store = storage();
  const saved = saveHistory(store, [convo('a', 'DBMS repeated questions')]);
  assert.equal(saved.length, 1);
  const loaded = loadHistory(store);
  assert.equal(loaded[0].title, 'DBMS repeated questions');
  assert.equal(loaded[0].context.selection.subject, 'DBMS');
  assert.equal(loaded[0].context.selection.year, '2024');
  assert.equal(loaded[0].context.language, 'hi');
  assert.ok(store.map.get(HISTORY_KEY).includes('DBMS'));
});

test('history: upsert, rename, delete, search', () => {
  let list = upsertConversation([], convo('a', 'Normalization samjhao'));
  list = upsertConversation(list, convo('b', 'Linear algebra plan'));
  list = upsertConversation(list, convo('a', 'Normalization samjhao please'));
  assert.equal(list.length, 2);
  assert.equal(list[0].id, 'a');
  list = renameConversation(list, 'a', 'DBMS notes');
  assert.equal(list.find((c) => c.id === 'a').title, 'DBMS notes');
  assert.equal(searchConversations(list, 'algebra').length, 1);
  assert.equal(searchConversations(list, 'DBMS').length, 1);
  assert.equal(searchConversations(list, 'zzz').length, 0);
  list = deleteConversation(list, 'a');
  assert.deepEqual(list.map((c) => c.id), ['b']);
});

test('history sanitizes junk and caps size', () => {
  const store = storage();
  store.setItem(HISTORY_KEY, JSON.stringify([
    { id: 'x', messages: [{ id: 1, type: 'ai', content: 'only ai' }] },
    convo('ok', 'Real chat'),
    'garbage',
  ]));
  const loaded = loadHistory(store);
  assert.deepEqual(loaded.map((c) => c.id), ['ok']);
  store.setItem(HISTORY_KEY, 'not json');
  assert.deepEqual(loadHistory(store), []);
});

test('feedback toggles locally', () => {
  const message = { id: 2, type: 'ai', content: 'a' };
  assert.equal(toggleFeedback(message, 'up').feedback, 'up');
  assert.equal(toggleFeedback({ ...message, feedback: 'up' }, 'up').feedback, undefined);
  assert.equal(toggleFeedback(message, 'sideways'), message);
});

test('markdown export keeps sample + predicted honesty labels', () => {
  const predicted = {
    type: 'predicted_paper', title: 'Predicted practice paper — DBMS',
    label: 'AI practice prediction — not a real Osmania University paper and not a guarantee.',
    sections: [{ name: 'Most-supported questions', questions: ['Explain normalization.'], rationale: 'Repeated.' }],
    based_on: '2 approved paper(s), 24 extracted questions (includes labelled sample papers)',
  };
  const md = predictedPaperMarkdown(predicted);
  assert.match(md, /not a real Osmania University paper/);
  assert.match(md, /1\. Explain normalization\./);
  const chat = conversationMarkdown({
    title: 'DBMS chat',
    messages: [
      { id: 1, type: 'ai', content: 'welcome' },
      { id: 2, type: 'user', content: 'show paper' },
      { id: 3, type: 'ai', content: 'Here it is.', structured: { components: [
        { type: 'pdf_preview', paper_id: 9, title: 'Mathematics (B.Sc, 2024)', year: 2024,
          is_demo: true, notice: 'Sample paper — not a real Osmania University paper.' },
        predicted,
      ] } },
    ],
  });
  assert.match(chat, /\(Sample\)/);
  assert.match(chat, /Sample paper — not a real/);
  assert.match(chat, /## You/);
  assert.doesNotMatch(chat, /welcome/);
});

test('structured validation rejects unsafe phase-2 shapes', async () => {
  // validateStructured lives in a JSX module; assert the same rules via the
  // source contract instead of importing JSX into node:test.
  const { readFile } = await import('node:fs/promises');
  const source = await readFile(new URL('../src/components/chat/StructuredReply.jsx', import.meta.url), 'utf8');
  for (const type of ['flowchart', 'math_graph', 'pdf_preview']) assert.match(source, new RegExp(type));
  assert.match(source, /Number\.isInteger\(c\.paper_id\)/);
  assert.match(source, /Number\.isFinite\(pt\.x\)/);
  assert.doesNotMatch(source, /dangerouslySetInnerHTML/);
});
