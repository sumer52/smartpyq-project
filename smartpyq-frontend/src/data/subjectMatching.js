// Whole-title subject matching shared by the syllabus and PYQ indexes.
//
// Catalog titles and collected-data titles describe the same subject with
// small decorations: "(OU)", Batch Year tags, discipline tags such as
// "(Political Science)", subject-area prefixes ("Computer Science - ..."),
// "&" vs "and", Paper-I vs Paper-1, singular vs plural. Matching therefore
// compares WHOLE titles after explicit normalization, plus a short list of
// verified aliases for titles that differ by a typo or word order.
//
// Suffix/substring matching is deliberately NOT used: it showed the
// Chemistry syllabus for "Nutritional Biochemistry" (…biochemistry ends
// with "chemistry"). A subject with no whole-title match stays honestly
// empty instead of borrowing another subject's syllabus or paper topics.

const ROMAN = { i: '1', ii: '2', iii: '3', iv: '4', v: '5', vi: '6', vii: '7', viii: '8', ix: '9', x: '10' };

// Verified same-subject titles that normalization alone cannot equate
// (catalog typo, data typo, word order, truncated data title). Keys and
// values are normalized titles. Add only pairs checked against the actual
// syllabus/paper content — never a guess from a similar name.
const TITLE_ALIASES = {
  // Catalog typo: the AI&ML subject is Feature Engineering.
  'featured engineering': 'feature engineering',
  // Data key lost a space ("Generalinsurance").
  'practice of life and general insurance': 'practice of life and generalinsurance',
  // Data key carries a stray "and".
  'analysis of investment in financial asset': 'analysis of and investment in financial asset',
  // Same BBA subject, words reversed in the collected paper title.
  'data mining and data warehousing': 'data warehouse and data mining',
  // Same subject named with "using" in the catalog, "with" in the data.
  'data science using python': 'data science with python',
  'object oriented programming using cpp': 'object oriented programming with cpp',
  // Collected syllabus title is truncated; its units cover drinking water
  // and soil fertility standards, matching the full catalog title.
  'remedial method for pollution drinking water and soil fertility standard':
    'remedial method for pollution drinking water and soil',
  // History period titles: catalog spells out "From C.700 CE to ...",
  // collected syllabus uses the bare year range.
  'history of india from c 700 ce to 1526 ce': 'history of india 700 ce 1526 ce',
  'history of india from 1526 ce to 1857 ce': 'history of india 1526 ce 1857 ce',
};

const stem = (word) => {
  if (word.length > 4 && word.endsWith('ies')) return `${word.slice(0, -3)}y`;
  if (word.length > 4 && word.endsWith('s') && !/(ss|us|is)$/.test(word)) return word.slice(0, -1);
  return word;
};

// Normalize one whole title for comparison. Applied identically to catalog
// titles and data keys, so every rule here is symmetric and cannot attach a
// different subject: the full normalized title must still be equal.
export const normalizeTitle = (value) => {
  const words = String(value || '')
    .toLowerCase()
    .replace(/&/g, ' and ')
    .replace(/c\+\+/g, ' cpp ')
    .replace(/counselling/g, 'counseling')
    .replace(/organisation/g, 'organization')
    .replace(/behaviour/g, 'behavior')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  return words
    .map((word, i) => {
      // Paper-I / Chemistry V / Applied Statistics-II: roman numerals after
      // the first word are paper numbers; equate them with arabic digits.
      if (i > 0 && ROMAN[word]) return ROMAN[word];
      return stem(word);
    })
    .join(' ');
};

// Trailing parentheticals that are decorations, not part of the subject:
// university/Batch Year tags, discipline tags the catalog appends, elective
// stream tags in collected paper titles, and long exam-header suffixes.
// Distinguishing parentheticals ("(Paper-I)", "(Second Language)",
// "(From Earliest Times to C.700 CE)") are kept.
const DECORATION_PAREN = /^(?:ou|r?\d{4}(?:-\d{2,4})?|20\d\d-\d\d|history|economics|political science|public administration|psychology|data science|ai&ml|fsd|iks|hr|rm|m|f|general electives|elective [ab])$/i;

const stripDecorations = (title) => {
  let cleaned = String(title || '').trim();
  for (;;) {
    const match = /\s*\(([^()]*)\)\s*$/.exec(cleaned);
    if (!match) return cleaned;
    const inside = match[1].trim();
    if (!DECORATION_PAREN.test(inside) && !/semester examination|cbcs/i.test(inside)) return cleaned;
    cleaned = cleaned.slice(0, match.index).trim();
  }
};

// All whole-title forms under which a title may be known: the title itself,
// without decorations, without a subject-area prefix ("Computer Science -
// Programming in C"), either side of a "Subject: subtitle" colon, and each
// alternative of a slash title ("Statistical Methods / Theory of
// Estimation" also answers to the joined "... and ..." form).
export const titleVariants = (title) => {
  if (!title) return [];
  const raw = String(title).trim();
  const cleaned = stripDecorations(raw);
  const forms = [raw, cleaned];

  const dashParts = cleaned.split(/\s+[-–—]\s*|\s*[-–—]\s+/).filter(Boolean);
  if (dashParts.length > 1) {
    forms.push(dashParts.slice(1).join(' - '));
    if (dashParts.length > 2) forms.push(dashParts[dashParts.length - 1]);
  }

  if (cleaned.includes(':')) {
    const [before, ...rest] = cleaned.split(':');
    forms.push(before, rest.join(':'));
    // Enumerated elective keys: "1 A) Cyber Security", "III: B) ...".
    forms.push(rest.join(':').replace(/^\s*(?:\d+\s*)?[A-Za-z]\)\s*/, ''));
    forms.push(cleaned.replace(/^\s*(?:[IVX]+|\d+)\s*[:.)]\s*(?:[A-Za-z]\)\s*)?/i, ''));
  }

  if (cleaned.includes(' / ')) {
    const sides = cleaned.split(' / ').map((s) => s.trim()).filter(Boolean);
    forms.push(...sides, sides.join(' and '));
  }

  const variants = new Set();
  for (const form of forms) {
    const normalized = normalizeTitle(stripDecorations(form));
    if (normalized.length < 4) continue;
    variants.add(normalized);
    if (TITLE_ALIASES[normalized]) variants.add(TITLE_ALIASES[normalized]);
  }
  return [...variants];
};

// Build a lookup over [key, value] entries. Exact whole titles are indexed
// first so a decorated variant of one subject can never shadow another
// subject's exact title; remaining variants fill only unclaimed slots.
export const buildTitleIndex = (entries) => {
  const index = new Map();
  for (const [key, value] of entries) {
    const exact = normalizeTitle(key);
    if (exact.length >= 4 && !index.has(exact)) index.set(exact, value);
  }
  for (const [key, value] of entries) {
    for (const variant of titleVariants(key)) {
      if (!index.has(variant)) index.set(variant, value);
    }
  }
  return index;
};

export const lookupTitle = (index, title) => {
  if (!title) return null;
  const exact = index.get(normalizeTitle(title));
  if (exact) return exact;
  for (const variant of titleVariants(title)) {
    const hit = index.get(variant);
    if (hit) return hit;
  }
  return null;
};
