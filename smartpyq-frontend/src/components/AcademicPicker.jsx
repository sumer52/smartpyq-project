import { useEffect, useId, useState } from 'react';
import { groupCourses, levelKey, semesterLabel } from '../lib/academicCatalog';
import { paperCountLabel } from '../lib/demoPaper.js';

// Course -> Stream -> Batch Year -> Semester -> Subject. The stored
// selection keeps the stream entry id (e.g. "b-sc-mscs"); Course is a
// grouping over those entries, so existing saved selections keep working.
export default function AcademicPicker({ streams, resolved, update, id, showCounts = false }) {
  const prefix = useId();
  const groups = groupCourses(streams);
  const [course, setCourse] = useState(resolved.stream?.course || '');
  useEffect(() => {
    if (resolved.stream?.course) setCourse(resolved.stream.course);
  }, [resolved.stream?.course]);
  const courseStreams = groups.find(g => levelKey(g.course) === levelKey(course))?.streams || [];

  const option = (choice, key) => {
    const empty = showCounts && !choice.paper_count;
    const name = !choice.name?.trim() || choice.name.trim().toLowerCase() === 'unspecified'
      ? 'Specialization not recorded'
      : key === 'semester' ? semesterLabel(choice.name)
      : key === 'stream' ? (choice.streamLabel || choice.name)
      : choice.name;
    return <option key={choice.id} value={choice.id} disabled={empty}>{name}{showCounts ? empty ? ' (coming soon)' : ` (${paperCountLabel(choice)})` : ''}</option>;
  };
  const fields = [
    ['stream', 'Stream', courseStreams, course ? 'Select stream' : 'Select course first'],
    ['specialization', 'Batch Year', resolved.stream?.specializations || [], 'Select batch year'],
    ['semester', 'Semester', resolved.specialization?.semesters || [], 'Select semester'],
    ['subject', 'Subject', resolved.semester?.subjects || [], 'All subjects'],
  ];
  return <div className="academic-fields" id={id}>
    <label htmlFor={prefix + 'course'}>
      <span>Course</span>
      <select id={prefix + 'course'} data-academic-field="course" value={course} onChange={event => {
        setCourse(event.target.value);
        if (resolved.stream && levelKey(resolved.stream.course) !== levelKey(event.target.value)) update({ stream: '' });
      }}>
        <option value="">Select course</option>
        {groups.map(group => <option key={group.course} value={group.course}>{group.course}</option>)}
      </select>
    </label>
    {fields.map(([key, label, choices, placeholder]) => <label key={key} htmlFor={prefix + key}>
      <span>{label}</span>
      <select id={prefix + key} data-academic-field={key} disabled={!choices.length} value={resolved[key]?.id || ''} onChange={event => update({ [key]: event.target.value })}>
        <option value="">{placeholder}</option>
        {choices.map(choice => option(choice, key))}
      </select>
    </label>)}
  </div>;
}
