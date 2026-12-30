const keys = ['stream', 'spec', 'sem', 'subject', 'year'];
export const emptySelection = () => Object.fromEntries(keys.map(k => [k, '']));
export const positive = nodes => (Array.isArray(nodes) ? nodes : []).filter(n => n?.name && Number(n.paper_count) > 0);
export function academicOptions(streams, selection) {
  const courses = positive(streams);
  const specs = positive(courses.find(n => n.name === selection.stream)?.specializations);
  const semesters = positive(specs.find(n => n.name === selection.spec)?.semesters);
  const subjects = positive(semesters.find(n => n.name === selection.sem)?.subjects);
  return { courses, specs, semesters, subjects };
}
export function changeSelection(selection, key, value) {
  return { ...selection, [key]: String(value), ...Object.fromEntries(keys.slice(keys.indexOf(key)+1).map(k=>[k,''])) };
}
export function validateSelection(streams, selection) {
  let valid = emptySelection();
  for (const [key, list] of [['stream','courses'],['spec','specs'],['sem','semesters'],['subject','subjects']]) {
    const item = academicOptions(streams, valid)[list].find(n => n.name === selection?.[key]);
    if (!item) return valid;
    valid[key] = item.name;
  }
  const year = String(selection?.year || '');
  if (/^20\d{2}$/.test(year)) valid.year = year; // validated by the real year endpoint before use
  return valid;
}
export function academicQuery(selection) {
  const params = new URLSearchParams();
  for (const [key, field] of [['stream','stream'],['spec','specialization'],['sem','semester'],['subject','subject'],['year','year']])
    if (selection[key]) params.set(field, selection[key]);
  return params.toString();
}
export const contextPrompt = (prompt, selection) => {
  const scope = [selection.stream,selection.spec,selection.sem,selection.subject,selection.year].filter(Boolean).join(' / ');
  return scope ? `${prompt}\nAcademic context: ${scope}` : prompt;
};
export const validYears = rows => (Array.isArray(rows) ? rows : []).filter(row => /^20\d{2}$/.test(String(row.year)) && row.paper_count > 0).sort((a,b)=>Number(b.year)-Number(a.year));
