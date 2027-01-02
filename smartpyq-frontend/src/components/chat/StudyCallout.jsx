import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, ArrowRight } from 'lucide-react';
import { studyNavigation } from '../../lib/studyLinks';

export default function StudyCallout({ title, description, mode = 'plan', prompt = '', label = 'Open AI assistant', paperIds }) {
  const nav = studyNavigation(mode, prompt, paperIds);
  return (
    <aside className="mb-6 flex flex-col items-start gap-3 rounded-xl border border-brand-400/25 bg-brand-500/[0.08] p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3 min-w-0">
        <Bot className="h-5 w-5 shrink-0 text-brand-300 mt-0.5" aria-hidden="true" />
        <div><h2 className="text-sm font-semibold text-[#1E2A44]">{title}</h2><p className="text-sm text-gray-300 mt-1">{description}</p></div>
      </div>
      <Link to={nav.to} state={nav.state} className="btn btn-secondary shrink-0 w-full sm:w-auto focus-visible:ring-2 focus-visible:ring-brand-300">
        {label}<ArrowRight className="h-4 w-4" aria-hidden="true" />
      </Link>
    </aside>
  );
}
