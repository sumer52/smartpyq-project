import React from 'react';
import { Search, BarChart3, BookOpen, MessageCircle, Sparkles, GraduationCap } from 'lucide-react';

export const studyModes = [
  { id: 'auto', label: 'Auto', icon: Sparkles, prompt: 'Ask anything, or request PYQ analysis, practice or search…' },
  { id: 'plan', label: 'Exam plan', icon: GraduationCap, prompt: 'e.g. Plan my exam or B.Sc MSCS semester 5' },
  { id: 'analysis', label: 'Analyze PYQ', icon: BarChart3, prompt: 'e.g. Analyze Statistics semester 5 papers' },
  { id: 'practice', label: 'Practice', icon: BookOpen, prompt: 'e.g. Practice RDBMS questions, or answer the current question' },
  { id: 'search', label: 'Search', icon: Search, prompt: 'e.g. RDBMS 2023 or SQL joins' },
  { id: 'doubt', label: 'Ask AI', icon: MessageCircle, prompt: 'Ask a doubt or paste a question to explain…' },
];

export const studyPlaceholder = (mode) => studyModes.find(item => item.id === mode)?.prompt || studyModes[0].prompt;

export default function StudyTools({ mode, onChange, disabled = false }) {
  return (
    <div role="group" aria-label="Study assistant mode" className="flex flex-wrap gap-1.5 mb-2">
      {studyModes.map(({ id, label, icon: Icon }) => (
        <button key={id} type="button" disabled={disabled} aria-pressed={mode === id}
          onClick={() => onChange(id)}
          className={`inline-flex min-h-8 items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-400 disabled:opacity-50 ${mode === id ? 'border-brand-400/60 bg-brand-500/20 text-brand-200' : 'border-white/10 bg-white/5 text-gray-300 hover:bg-white/10'}`}>
          <Icon size={14} aria-hidden="true" />
          {label}
        </button>
      ))}
    </div>
  );
}
