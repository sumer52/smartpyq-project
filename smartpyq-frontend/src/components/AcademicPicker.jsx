import { tickSelection } from '../lib/selectionFeedback';
import { useId } from 'react';
import { semesterLabel } from '../lib/academicCatalog';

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
      <select id={prefix + key} data-academic-field={key} disabled={!choices.length} value={resolved[key]?.id || ''} onChange={event => { if(event.target.value !== (resolved[key]?.id || '')) tickSelection(); update({ [key]: event.target.value }); }}>
        <option value="">{placeholder}</option>
        {choices.map(choice => <option key={choice.id} value={choice.id}>{key === 'semester' ? semesterLabel(choice.name) : choice.name}{showCounts ? ` (${choice.paper_count})` : ''}</option>)}
      </select>
    </label>)}
  </div>;
}
