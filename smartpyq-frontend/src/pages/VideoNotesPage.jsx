import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  FilmIcon,
  ArrowUpTrayIcon,
  DocumentArrowDownIcon,
  ArrowPathIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  ClockIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';
import { apiClient } from '../lib/api';
import { BACKEND_URL } from '../lib/backendUrl';
import YouTubeLearning from '../components/YouTubeLearning';

const STORAGE_KEY = 'smartpyq.videoJob.v1';
const POLL_MS = 2500;
const LANGUAGES = ['English', 'Hindi', 'Telugu', 'Mixed (keep source language)'];

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] } },
};

const fileNameTitle = (name) =>
  (name || '')
    .replace(/\.[^.]+$/, '')
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 120);

const VideoNotesPage = () => {
  const [inputMode, setInputMode] = useState('youtube');
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState('');
  const [subject, setSubject] = useState('');
  const [topic, setTopic] = useState('');
  const [language, setLanguage] = useState('English');
  const [questions, setQuestions] = useState(8);
  const [job, setJob] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const timerRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
  }, []);

  const poll = useCallback(async (jobId) => {
    try {
      const data = await apiClient.getVideoJob(jobId);
      setJob(data);
      if (data.status === 'completed' || data.status === 'failed') {
        stopPolling();
        return;
      }
      timerRef.current = setTimeout(() => poll(jobId), POLL_MS);
    } catch (err) {
      setError(err?.message || 'Could not read the job status.');
      timerRef.current = setTimeout(() => poll(jobId), POLL_MS * 2);
    }
  }, [stopPolling]);

  // Resume a job after a page reload. The job id is the access token.
  useEffect(() => {
    let saved = '';
    try {
      saved = localStorage.getItem(STORAGE_KEY) || '';
    } catch {
      saved = '';
    }
    if (saved) {
      setBusy(true);
      poll(saved).finally(() => setBusy(false));
    }
    return stopPolling;
  }, [poll, stopPolling]);

  const chooseFile = (chosen) => {
    if (!chosen) return;
    setFile(chosen);
    if (!title) setTitle(fileNameTitle(chosen.name));
    setError('');
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setError('');
    setJob(null);
    stopPolling();
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('title', title || fileNameTitle(file.name) || 'Video study notes');
      form.append('subject', subject);
      form.append('topic', topic);
      form.append('language', language);
      form.append('questions', String(questions));
      const created = await apiClient.createVideoJob(form);
      setJob(created);
      try {
        localStorage.setItem(STORAGE_KEY, created.job_id);
      } catch {
        // Storage blocked: polling still works in this tab.
      }
      if (created.status !== 'completed' && created.status !== 'failed') {
        timerRef.current = setTimeout(() => poll(created.job_id), POLL_MS);
      }
    } catch (err) {
      setError(err?.message || 'The upload failed. Try again.');
    } finally {
      setBusy(false);
    }
  };

  const retry = async () => {
    if (!job?.job_id || busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await apiClient.retryVideoJob(job.job_id);
      setJob(data);
      timerRef.current = setTimeout(() => poll(job.job_id), POLL_MS);
    } catch (err) {
      setError(err?.message || 'Could not retry the job.');
    } finally {
      setBusy(false);
    }
  };

  const download = () => {
    const url = job?.download?.url;
    if (!url) return;
    const href = url.startsWith('http') ? url : `${BACKEND_URL}${url}`;
    window.open(href, '_blank', 'noopener,noreferrer');
  };

  const working = job && job.status !== 'completed' && job.status !== 'failed';
  const grouped = (job?.questions || []).reduce((acc, item) => {
    const key = item.section || 'D';
    acc[key] = acc[key] || [];
    acc[key].push(item);
    return acc;
  }, {});
  const sectionNames = {
    A: 'Section A - Short answers',
    B: 'Section B - Long answers',
    C: 'Section C - Numerical problems',
    D: 'Section D - Conceptual questions',
  };

  return (
    <motion.div className="min-h-screen bg-white/[0.02]" initial="hidden" animate="visible" variants={fadeUp}>
      <div className="relative overflow-hidden">
        <div className="absolute inset-0 bg-linear-to-b from-brand-900/10 via-transparent to-transparent" />
        <div className="relative max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pt-12 pb-8 text-center">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-brand-500/10 border border-brand-500/20 text-brand-300 text-sm font-medium mb-5">
            <FilmIcon className="h-4 w-4" />
            AI Video Learning
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold text-white mb-4 tracking-tight">
            Turn a lecture into <span className="text-brand-gradient">notes, answers and a PDF</span>
          </h1>
          <p className="text-lg text-gray-400 max-w-2xl mx-auto leading-relaxed">
            Paste a YouTube link, upload a recording, or paste a transcript. SmartPYQ reads the
            spoken content, writes notes and questions with answers, and gives you a printable PDF.
          </p>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 pb-16">
        <div role="tablist" aria-label="Video learning input" className="mb-6 grid grid-cols-3 gap-1 rounded-2xl border border-white/10 bg-white/[0.03] p-1">
          {[
            { key: 'youtube', label: 'YouTube URL' },
            { key: 'upload', label: 'Upload Video' },
            { key: 'transcript', label: 'Paste Transcript' },
          ].map((tab) => (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={inputMode === tab.key}
              onClick={() => setInputMode(tab.key)}
              className={`rounded-xl px-3 py-2 text-sm font-medium transition ${
                inputMode === tab.key
                  ? 'bg-brand-500/20 text-brand-200 border border-brand-500/30'
                  : 'text-gray-400 hover:text-gray-200 border border-transparent'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        {inputMode !== 'upload' ? (
          <YouTubeLearning initialMode={inputMode} />
        ) : (
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <form onSubmit={submit} className="lg:col-span-2 bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6 space-y-4">
          <label className="block">
            <span className="text-sm text-gray-300">Video or audio file</span>
            <span className="mt-2 flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-white/15 bg-black/10 px-4 py-7 text-center cursor-pointer hover:border-brand-400/50 transition">
              <ArrowUpTrayIcon className="h-7 w-7 text-brand-400" />
              <span className="text-sm text-white">{file ? file.name : 'Choose a file'}</span>
              <span className="text-xs text-gray-500">MP4, MOV, WEBM, MP3, WAV, M4A. Up to 100 MB.</span>
              <input
                type="file"
                accept="video/*,audio/*,.mkv"
                className="sr-only"
                onChange={(e) => chooseFile(e.target.files?.[0])}
              />
            </span>
          </label>

          <label className="block">
            <span className="text-sm text-gray-300">Title</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              maxLength={200}
              placeholder="e.g. Sampling methods lecture"
              className="mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-white placeholder:text-gray-600 focus:outline-none focus:border-brand-400/60"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="block">
              <span className="text-sm text-gray-300">Subject</span>
              <input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                maxLength={120}
                placeholder="Statistics"
                className="mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-white placeholder:text-gray-600 focus:outline-none focus:border-brand-400/60"
              />
            </label>
            <label className="block">
              <span className="text-sm text-gray-300">Topic</span>
              <input
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                maxLength={160}
                placeholder="Stratified sampling"
                className="mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-white placeholder:text-gray-600 focus:outline-none focus:border-brand-400/60"
              />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="text-sm text-gray-300">Output language</span>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-white focus:outline-none focus:border-brand-400/60"
              >
                {LANGUAGES.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="text-sm text-gray-300">Questions</span>
              <select
                value={questions}
                onChange={(e) => setQuestions(Number(e.target.value))}
                className="mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-white focus:outline-none focus:border-brand-400/60"
              >
                {[4, 6, 8, 10, 12].map((n) => <option key={n} value={n}>{n} questions</option>)}
              </select>
            </label>
          </div>

          <button
            type="submit"
            disabled={!file || busy}
            className="btn btn-primary w-full disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <SparklesIcon className="h-5 w-5" />
            {busy ? 'Working...' : 'Generate study notes'}
          </button>

          <p className="text-xs text-gray-500 leading-relaxed">
            The video needs clear speech. If the transcript is empty, SmartPYQ stops and tells
            you instead of inventing content.
          </p>
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
              <ExclamationTriangleIcon className="h-5 w-5 shrink-0" />
              <span>{error}</span>
            </div>
          )}
        </form>

        <div className="lg:col-span-3 space-y-5">
          {!job && (
            <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-6">
              <h2 className="text-lg font-semibold text-white mb-4">What you get</h2>
              <ul className="space-y-3 text-sm text-gray-400">
                {[
                  'A real transcript of the lecture, checked before questions are written.',
                  'Questions in sections A to D, each with its own complete answer.',
                  'Short answers for 2 marks, full answers for 4 and 8 marks.',
                  'A validated A4 PDF with page numbers, formulas and selectable text.',
                ].map((item) => (
                  <li key={item} className="flex gap-2">
                    <CheckCircleIcon className="h-5 w-5 text-green-400 shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {job && (
            <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-white">
                    {job.title || 'Study notes'}
                    {job.duplicate && <span className="ml-2 text-xs text-gray-400">(already processed)</span>}
                  </h2>
                  <p className="text-sm text-gray-400">
                    {job.status === 'completed'
                      ? (job.partial ? 'Ready, but some answers need review.' : 'Ready for download.')
                      : job.message || 'Working...'}
                  </p>
                </div>
                {job.status === 'completed' && job.download && (
                  <button type="button" onClick={download} className="btn btn-primary">
                    <DocumentArrowDownIcon className="h-5 w-5" /> Download PDF
                  </button>
                )}
                {job.status === 'failed' && (
                  <button type="button" onClick={retry} disabled={busy} className="btn btn-secondary">
                    <ArrowPathIcon className="h-5 w-5" /> Retry
                  </button>
                )}
              </div>

              {working && (
                <div className="mt-4">
                  <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                    <div className="h-2 rounded-full bg-brand-500 transition-all" style={{ width: `${job.progress || 0}%` }} />
                  </div>
                </div>
              )}

              <ol className="mt-5 space-y-2">
                {(job.steps || []).map((step) => (
                  <li key={step.status} className="flex items-center gap-2 text-sm">
                    {step.state === 'done' && <CheckCircleIcon className="h-4 w-4 text-green-400" />}
                    {step.state === 'current' && <ClockIcon className="h-4 w-4 text-brand-300 animate-pulse" />}
                    {step.state === 'pending' && <span className="h-4 w-4 rounded-full border border-white/20" />}
                    {step.state === 'failed' && <ExclamationTriangleIcon className="h-4 w-4 text-red-400" />}
                    <span className={step.state === 'pending' ? 'text-gray-500' : 'text-gray-300'}>{step.label}</span>
                  </li>
                ))}
              </ol>

              {job.error && (
                <div className="mt-4 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
                  {job.error}
                </div>
              )}
              {job.partial && job.warnings?.length > 0 && (
                <div className="mt-4 rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-3 text-sm text-yellow-100">
                  <p className="font-medium mb-1">Partial output</p>
                  <ul className="list-disc pl-5 space-y-1">
                    {job.warnings.slice(0, 6).map((warning) => <li key={warning}>{warning}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}

          {job?.questions?.length > 0 && (
            <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6">
              <h2 className="text-lg font-semibold text-white mb-4">Questions and answers</h2>
              <div className="space-y-5">
                {Object.keys(grouped).sort().map((section) => (
                  <section key={section}>
                    <h3 className="text-sm font-semibold text-brand-300 mb-2">
                      {sectionNames[section] || `Section ${section}`}
                    </h3>
                    <div className="space-y-2">
                      {grouped[section].map((item) => (
                        <details key={item.question_id} className="rounded-xl border border-white/10 bg-black/10 px-4 py-3">
                          <summary className="cursor-pointer text-sm text-white">
                            <span className="text-gray-500 mr-2">{item.question_id}</span>
                            {item.question}
                            <span className="ml-2 text-xs text-gray-500">({item.marks} marks)</span>
                          </summary>
                          <div className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-gray-300">
                            {item.answer || 'This answer could not be generated. See the partial note above.'}
                          </div>
                          {item.warnings?.length > 0 && (
                            <p className="mt-2 text-xs text-yellow-300">Check: {item.warnings.join('; ')}</p>
                          )}
                        </details>
                      ))}
                    </div>
                  </section>
                ))}
              </div>
            </div>
          )}
        </div>
        </div>
        )}
      </div>
    </motion.div>
  );
};

export default VideoNotesPage;
