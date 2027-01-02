import React, { useState, useEffect, useCallback, useRef } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircleIcon, XCircleIcon, ClockIcon,
  ExclamationTriangleIcon, EyeIcon, ArrowPathIcon, FunnelIcon, ShieldCheckIcon,
} from '@heroicons/react/24/outline';
import api, { getAnonUploadToken } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import UploadStepper from '../components/UploadStepper';
import { EmptyState, ErrorState, LoadingState } from '../components/feedback/States';
import { osmaniaStreams } from '../data/osmaniaCatalog.js';

/**
 * Contribute — /contribute (public; no account needed). Upload a paper
 * and track your contributions in one place.
 *
 * Community uploads use the SAME 3-step wizard as admins (AI analysis,
 * review detected metadata/questions, spell check, confirm) — submitted to
 * the student endpoint, the paper is stored as PENDING VERIFICATION and is
 * invisible to everyone except its uploader and admins until an admin
 * approves it. Below the wizard, contributors track their own submissions'
 * status.
 *
 * Signed-out visitors are tracked by an anon_token the backend returns with
 * each upload (kept in localStorage). Signed-in admins get instant approval.
 */

const STATUS_META = {
  pending: { label: 'Pending Review', icon: ClockIcon, cls: 'bg-yellow-500/15 text-yellow-300 border-yellow-500/30' },
  approved: { label: 'Approved · In PYQ Hub', icon: CheckCircleIcon, cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  rejected: { label: 'Rejected', icon: XCircleIcon, cls: 'bg-red-500/15 text-red-300 border-red-500/30' },
  draft: { label: 'Draft', icon: ClockIcon, cls: 'bg-slate-500/15 text-slate-300 border-slate-500/30' },
  archived: { label: 'Unpublished', icon: ClockIcon, cls: 'bg-slate-500/15 text-slate-300 border-slate-500/30' },
};

const LAST_SUBMISSION_KEY = 'smartpyq_last_submission';

const formatSubmittedAt = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
    + ' · ' + date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
};

