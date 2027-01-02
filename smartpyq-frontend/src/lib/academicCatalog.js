import { getStreams } from '../data/pyqData.js';
import { isDemoPaper } from './demoPaper.js';

export const levelKey = value => {
  const key = String(value ?? '').toLowerCase().replace(/[^a-z0-9]/g, '');
  return key.replace(/^semester(\d+)$/, 'sem$1');
};
const clean = value => String(value ?? '').trim() || 'Unspecified';
const count = value => Number.isFinite(Number(value)) && Number(value) >= 0 ? Number(value) : 0;
const text = value => String(value ?? '').trim();
const matching = (list, value) => list.find(item => levelKey(item.id) === levelKey(value) || levelKey(clean(item.name)) === levelKey(value) || levelKey(item.apiName) === levelKey(value));
const children = (item, key) => Array.isArray(item?.[key]) ? item[key] : [];
export const semesterLabel = value => {
  const key = levelKey(value);
  return /^sem\d+$/.test(key) ? 'Semester ' + key.slice(3) : clean(value);
};
const staticStreams = () => Object.values(getStreams()).map(stream => ({
  id: stream.id, name: stream.displayName, apiName: stream.displayName, paper_count: 0, real_paper_count: 0, demo_paper_count: 0,
  specializations: Object.values(stream.specializations || {}).map(spec => ({
    id: spec.id, name: spec.displayName, apiName: spec.displayName, paper_count: 0, real_paper_count: 0, demo_paper_count: 0,
    semesters: Object.entries(spec.semesters || {}).map(([name, subjects]) => ({
      id: name, name, apiName: name, paper_count: 0, real_paper_count: 0, demo_paper_count: 0,
      subjects: subjects.map(name => ({ id: name, name, apiName: name, paper_count: 0, real_paper_count: 0, demo_paper_count: 0 })),
    })),
  })),
}));
const levels = ['specializations', 'semesters', 'subjects'];
function mergeLevel(staticRows, liveRows, depth = 0) {
  const child = levels[depth];
  const merge = (base, live) => {
    const name = base?.name || clean(live?.name);
    const item = { id: base?.id || name, name, apiName: live ? clean(live.name) : base?.apiName || name, paper_count: count(live?.paper_count),
      real_paper_count: live?.real_paper_count == null ? null : count(live.real_paper_count),
      demo_paper_count: live?.demo_paper_count == null ? null : count(live.demo_paper_count) };
    if (child) {
      item[child] = mergeLevel(children(base, child), children(live, child), depth + 1);
      if (live?.paper_count == null) item.paper_count = item[child].reduce((sum, entry) => sum + entry.paper_count, 0);
      // Derive the split from children only when every child knows it;
      // otherwise leave null so labels fall back to the plain total
      // instead of inventing a real/demo breakdown.
      for (const key of ['real_paper_count', 'demo_paper_count']) {
        if (item[key] == null && item[child].length && item[child].every(entry => entry[key] != null)) {
          item[key] = item[child].reduce((sum, entry) => sum + entry[key], 0);
        }
      }
    }
    return item;
  };
  const rows = staticRows.map(row => merge(row, matching(liveRows, row.name)));
  liveRows.forEach(row => { if (!matching(rows, clean(row.name))) rows.push(merge(null, row)); });
  return rows;
}
const BROAD_LEGACY = new Set(['bsc', 'bcom']);
export function mergeAcademicCatalog(raw) {
  const rows = mergeLevel(staticStreams(), Array.isArray(raw?.streams) ? raw.streams : []);
  const hasDetailed = (prefix) => rows.some(r => levelKey(r.name).startsWith(prefix) && !BROAD_LEGACY.has(levelKey(r.name)));
  // Broad B.Sc/B.Com rows hold papers filed without a detailed course.
  // Keep them resolvable by direct URL / cross-link, but never as duplicate
  // course cards beside the detailed catalog groups, and never merge their
  // counts into a detailed course (equivalence is not verified).
  return rows.map(r => BROAD_LEGACY.has(levelKey(r.name)) && hasDetailed(levelKey(r.name))
    ? { ...r, legacyBroad: true, displayName: `${r.name} — course not recorded` } : r);
}
export const visibleCourseStreams = (streams) => (streams || []).filter(s => !s.legacyBroad);
export function validateCatalog(raw) {
  if (!raw || raw.error || !Array.isArray(raw.streams)) throw new Error('Paper catalogue unavailable');
  return raw;
}
export function resolveAcademic(streams, value) {
  const stream = matching(streams, value.stream);
  const specialization = matching(children(stream, 'specializations'), value.specialization);
  const semester = matching(children(specialization, 'semesters'), value.semester);
  const subject = matching(children(semester, 'subjects'), value.subject);
  return { stream, specialization, semester, subject };
}
export function academicScope(resolved) {
  return Object.fromEntries(['stream', 'specialization', 'semester', 'subject'].filter(key => resolved[key]).map(key => [key, resolved[key].apiName]));
}
export function academicLink(resolved) {
  const params = new URLSearchParams(academicScope(resolved));
  return '/pyq' + (params.size ? '?' + params : '');
}
export function academicLabel(resolved) {
  return [resolved.stream?.name, resolved.specialization?.name, resolved.semester && semesterLabel(resolved.semester.name), resolved.subject?.name].filter(Boolean).join(' · ');
}
export function scopedStudyPrompt(mode, resolved) {
  const program = [resolved.stream?.name, resolved.specialization?.name, resolved.semester && semesterLabel(resolved.semester.name)].filter(Boolean).join(' ');
  const subject = resolved.subject?.name || '';
  const action = { plan: 'Plan my exam', analysis: 'Analyze PYQs', search: 'Find papers' }[mode];
  if (!action) return '';
  if (!program) return mode === 'plan' ? action : '';
  return [action + ' for', program, subject || (mode === 'plan' ? 'all subjects' : '')].filter(Boolean).join(' ');
}
export function matchesPaperScope(paper, filters) {
  return ['stream', 'specialization', 'semester', 'subject', 'year'].every(key =>
    !text(filters[key]) || levelKey(clean(paper[key])) === levelKey(clean(filters[key])));
}
export async function listScopedPapers(api, filters, { limit = Infinity, signal } = {}) {
  const accepted = [];
  const seen = new Set();
  const params = Object.fromEntries(Object.entries(filters).filter(([,value]) => text(value)));
  for (let page = 1; ; page += 1) {
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError');
    const data = await api.getPapers({ ...params, page, per_page: 100, paper_status: 'approved' }, { signal });
    if (!Array.isArray(data?.papers)) throw new Error('Paper list unavailable');
    for (const paper of data.papers) {
      if (paper?.id == null || seen.has(String(paper.id))) continue;
      seen.add(String(paper.id));
      if ((!paper.status || paper.status === 'approved') && matchesPaperScope(paper, params)) accepted.push(paper);
      if (accepted.length >= limit) return accepted;
    }
    const pages = Number(data.total_pages);
    const total = Number(data.total);
    if (!data.papers.length || (Number.isFinite(pages) ? page >= pages : Number.isFinite(total) ? page * 100 >= total : data.papers.length < 100)) return accepted;
  }
}
export const yearCountsFor = papers => papers.reduce((counts, paper) => {
  const year = Number(paper.year);
  if (Number.isInteger(year) && year > 1900) {
    const entry = counts[year] || (counts[year] = { total: 0, real: 0, demo: 0 });
    entry.total += 1;
    if (isDemoPaper(paper)) entry.demo += 1;
    else entry.real += 1;
  }
  return counts;
}, {});

const CATALOG_KEY = 'smartpyq.academic-catalog.v1';
export function cachedAcademicCatalog() {
  try {
    const cached = JSON.parse(localStorage.getItem(CATALOG_KEY) || 'null');
    if (cached && Date.now() - cached.savedAt < 6 * 60 * 60 * 1000) return validateCatalog(cached.raw);
  } catch { /* no valid cache */ }
  return null;
}
export function rememberAcademicCatalog(raw) {
  try { localStorage.setItem(CATALOG_KEY, JSON.stringify({ raw: validateCatalog(raw), savedAt: Date.now() })); } catch { /* optional cache */ }
}
