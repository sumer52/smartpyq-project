// Course -> Stream -> Subject structure for the Osmania UG catalog.
//
// The collected catalog (osmaniaCatalog.js) stores one flat entry per
// course/stream pair ("B.Sc Physical Science", "B.Com Honours", ...) with
// Batch Year as the specialization level. This module adds the missing
// Course -> Stream layer without changing any existing entry, name or route:
//
// - Every existing entry is annotated with its `course` and `streamLabel`.
// - B.Sc combination streams (MSCS, MPC, MSDS, MPCS, MECS, BZC) are derived
//   by filtering the subjects already collected under B.Sc Physical Science /
//   B.Sc Life Science to that combination's subject families, plus the
//   language/skill subjects every B.Sc student takes. No subject is invented:
//   a combination only ever shows subjects that exist in the collected
//   catalog for that Batch Year and semester.
// - Derived streams carry `sourceName` (the catalog entry their papers are
//   filed under) so paper lookup and counts keep pointing at the real
//   papers instead of an empty combination slot.
//
// Streams deliberately NOT added (no subject-level evidence in the collected
// catalog to map them honestly): B.Sc MSCA (no Computer Applications subject
// set distinct from Computer Science in the data), B.Sc BiPC (an Intermediate
// combination, not a degree stream in this catalog), named BA combinations
// such as HEP (BA subjects are collected without combination mapping), BCA
// Data Science / Cloud / Cyber Security specializations (only in the legacy
// demo reference tree, not in the collected catalog), and B.Ed / B.Pharmacy
// sub-streams (collected as single streams; R17/R26 are Batch Years).

export const COURSE_STREAM_META = {
  'b-sc-physical-science': { course: 'B.Sc', streamLabel: 'Physical Science (all subjects)' },
  'b-sc-life-science': { course: 'B.Sc', streamLabel: 'Life Science (all subjects)' },
  'b-com-general': { course: 'B.Com', streamLabel: 'General' },
  'b-com-computer-applications': { course: 'B.Com', streamLabel: 'Computer Applications' },
  'b-com-honours': { course: 'B.Com', streamLabel: 'Honours' },
  'b-com-business-analytics': { course: 'B.Com', streamLabel: 'Business Analytics' },
  ba: { course: 'BA', streamLabel: 'All subjects in catalog' },
  bba: { course: 'BBA', streamLabel: 'General' },
  'bba-business-analytics': { course: 'BBA', streamLabel: 'Business Analytics' },
  bca: { course: 'BCA', streamLabel: 'General' },
  'b-ed': { course: 'B.Ed', streamLabel: 'General' },
  'b-pharmacy': { course: 'B.Pharmacy', streamLabel: 'General' },
};

export const SKIPPED_STREAMS = [
  { stream: 'B.Sc MSCA', reason: 'No Computer Applications subject set distinct from Computer Science in the collected catalog.' },
  { stream: 'B.Sc BiPC', reason: 'Intermediate combination, not a degree stream in the collected catalog.' },
  { stream: 'Named BA combinations (e.g. HEP)', reason: 'BA subjects are collected without combination mapping.' },
  { stream: 'BCA Data Science / Cloud / Cyber Security', reason: 'Only in the legacy demo reference tree, not in the collected catalog.' },
  { stream: 'B.Ed / B.Pharmacy sub-streams', reason: 'Collected as single streams; R17/R26 are Batch Years, not streams.' },
];

