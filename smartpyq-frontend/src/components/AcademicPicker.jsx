import { useId } from 'react';
import { semesterLabel } from '../lib/academicCatalog';
import { paperCountLabel } from '../lib/demoPaper.js';

export default function AcademicPicker({ streams, resolved, update, id, showCounts = false }) {
  const prefix = useId();
  const fields = [
    ['stream', 'Course', streams, 'Select course'],
    ['specialization', 'Specialization', resolved.stream?.specializations || [], 'Select specialization'],
    ['semester', 'Semester', resolved.specialization?.semesters || [], 'Select semester'],
    ['subject', 'Subject', resolved.semester?.subjects || [], 'All subjects'],
  ];
  return <div className="academic-fields" id={id}>
    {fields.map(([key, label, choices, placeholder]) => <label key={key} htmlFor={prefix + key}>
      <span>{label}</span>
      <select id={prefix + key} data-academic-field={key} disabled={!choices.length} value={resolved[key]?.id || ''} onChange={event => update({ [key]: event.target.value })}>
        <option value="">{placeholder}</option>
        {choices.map(choice => { const empty = showCounts && !choice.paper_count; const name = !choice.name?.trim() || choice.name.trim().toLowerCase() === 'unspecified' ? 'Specialization not recorded' : key === 'semester' ? semesterLabel(choice.name) : choice.name; return <option key={choice.id} value={choice.id} disabled={empty}>{name}{showCounts ? empty ? ' (coming soon)' : ` (${paperCountLabel(choice)})` : ''}</option>; })}
      </select>
    </label>)}
  </div>;
}
