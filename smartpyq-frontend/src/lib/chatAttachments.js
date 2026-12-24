export const CHAT_FILE_LIMIT = 6;
export const CHAT_FILE_BYTES = 5 * 1024 * 1024;
export const CHAT_TOTAL_BYTES = 10 * 1024 * 1024;
export const CHAT_FILE_ACCEPT = '.pdf,.jpg,.jpeg,.png,.webp,.txt,.md,.csv';
const supported = new Set(CHAT_FILE_ACCEPT.split(','));
export const fileKey = file => `${file.name}:${file.size}:${file.lastModified}`;
export const isChatImage = file => /\.(?:jpe?g|png|webp)$/i.test(file.name);

export function mergeChatAttachments(existing, incoming) {
  const files = [...existing];
  let total = files.reduce((sum, file) => sum + file.size, 0);
  const errors = new Set();
  for (const file of incoming) {
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
    if (!supported.has(ext)) { errors.add('Choose PDF, JPG, PNG, WEBP, TXT, MD or CSV files.'); continue; }
    if (!file.size) { errors.add('Empty files cannot be attached.'); continue; }
    if (file.size > CHAT_FILE_BYTES) { errors.add('Each file must be 5 MB or smaller.'); continue; }
    if (files.some(f => fileKey(f) === fileKey(file))) continue;
    if (files.length >= CHAT_FILE_LIMIT) { errors.add('You can attach up to six files.'); continue; }
    if (total + file.size > CHAT_TOTAL_BYTES) { errors.add('Attachments must total 10 MB or less.'); continue; }
    files.push(file);
    total += file.size;
  }
  return { files, error: [...errors].join(' ') };
}
export function attachmentSize(bytes) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
export function isAttachmentPdfExport(text) {
  return /\b(?:as (?:a )?pdf|in pdf format|(?:download|export|save|convert|generate|create|make)\b.{0,40}\bpdf\b)\b/i.test(text);
}