// Subject family from the collected subject title. Returns 'common' for the
// language/skill subjects every student in the course takes, or null when a
// title belongs to no known family (kept only in the all-subjects stream).
export function subjectFamily(name) {
  const title = String(name || '').trim();
  if (/^(general english|hindi|telugu|sanskrit|arabic)\b/i.test(title)) return 'common';
  if (/^(environmental science|basic computer skills|communication skills|leadership and management skills|fundamentals of computers)\b/i.test(title)) return 'common';
  if (/^mathematics\b/i.test(title) || /^(logic and sets|theory of equations)\b/i.test(title)) return 'mathematics';
  if (/^statistics\b/i.test(title) || /^statistical\b/i.test(title)) return 'statistics';
  if (/^computer science\b/i.test(title) || /^data structures using\b/i.test(title) || /^php with\b/i.test(title)) return 'computer-science';
  if (/^data science\b/i.test(title) || /^data engineering\b/i.test(title)) return 'data-science';
  if (/^physics\b/i.test(title)) return 'physics';
  if (/^chemistry\b/i.test(title)) return 'chemistry';
  if (/^electronics\b/i.test(title)) return 'electronics';
  if (/^botany\b/i.test(title)) return 'botany';
  if (/^zoology\b/i.test(title)) return 'zoology';
  if (/^microbiology\b/i.test(title)) return 'microbiology';
  if (/^biotechnology\b/i.test(title)) return 'biotechnology';
  if (/^applied nutrition\b/i.test(title) || /^anph\b/i.test(title)) return 'applied-nutrition';
  return null;
}

export const COMBINATION_STREAMS = [
  {
    id: 'b-sc-mscs', code: 'MSCS', sourceId: 'b-sc-physical-science',
    label: 'MSCS — Mathematics, Statistics, Computer Science',
    families: ['mathematics', 'statistics', 'computer-science'],
  },
  {
    id: 'b-sc-mpc', code: 'MPC', sourceId: 'b-sc-physical-science',
    label: 'MPC — Mathematics, Physics, Chemistry',
    families: ['mathematics', 'physics', 'chemistry'],
  },
  {
    id: 'b-sc-msds', code: 'MSDS', sourceId: 'b-sc-physical-science',
    label: 'MSDS — Mathematics, Statistics, Data Science',
    families: ['mathematics', 'statistics', 'data-science'],
  },
  {
    id: 'b-sc-mpcs', code: 'MPCS', sourceId: 'b-sc-physical-science',
    label: 'MPCS — Mathematics, Physics, Computer Science',
    families: ['mathematics', 'physics', 'computer-science'],
  },
  {
    id: 'b-sc-mecs', code: 'MECS', sourceId: 'b-sc-physical-science',
    label: 'MECS — Mathematics, Electronics, Computer Science',
    families: ['mathematics', 'electronics', 'computer-science'],
  },
  {
    id: 'b-sc-bzc', code: 'BZC', sourceId: 'b-sc-life-science',
    label: 'BZC — Botany, Zoology, Chemistry',
    families: ['botany', 'zoology', 'chemistry'],
  },
];

const filterSubjects = (subjects, families) =>
  (subjects || []).filter((subject) => {
    const family = subjectFamily(subject);
    return family === 'common' || families.includes(family);
  });

// Derived combination entries in the same shape as osmaniaCatalog entries:
// specializations = Batch Year, semesters -> subject titles.
export function buildCombinationStreams(osmaniaStreams) {
  const derived = {};
  for (const combo of COMBINATION_STREAMS) {
    const source = osmaniaStreams[combo.sourceId];
    if (!source) continue;
    const specializations = {};
    for (const [batchId, batch] of Object.entries(source.specializations || {})) {
      const semesters = {};
      for (const [semesterId, subjects] of Object.entries(batch.semesters || {})) {
        semesters[semesterId] = filterSubjects(subjects, combo.families);
      }
      specializations[batchId] = { ...batch, semesters };
    }
    derived[combo.id] = {
      id: combo.id,
      name: `B.Sc ${combo.code}`,
      displayName: `B.Sc ${combo.code}`,
      icon: source.icon,
      course: 'B.Sc',
      streamLabel: combo.label,
      combination: combo.code,
      sourceId: combo.sourceId,
      sourceName: source.displayName,
      specializations,
    };
  }
  return derived;
}

// Annotate the collected entries with course/streamLabel; names, ids and
// subject lists are untouched so existing links keep resolving.
export function withCourseStreamMeta(osmaniaStreams) {
  return Object.fromEntries(
    Object.entries(osmaniaStreams).map(([id, entry]) => [
      id,
      { ...entry, ...(COURSE_STREAM_META[id] || { course: entry.displayName, streamLabel: 'General' }) },
    ]),
  );
}