const StatusBadge = ({ status }) => {
  const m = STATUS_META[String(status || '').toLowerCase()] ||
    { label: String(status || '?'), icon: ClockIcon, cls: 'bg-white/10 text-gray-300 border-white/20' };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${m.cls}`}>
      <m.icon className="h-3.5 w-3.5" /> {m.label}
    </span>
  );
};

// Real catalogue size, computed from the bundled data — never a typed-in
// number that can drift from what the PYQ page actually shows.
const CATALOG_COUNTS = (() => {
  let semesterPages = 0;
  let listings = 0;
  for (const course of Object.values(osmaniaStreams)) {
    for (const batchYear of Object.values(course.specializations || {})) {
      for (const subjects of Object.values(batchYear.semesters || {})) {
        semesterPages += 1;
        listings += subjects.length;
      }
    }
  }
  return { courses: Object.keys(osmaniaStreams).length, semesterPages, listings };
})();

const DetailItem = ({ label, value }) => (
  <div className="min-w-0">
    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">{label}</dt>
    <dd className="mt-0.5 break-words text-gray-200">{value || 'Not recorded'}</dd>
  </div>
);

// The contributor details shown for every contribution. Only real fields
// from the submission record are shown; anything the record does not carry
// says "Not recorded" instead of being guessed. Public contributor names
// are never invented — credit is added only from names contributors give.
const ContributionDetails = ({ record }) => (
  <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-sm sm:grid-cols-3">
    <DetailItem label="Contributor" value={record.contributor_name || record.contributor || 'You (this account/device)'} />
    <DetailItem label="Course" value={record.stream || record.course} />
    <DetailItem label="Batch Year" value={record.batch_year || record.regulation} />
    <DetailItem label="Semester" value={record.semester} />
    <DetailItem label="Subject" value={record.subject} />
    <DetailItem label="Contributed" value={record.contribution_type || 'PYQ paper'} />
    <DetailItem label="Paper year" value={record.year} />
    <DetailItem label="Submitted" value={formatSubmittedAt(record.submitted_at)} />
  </dl>
);

const MySubmissionsPage = () => {
  const { isAuthenticated, isAdmin } = useAuth();
  const [notice, setNotice] = useState(null);   // { kind: 'ok'|'warn', text }
  const [dupes, setDupes] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [subsLoading, setSubsLoading] = useState(true);
  const [subsError, setSubsError] = useState('');
  const [yearFilter, setYearFilter] = useState('all');
  // The confirmed upload (server response + freshly read row). Kept in
  // sessionStorage so a refresh does not hide the receipt for an upload that
  // really did happen.
  const [submission, setSubmission] = useState(() => {
    try {
      const raw = sessionStorage.getItem(LAST_SUBMISSION_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [wizardKey, setWizardKey] = useState(0);
  const uploadsRef = useRef(null);

  const loadSubmissions = useCallback(async () => {
    setSubsLoading(true);
    setSubsError('');
    try {
      // Signed-out visitors: identify via the stored anon upload token.
      const anonToken = !isAuthenticated ? getAnonUploadToken() : undefined;
      if (!isAuthenticated && !anonToken) {
        setSubmissions([]);
        return [];
      }
      const res = await api.getMySubmissions(anonToken);
      const papers = res?.papers || [];
      setSubmissions(papers);
      return papers;
    } catch (e) {
      // A failed list is reported, not swallowed: the visitor needs to know
      // the status of papers they already submitted.
      if (import.meta.env.DEV) console.error('[my-papers] could not load submissions:', e);
      setSubmissions([]);
      setSubsError(e?.message || 'Your submissions could not be loaded right now.');
      return [];
    } finally {
      setSubsLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => { loadSubmissions(); }, [loadSubmissions]);

  // Called by the wizard (both admin and student mode) after the backend has
  // confirmed storage + commit. The receipt is built from the server's own row
  // whenever it can be read back, so status and date are never guessed.
  const handleUploadComplete = useCallback(async (result) => {
    setDupes(result?.possible_duplicates || []);
    if (result?.possible_duplicates?.length) {
      setNotice({ kind: 'warn', text: 'Possible duplicate detected — an admin will double-check before approving.' });
    } else {
      setNotice(null);
    }

    const expectedStatus = String(result?.status || (isAdmin ? 'approved' : 'pending')).toLowerCase();
    let record = {
      id: result?.id,
      title: result?.title || 'Question paper',
      subject: result?.subject || '',
      semester: result?.semester || '',
      year: result?.year || '',
      status: expectedStatus,
      submitted_at: result?.submitted_at || new Date().toISOString(),
      recovered: !!result?.recovered,
    };

    const papers = await loadSubmissions();
    const server = (papers || []).find((p) => String(p.id) === String(record.id));
    if (server) record = { ...record, ...server, recovered: record.recovered };

    setSubmission(record);
    try { sessionStorage.setItem(LAST_SUBMISSION_KEY, JSON.stringify(record)); } catch { /* private mode */ }
    // The wizard is replaced by a much shorter receipt: without this the
    // browser keeps the old scroll offset and the student lands mid-card.
    requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
  }, [isAdmin, loadSubmissions]);

  const scrollToUploads = useCallback(() => {
    uploadsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, []);

  const startAnotherUpload = useCallback(() => {
    setSubmission(null);
    setNotice(null);
    setDupes([]);
    try { sessionStorage.removeItem(LAST_SUBMISSION_KEY); } catch { /* noop */ }
    setWizardKey((k) => k + 1);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const visibleSubs = submissions.filter(s => yearFilter === 'all' || String(s.year) === yearFilter);
  const yearsPresent = [...new Set(submissions.map(s => s.year).filter(Boolean))].sort((a, b) => b - a);

  return (
    <div className="min-h-screen">
      <div className="max-w-5xl mx-auto px-4 py-8">
        <motion.div initial={false} animate={{ opacity: 1, y: 0 }} className="mb-8">
          <h1 className="text-3xl font-bold text-white mb-2">Contribute a paper</h1>
          <p className="text-gray-400 max-w-3xl">
            Upload a previous-year question paper — no account needed. An admin reviews it before it
            becomes visible to other students. Your contributions and their status are listed below.
          </p>
          <ol className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-3xl text-sm" aria-label="How contributing works">
            {[
              ['1. Upload', 'One PDF, or up to 5 clear photos of the same paper (50MB each). Straight, well-lit pages read best.'],
              ['2. Check details', 'Confirm the course, semester, subject and year so students can find it.'],
              ['3. Admin review', 'Your paper stays private until an admin approves it, then it appears in the PYQ Library.'],
            ].map(([step, text]) => (
              <li key={step} className="rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
                <span className="block font-semibold text-white">{step}</span>
                <span className="mt-1 block text-gray-400 leading-relaxed">{text}</span>
              </li>
            ))}
          </ol>
          <section aria-label="Contribution rules" className="mt-5 max-w-3xl rounded-xl border border-white/10 bg-white/[0.03] p-4">
            <h2 className="text-base font-bold text-white">Contribution rules</h2>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-gray-300 marker:text-gray-500">
              <li>Upload only a <strong className="text-white">real Osmania University question paper</strong> — not a sample, model, or predicted paper.</li>
              <li>Every page must be <strong className="text-white">clear and readable</strong>: straight, well-lit, full page in frame, in page order.</li>
              <li>Confirm the <strong className="text-white">course, Batch Year, semester, subject and paper year</strong> before submitting, so the paper lands under the right subject.</li>
              <li>Do not upload pages with personal details (name, hall-ticket number, phone) visible.</li>
              <li>An admin reviews every upload. Duplicates and unreadable papers are rejected, with the reason shown under My contributions.</li>
              <li>Your name is <strong className="text-white">not published automatically</strong>. Contributor credit is shown only with a name you provide.</li>
            </ul>
            <p className="mt-3 text-xs leading-relaxed text-gray-500">
              Catalogue maintained by Sumer with community contributions: {CATALOG_COUNTS.courses} courses ·{' '}
              {CATALOG_COUNTS.semesterPages} semester pages · {CATALOG_COUNTS.listings} subject listings.
            </p>
          </section>
          {isAdmin && (
            <p className="mt-3 inline-flex items-center gap-2 text-xs font-semibold text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-full px-3 py-1.5">
              <ShieldCheckIcon className="h-4 w-4" /> Admin upload — papers you submit here are published immediately.
            </p>
          )}
        </motion.div>

        {notice && (
          <div className={`mb-6 p-4 rounded-xl border text-sm ${notice.kind === 'warn' ? 'bg-amber-500/10 border-amber-500/30 text-amber-200' : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'}`}>
            <span className="flex items-start gap-2">
              {notice.kind === 'warn' ? <ExclamationTriangleIcon className="h-4 w-4 mt-0.5" /> : <CheckCircleIcon className="h-4 w-4 mt-0.5" />}
              <span>{notice.text}</span>
            </span>
            {dupes.length > 0 && (
              <div className="mt-2 ml-6 text-xs text-amber-300/80">
                {dupes.map(d => <p key={d.paper_id}>• Similar approved paper: #{d.paper_id} — {d.title}</p>)}
              </div>
            )}
          </div>
        )}

        {submission ? (
          /* Confirmation is only rendered after the backend confirmed the file
             and metadata were saved; it replaces the wizard until the uploader
             chooses "Upload Another Paper". */
          <motion.section
            key="submission-receipt"
            initial={false} animate={{ opacity: 1, y: 0 }}
            aria-live="polite"
            className="mb-10 rounded-2xl border border-emerald-500/25 bg-gradient-to-br from-emerald-500/[0.09] via-white/[0.03] to-brand-500/[0.07] p-5 sm:p-8"
          >
            <div className="flex flex-col sm:flex-row items-start gap-4 sm:gap-5">
              <div className="h-12 w-12 shrink-0 grid place-items-center rounded-2xl border border-emerald-500/30 bg-emerald-500/15">
                <CheckCircleIcon className="h-7 w-7 text-emerald-300" />
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="text-xl sm:text-2xl font-bold text-white">
                  Question Paper Submitted Successfully!
                </h2>
                <p className="mt-1.5 text-sm leading-relaxed text-gray-300">
                  {submission.status === 'approved'
                    ? 'Your question paper has been approved and is now available in the PYQ Library.'
                    : 'Your question paper has been uploaded and is now pending admin review. It is not public yet — only you and the admin can see it. Once approved, it appears in the PYQ Library for every student. Track its status in My contributions below; if it is rejected, the reason is shown there.'}
                </p>

                <dl className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-3 text-sm">
                  <div className="min-w-0">
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Paper</dt>
                    <dd className="mt-0.5 break-words font-medium text-white">{submission.title}</dd>
                  </div>
                  <div className="min-w-0">
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Subject</dt>
                    <dd className="mt-0.5 break-words text-gray-200">{submission.subject || '—'}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Submission ID</dt>
                    <dd className="mt-0.5 font-mono text-gray-200">#{submission.id}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Submitted</dt>
                    <dd className="mt-0.5 text-gray-200">{formatSubmittedAt(submission.submitted_at)}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Status</dt>
                    <dd className="mt-1"><StatusBadge status={submission.status} /></dd>
                  </div>
                </dl>

                <ContributionDetails record={submission} />

                {submission.recovered && (
                  <p className="mt-4 flex items-start gap-2 text-xs text-amber-200/90">
                    <ExclamationTriangleIcon className="mt-0.5 h-4 w-4 shrink-0" />
                    The first response was lost, but this paper is already saved on the server — no second copy was created.
                  </p>
                )}

                <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                  <button type="button" onClick={scrollToUploads}
                    className="btn btn-primary min-h-[44px] w-full sm:w-auto">
                    View My Uploads
                  </button>
                  <button type="button" onClick={startAnotherUpload}
                    className="btn btn-secondary min-h-[44px] w-full sm:w-auto">
                    Upload Another Paper
                  </button>
                </div>
              </div>
            </div>
          </motion.section>
        ) : (
          /* Upload wizard — same 3-step flow as the admin page, student mode:
             AI analysis, review detected details/questions, spell check,
             submit for verification (or instant publish for admins). */
          <div className="mb-10">
            <UploadStepper key={wizardKey} mode={isAdmin ? 'admin' : 'student'} onUploadComplete={handleUploadComplete} />
          </div>
        )}

        {/* My submissions */}
        <div ref={uploadsRef} className="scroll-mt-24 flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-xl font-bold text-white">My contributions</h2>
          {yearsPresent.length > 0 && (
            <div className="flex items-center gap-2 text-xs">
              <FunnelIcon className="h-4 w-4 text-gray-500" />
              <select value={yearFilter} onChange={(e) => setYearFilter(e.target.value)}
                className="bg-white/5 border border-white/10 rounded-lg px-2.5 py-1.5 text-gray-300 focus:outline-hidden focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30">
                <option value="all" className="bg-gray-900">All years</option>
                {yearsPresent.map(y => <option key={y} value={y} className="bg-gray-900">{y}</option>)}
              </select>
              <button onClick={loadSubmissions} className="p-1.5 rounded-lg text-gray-400 hover:text-white" aria-label="Refresh"><ArrowPathIcon className="h-4 w-4" /></button>
            </div>
          )}
        </div>

        {subsLoading ? (
          <LoadingState label="Loading your submissions…" rows={2} />
        ) : subsError ? (
          <ErrorState
            title="Something went wrong"
            message={subsError}
            onRetry={loadSubmissions}
            retryBusy={subsLoading}
          />
        ) : visibleSubs.length === 0 ? (
          <EmptyState
            title="You haven't uploaded any papers yet"
            message="Upload your first paper above — approved papers appear in the public PYQ Hub."
          />
        ) : (
          <div className="space-y-3">
            {visibleSubs.map(s => (
              <motion.div key={s.id} initial={false} animate={{ opacity: 1, y: 0 }}
                className="bg-white/5 rounded-xl border border-white/10 p-4 flex flex-col sm:flex-row sm:items-center gap-3">
                <div className="flex-1 min-w-0">
                  <p className="text-white text-sm font-medium break-words">{s.title}</p>
                  {s.file_name && <p className="text-gray-500 text-xs mt-0.5 break-all">{s.file_name}</p>}
                  <ContributionDetails record={s} />
                  {s.status === 'rejected' && s.rejection_reason && (
                    <p className="text-red-300/90 text-xs mt-1.5 flex items-start gap-1.5">
                      <XCircleIcon className="h-3.5 w-3.5 mt-0.5 shrink-0" /> Reason: {s.rejection_reason}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  {s.status === 'approved' && (
                    <a href={`/pyq?year=${s.year}`} className="text-brand-300 hover:text-brand-200 text-xs inline-flex items-center gap-1" title="View in PYQ Hub">
                      <EyeIcon className="h-3.5 w-3.5" /> In PYQ Hub
                    </a>
                  )}
                  <StatusBadge status={s.status} />
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default MySubmissionsPage;
