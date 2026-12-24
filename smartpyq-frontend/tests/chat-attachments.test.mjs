import test from 'node:test';
import assert from 'node:assert/strict';
import { mergeChatAttachments, isAttachmentPdfExport, CHAT_FILE_BYTES } from '../src/lib/chatAttachments.js';
const fake = (name, size = 100) => ({ name, size, lastModified: 1 });

test('up to six mixed files, no duplicates', () => {
  const all = ['photo.png','paper.pdf','notes.txt','stats.csv','diagram.webp','page.jpg','extra.pdf'].map(n => fake(n));
  const result = mergeChatAttachments([], all);
  assert.equal(result.files.length, 6);
  assert.match(result.error, /six/);
  assert.equal(mergeChatAttachments(result.files, [all[0]]).files.length, 6);
});

test('type, empty, individual and total limits', () => {
  assert.match(mergeChatAttachments([], [fake('program.exe')]).error, /Choose PDF/);
  assert.match(mergeChatAttachments([], [fake('empty.txt', 0)]).error, /Empty/);
  assert.match(mergeChatAttachments([], [fake('big.pdf', CHAT_FILE_BYTES + 1)]).error, /5 MB/);
  const result = mergeChatAttachments([], [fake('a.pdf', CHAT_FILE_BYTES), fake('b.pdf', CHAT_FILE_BYTES), fake('c.pdf', 1)]);
  assert.equal(result.files.length, 2);
  assert.match(result.error, /10 MB/);
});
test('reading a PDF does not automatically export it', () => {
  assert.equal(isAttachmentPdfExport('Provide answers to this PDF'), false);
  assert.equal(isAttachmentPdfExport('Download the answer as a PDF'), true);
});
