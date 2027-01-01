import { X } from 'lucide-react';
import DemoBadge from './DemoBadge';
import { Dialog, DialogContent, DialogTitle } from './ui/dialog';
import { ErrorState, LoadingState } from './feedback/States';

export default function PaperPreviewDialog({ paper, url, error, onClose, onRetry }) {
  return <Dialog open onOpenChange={open => { if (!open) onClose(); }}>
    <DialogContent aria-describedby={undefined} hideClose
      className="!w-[calc(100%-1rem)] !max-w-4xl !h-[85dvh] !p-0 !gap-0 !flex !flex-col overflow-hidden !bg-surface-container">
      <div className="flex items-center justify-between gap-3 px-4 sm:px-6 py-4 border-b border-white/10">
        <DialogTitle className="min-w-0 break-words">{paper.title} <DemoBadge paper={paper} /></DialogTitle>
        <button type="button" onClick={onClose} className="btn btn-icon btn-secondary shrink-0" aria-label="Close preview"><X className="h-5 w-5" aria-hidden="true" /></button>
      </div>
      <div className="flex-1 min-h-0 overflow-hidden rounded-b-2xl">
        {url ? <iframe src={url} className="w-full h-full border-0" title={paper.title} /> : error
          ? <ErrorState message={error} className="m-4" onRetry={onRetry} />
          : <LoadingState label="Loading paper preview…" rows={3} className="m-4 !w-auto" />}
      </div>
    </DialogContent>
  </Dialog>;
}
