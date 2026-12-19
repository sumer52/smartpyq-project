import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowTopRightOnSquareIcon,
  CheckCircleIcon,
  ClockIcon,
  DocumentArrowDownIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  FilmIcon,
  PlayIcon,
  QuestionMarkCircleIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';
import { apiClient } from '../lib/api';
import { BACKEND_URL } from '../lib/backendUrl';

const STORAGE_KEY = 'smartpyq.videoAnalysis.v1';
const POLL_MS = 2500;
const OUTPUT_LANGUAGES = ['English', 'Hindi', 'Telugu', 'Hinglish'];
const QUESTION_LANGUAGES = ['English', 'Hindi', 'Telugu', 'Hinglish'];
const DEPTHS = [
  { value: 'brief', label: 'Brief' },
  { value: 'standard', label: 'Standard (exam ready)' },
  { value: 'detailed', label: 'Detailed (long answers)' },
];
const EXPORT_KINDS = [
  { value: 'complete', label: 'Complete study notes (summary + notes + questions)' },
  { value: 'summary', label: 'Video summary' },
  { value: 'notes', label: 'Detailed study notes' },
  { value: 'questions', label: 'Question bank with answers' },
  { value: 'revision', label: 'Revision sheet' },
];
const MAIN_TABS = [
  { key: 'summary', label: 'Summary' },
  { key: 'notes', label: 'Notes' },
  { key: 'questions', label: 'Questions & Answers' },
  { key: 'ask', label: 'Ask AI' },
  { key: 'exam', label: 'Exam Preparation' },
  { key: 'export', label: 'Export PDF' },
];
const TYPE_LABELS = {
  mcq: 'MCQs',
  short_answer: 'Short-answer (2 marks)',
  conceptual: 'Conceptual (4 marks)',
  long_answer: 'Long-answer (8 marks)',
  numerical: 'Numerical',
};

const formatClock = (seconds) => {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n) => String(n).padStart(2, '0');
  return h ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
};

const cleanMarkdown = (text) =>
  String(text || '')
    .replace(/```[a-zA-Z0-9_-]*\n?/g, '')
    .replace(/```/g, '')
    .replace(/\*\*(.+?)\*\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^#{1,6}\s*/gm, '');

/** Safe line-based Markdown renderer (no HTML injection). */
const MarkdownLite = ({ text }) => {
  const lines = cleanMarkdown(text).split('\n');
  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-gray-300">
      {lines.map((raw, index) => {
        const line = raw.trim();
        if (!line) return <div key={index} className="h-1" />;
        if (/^[-*+]\s+/.test(line)) {
          return (
            <p key={index} className="pl-4 relative">
              <span className="absolute left-1 text-brand-300">•</span>
              {line.replace(/^[-*+]\s+/, '')}
            </p>
          );
        }
        const heading = line.match(/^#{1,4}\s+(.*)$/);
        if (heading) {
          return (
            <h4 key={index} className="text-sm font-semibold text-brand-200 pt-2">
              {heading[1]}
            </h4>
          );
        }
        if (/^\d+[.)]\s+/.test(line)) {
          return (
            <p key={index} className="pl-5 relative">
              <span className="absolute left-0 text-brand-300">{line.match(/^\d+/)[0]}.</span>
              {line.replace(/^\d+[.)]\s+/, '')}
            </p>
          );
        }
        return <p key={index}>{line}</p>;
      })}
    </div>
  );
};

const StatusSteps = ({ steps }) => (
  <ol className="mt-4 space-y-2">
    {(steps || []).map((step) => (
      <li key={step.status} className="flex items-center gap-2 text-sm">
        {step.state === 'done' && <CheckCircleIcon className="h-4 w-4 text-green-400 shrink-0" />}
        {step.state === 'current' && <ClockIcon className="h-4 w-4 text-brand-300 animate-pulse shrink-0" />}
        {step.state === 'pending' && <span className="h-4 w-4 rounded-full border border-white/20 shrink-0" />}
        {step.state === 'failed' && <ExclamationTriangleIcon className="h-4 w-4 text-red-400 shrink-0" />}
        <span className={step.state === 'pending' ? 'text-gray-500' : 'text-gray-300'}>{step.label}</span>
      </li>
    ))}
  </ol>
);

const Field = ({ label, children }) => (
  <label className="block">
    <span className="text-xs text-gray-400">{label}</span>
    {children}
  </label>
);

const inputClass =
  'mt-1 w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-brand-400/60';

const YouTubeLearning = ({ initialMode = 'url' }) => {
  const [mode, setMode] = useState(initialMode);
  const [url, setUrl] = useState('');
  const [preview, setPreview] = useState(null);
  const [previewBusy, setPreviewBusy] = useState(false);

  const [outputLanguage, setOutputLanguage] = useState('English');
  const [subject, setSubject] = useState('');
  const [topic, setTopic] = useState('');
  const [course, setCourse] = useState('');
  const [stream, setStream] = useState('');
  const [semester, setSemester] = useState('');
  const [questionCount, setQuestionCount] = useState(10);
  const [depth, setDepth] = useState('standard');
  const [showExamContext, setShowExamContext] = useState(false);

  const [pastedTranscript, setPastedTranscript] = useState('');
  const [pastedFormat, setPastedFormat] = useState('auto');

  const [analysis, setAnalysis] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [transcript, setTranscript] = useState(null);
  const [transcriptOpen, setTranscriptOpen] = useState(false);
  const [transcriptLoading, setTranscriptLoading] = useState(false);

  const [activeTab, setActiveTab] = useState('summary');
  const [seekTo, setSeekTo] = useState(0);

  const [rescueText, setRescueText] = useState('');
  const [rescueFormat, setRescueFormat] = useState('auto');
  const [rescueBusy, setRescueBusy] = useState(false);

  const [chat, setChat] = useState([]);
  const [question, setQuestion] = useState('');
  const [chatLanguage, setChatLanguage] = useState('English');
  const [chatBusy, setChatBusy] = useState(false);

  const [regenCounts, setRegenCounts] = useState({ mcq: 4, short_answer: 3, conceptual: 2, long_answer: 2, numerical: 0 });
  const [regenDepth, setRegenDepth] = useState('standard');
  const [regenLanguage, setRegenLanguage] = useState('English');
  const [regenBusy, setRegenBusy] = useState(false);

  const [exportKind, setExportKind] = useState('complete');
  const [exportBusy, setExportBusy] = useState(false);
  const [history, setHistory] = useState([]);

  const timerRef = useRef(null);
  const pollRef = useRef(null);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  const stopPolling = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
  }, []);

  const loadTranscript = useCallback(async (analysisId) => {
    setTranscriptLoading(true);
    try {
      const data = await apiClient.getVideoAnalysisTranscript(analysisId);
      setTranscript(data);
    } catch (err) {
      setError(err?.message || 'Could not load the transcript.');
    } finally {
      setTranscriptLoading(false);
    }
  }, []);

  const poll = useCallback(
    async (analysisId) => {
      try {
        const data = await apiClient.getVideoAnalysis(analysisId);
        setAnalysis(data);
        if (data.status === 'completed') {
          stopPolling();
          loadTranscript(analysisId);
          return;
        }
        if (data.status === 'failed' || data.status === 'needs_transcript') {
          stopPolling();
          return;
        }
        timerRef.current = setTimeout(() => poll(analysisId), POLL_MS);
      } catch (err) {
        setError(err?.message || 'Could not read the analysis status.');
        timerRef.current = setTimeout(() => poll(analysisId), POLL_MS * 2);
      }
    },
    [loadTranscript, stopPolling]
  );
  pollRef.current = poll;

  const openAnalysis = useCallback(
    async (analysisId) => {
      setError('');
      setBusy(true);
      stopPolling();
      try {
        const data = await apiClient.getVideoAnalysis(analysisId);
        setAnalysis(data);
        try {
          localStorage.setItem(STORAGE_KEY, analysisId);
        } catch {
          /* storage blocked */
        }
        if (data.status === 'completed') {
          loadTranscript(analysisId);
        } else if (data.status !== 'failed' && data.status !== 'needs_transcript') {
          timerRef.current = setTimeout(() => pollRef.current(analysisId), POLL_MS);
        }
      } catch (err) {
        setError(err?.message || 'Could not open this analysis.');
      } finally {
        setBusy(false);
      }
    },
    [loadTranscript, stopPolling]
  );

  useEffect(() => {
    let saved = '';
    try {
      saved = localStorage.getItem(STORAGE_KEY) || '';
    } catch {
      saved = '';
    }
    if (initialMode === 'url' && saved) {
      openAnalysis(saved);
    }
    apiClient
      .getVideoAnalysisHistory()
      .then((data) => setHistory(data?.items || []))
      .catch(() => {
        /* not signed in or offline: history is optional */
      });
    return stopPolling;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadPreview = async () => {
    const value = url.trim();
    if (!value) {
      setError('Paste a YouTube video link first.');
      return;
    }
    setPreviewBusy(true);
    setError('');
    try {
      const data = await apiClient.previewYoutubeVideo(value);
      setPreview(data);
    } catch (err) {
      setPreview(null);
      setError(err?.message || 'This link could not be read. Check the URL.');
    } finally {
      setPreviewBusy(false);
    }
  };

  const startAnalysis = async (extra = {}) => {
    const value = url.trim();
    if (!value) {
      setError('Paste a YouTube video link first.');
      return;
    }
    setBusy(true);
    setError('');
    setChat([]);
    setTranscript(null);
    stopPolling();
    try {
      const created = await apiClient.createVideoAnalysis({
        url: value,
        output_language: outputLanguage,
        subject,
        topic,
        course,
        stream,
        semester,
        questions: questionCount,
        answer_depth: depth,
        ...extra,
      });
      setAnalysis(created);
      try {
        localStorage.setItem(STORAGE_KEY, created.analysis_id);
      } catch {
        /* storage blocked */
      }
      if (!['completed', 'failed', 'needs_transcript'].includes(created.status)) {
        timerRef.current = setTimeout(() => poll(created.analysis_id), POLL_MS);
      } else if (created.status === 'completed') {
        loadTranscript(created.analysis_id);
      }
    } catch (err) {
      setError(err?.message || 'The analysis could not be started. Try again.');
    } finally {
      setBusy(false);
    }
  };

  const analyzeFromForm = () => {
    if (mode === 'transcript') {
      if (!pastedTranscript.trim()) {
        setError('Paste the transcript text first.');
        return;
      }
      startAnalysis({
        transcript_text: pastedTranscript,
        transcript_format: pastedFormat === 'auto' ? undefined : pastedFormat,
      });
      return;
    }
    startAnalysis();
  };

  const onTranscriptFile = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      setError('The caption file is larger than 2 MB.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const text = String(reader.result || '');
      setPastedTranscript(text);
      const lower = (file.name || '').toLowerCase();
      if (lower.endsWith('.vtt')) setPastedFormat('vtt');
      else if (lower.endsWith('.srt')) setPastedFormat('srt');
      else setPastedFormat('text');
      setMode('transcript');
    };
    reader.onerror = () => setError('The file could not be read.');
    reader.readAsText(file);
  };

  const submitRescueTranscript = async () => {
    if (!analysis?.analysis_id || !rescueText.trim()) {
      setError('Paste the transcript text or upload an SRT/VTT file.');
      return;
    }
    setRescueBusy(true);
    setError('');
    try {
      const updated = await apiClient.submitVideoTranscript(analysis.analysis_id, {
        transcript_text: rescueText,
        transcript_format: rescueFormat === 'auto' ? undefined : rescueFormat,
      });
      setAnalysis(updated);
      setRescueText('');
      timerRef.current = setTimeout(() => poll(updated.analysis_id), POLL_MS);
    } catch (err) {
      setError(err?.message || 'The transcript could not be saved.');
    } finally {
      setRescueBusy(false);
    }
  };

  const retry = async () => {
    if (!analysis?.analysis_id || busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await apiClient.retryVideoAnalysis(analysis.analysis_id);
      setAnalysis(data);
      timerRef.current = setTimeout(() => poll(data.analysis_id), POLL_MS);
    } catch (err) {
      setError(err?.message || 'Could not retry the analysis.');
    } finally {
      setBusy(false);
    }
  };

  const seek = (seconds) => {
    setSeekTo(Math.max(0, Math.round(Number(seconds) || 0)));
    const player = document.getElementById('smartpyq-youtube-player');
    if (player && player.scrollIntoView) {
      player.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const video = analysis?.video || null;
  const previewInfo = preview && (!video || video.video_id === preview.video_id)
    ? {
        video_id: preview.video_id,
        title: video?.title || preview.title,
        channel_name: video?.channel_name || preview.channel_name,
        thumbnail_url: preview.thumbnail_url,
        duration_seconds: video?.duration_seconds ?? preview.duration_seconds,
        duration: video?.duration || preview.duration,
        language: video?.language || preview.language,
        watch_url: preview.watch_url,
        embed_url: preview.embed_url,
      }
    : video;

  const embedSrc = useMemo(() => {
    const base = previewInfo?.embed_url || (previewInfo?.video_id ? `https://www.youtube.com/embed/${previewInfo.video_id}?rel=0` : '');
    if (!base) return '';
    return seekTo > 0 ? `${base.split('&start=')[0]}&start=${seekTo}&autoplay=1` : base;
  }, [previewInfo?.embed_url, previewInfo?.video_id, seekTo]);

  const working = analysis && !['completed', 'failed', 'needs_transcript'].includes(analysis.status);
  const content = analysis?.content || {};
  const summary = content.summary;
  const notes = content.notes;
  const topics = content.topics?.topics || [];
  const questions = content.questions?.questions || [];
  const questionsByType = questions.reduce((acc, item) => {
    acc[item.type] = acc[item.type] || [];
    acc[item.type].push(item);
    return acc;
  }, {});

  const ask = async (event) => {
    event.preventDefault();
    const text = question.trim();
    if (!text || chatBusy || !analysis?.analysis_id) return;
    setChatBusy(true);
    setError('');
    setChat((prev) => [...prev, { role: 'user', content: text, sources: [] }]);
    setQuestion('');
    try {
      const data = await apiClient.askVideoAnalysis(analysis.analysis_id, {
        question: text,
        language: chatLanguage,
      });
      setChat((prev) => [...prev, { role: 'assistant', content: data.answer, sources: data.sources || [], sufficient: data.sufficient }]);
    } catch (err) {
      setChat((prev) => [
        ...prev,
        { role: 'assistant', content: err?.message || 'The AI could not answer right now.', sources: [], error: true },
      ]);
    } finally {
      setChatBusy(false);
    }
  };

  const regenerateQuestions = async () => {
    if (!analysis?.analysis_id || regenBusy) return;
    setRegenBusy(true);
    setError('');
    try {
      const data = await apiClient.generateVideoQuestions(analysis.analysis_id, {
        language: regenLanguage,
        depth: regenDepth,
        ...regenCounts,
      });
      setAnalysis((prev) => (prev ? { ...prev, content: { ...(prev.content || {}), questions: data } } : prev));
    } catch (err) {
      setError(err?.message || 'Questions could not be generated.');
    } finally {
      setRegenBusy(false);
    }
  };

  const exportPdf = async () => {
    if (!analysis?.analysis_id || exportBusy) return;
    setExportBusy(true);
    setError('');
    try {
      const data = await apiClient.exportVideoAnalysis(analysis.analysis_id, exportKind);
      const url = data?.download?.url;
      if (!url) throw new Error('The download link was not returned.');
      const href = url.startsWith('http') ? url : `${BACKEND_URL}${url}`;
      window.open(href, '_blank', 'noopener,noreferrer');
    } catch (err) {
      setError(err?.message || 'The PDF could not be exported.');
    } finally {
      setExportBusy(false);
    }
  };

  const selectTabForNotes = () => {
    if (analysis?.status === 'completed' && notes) {
      setActiveTab('notes');
      const el = document.getElementById('video-analysis-panel');
      if (el && el.scrollIntoView) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else if (!analysis) {
      startAnalysis();
    }
  };

  const renderMainTab = () => {
    if (!analysis) {
      return (
        <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6">
          <h2 className="text-lg font-semibold text-white mb-2">NotebookLM-style video learning</h2>
          <p className="text-sm text-gray-400 leading-relaxed">
            Paste a YouTube lecture link. SmartPYQ loads the video details, reads a permitted transcript, and
            builds a summary, detailed notes, questions with answers, timestamped topic navigation and a PDF.
            No MP4 upload is needed.
          </p>
          <ul className="mt-4 space-y-2 text-sm text-gray-400">
            {[
              'Summaries and notes come from the spoken content of the transcript only.',
              'Every timestamp comes from a real transcript segment.',
              'Questions are practice questions with complete answers, not previous-year papers.',
              'If YouTube does not allow caption access, you can paste the transcript or upload SRT/VTT.',
            ].map((item) => (
              <li key={item} className="flex gap-2">
                <CheckCircleIcon className="h-5 w-5 text-green-400 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
          {history.length > 0 && (
            <div className="mt-6">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">Recent analyses</h3>
              <div className="space-y-2">
                {history.slice(0, 5).map((item) => (
                  <button
                    key={item.analysis_id}
                    type="button"
                    onClick={() => openAnalysis(item.analysis_id)}
                    className="w-full text-left rounded-xl border border-white/10 bg-black/10 px-4 py-3 hover:border-brand-400/40 transition"
                  >
                    <p className="text-sm text-white truncate">{item.video?.title || item.video?.url}</p>
                    <p className="text-xs text-gray-500">
                      {item.video?.channel_name || 'YouTube'} · {item.status.replace(/_/g, ' ')}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      );
    }

    if (working || analysis.status === 'failed' || analysis.status === 'needs_transcript') {
      return (
        <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6">
          <h2 className="text-lg font-semibold text-white">{video?.title || 'Preparing your study material'}</h2>
          <p className="text-sm text-gray-400 mt-1">{analysis.message || 'Working...'}</p>
          {working && (
            <div className="mt-4 h-2 rounded-full bg-white/10 overflow-hidden">
              <div className="h-2 rounded-full bg-brand-500 transition-all" style={{ width: `${analysis.progress || 0}%` }} />
            </div>
          )}
          <StatusSteps steps={analysis.steps} />

          {analysis.status === 'failed' && (
            <div className="mt-4 space-y-3">
              <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
                <ExclamationTriangleIcon className="h-5 w-5 shrink-0" />
                <span>{analysis.error || 'The analysis failed.'}</span>
              </div>
              <button type="button" onClick={retry} disabled={busy} className="btn btn-secondary disabled:opacity-50">
                Retry analysis
              </button>
            </div>
          )}

          {analysis.status === 'needs_transcript' && (
            <div className="mt-4 space-y-3">
              <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-3 text-sm text-yellow-100">
                {analysis.error || 'A transcript is needed for this video.'}
              </div>
              <Field label="Paste the transcript (text, SRT or VTT)">
                <textarea
                  value={rescueText}
                  onChange={(e) => setRescueText(e.target.value)}
                  rows={6}
                  placeholder="Paste the captions or lecture transcript here..."
                  className={inputClass}
                />
              </Field>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Format">
                  <select value={rescueFormat} onChange={(e) => setRescueFormat(e.target.value)} className={inputClass}>
                    <option value="auto">Detect automatically</option>
                    <option value="srt">SRT</option>
                    <option value="vtt">VTT</option>
                    <option value="text">Plain text</option>
                  </select>
                </Field>
                <Field label="Or upload SRT / VTT file">
                  <input
                    type="file"
                    accept=".srt,.vtt,text/vtt,text/plain"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      const reader = new FileReader();
                      reader.onload = () => {
                        setRescueText(String(reader.result || ''));
                        const lower = file.name.toLowerCase();
                        setRescueFormat(lower.endsWith('.vtt') ? 'vtt' : lower.endsWith('.srt') ? 'srt' : 'text');
                      };
                      reader.readAsText(file);
                    }}
                    className="mt-1 w-full text-xs text-gray-300"
                  />
                </Field>
              </div>
              <button
                type="button"
                onClick={submitRescueTranscript}
                disabled={rescueBusy || !rescueText.trim()}
                className="btn btn-primary disabled:opacity-50"
              >
                <SparklesIcon className="h-5 w-5" />
                {rescueBusy ? 'Saving...' : 'Analyze this transcript'}
              </button>
            </div>
          )}
        </div>
      );
    }

    return (
      <div id="video-analysis-panel" className="bg-white/[0.03] rounded-2xl border border-white/10 overflow-hidden">
        <div className="flex gap-1 overflow-x-auto border-b border-white/10 px-2 pt-2">
          {MAIN_TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`shrink-0 rounded-t-lg px-3 py-2 text-sm transition ${
                activeTab === tab.key
                  ? 'bg-brand-500/20 text-brand-200 border-b-2 border-brand-400'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="p-4 sm:p-5">
          {activeTab === 'summary' && (
            <div className="space-y-5">
              {!summary && <p className="text-sm text-gray-400">No summary is stored for this analysis.</p>}
              {summary?.short_summary && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-1">Short summary</h3>
                  <p className="text-sm text-gray-300 leading-relaxed">{summary.short_summary}</p>
                </section>
              )}
              {summary?.detailed_summary && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-1">Detailed summary</h3>
                  <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-line">{summary.detailed_summary}</p>
                </section>
              )}
              {summary?.main_concepts?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Main concepts</h3>
                  <div className="flex flex-wrap gap-2">
                    {summary.main_concepts.map((item) => (
                      <span key={item} className="rounded-full bg-brand-500/10 border border-brand-500/20 px-3 py-1 text-xs text-brand-200">
                        {item}
                      </span>
                    ))}
                  </div>
                </section>
              )}
              {summary?.definitions?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Important definitions</h3>
                  <dl className="space-y-2">
                    {summary.definitions.map((item) => (
                      <div key={item.term} className="rounded-xl bg-black/10 border border-white/10 p-3">
                        <dt className="text-sm font-medium text-white">{item.term}</dt>
                        <dd className="text-sm text-gray-400 mt-1">{item.meaning}</dd>
                      </div>
                    ))}
                  </dl>
                </section>
              )}
              {summary?.key_takeaways?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Key takeaways</h3>
                  <ul className="space-y-1.5 text-sm text-gray-300">
                    {summary.key_takeaways.map((item) => (
                      <li key={item} className="flex gap-2">
                        <CheckCircleIcon className="h-4 w-4 text-green-400 shrink-0 mt-0.5" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
              {summary?.topic_wise_explanation?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Topic-wise explanation</h3>
                  <div className="space-y-3">
                    {summary.topic_wise_explanation.map((item) => (
                      <div key={item.topic} className="rounded-xl bg-black/10 border border-white/10 p-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium text-white">{item.topic}</span>
                          {item.timestamp && (
                            <button
                              type="button"
                              onClick={() => seek(item.start_seconds)}
                              className="text-xs text-brand-300 hover:text-brand-200 underline"
                            >
                              {item.timestamp}
                            </button>
                          )}
                        </div>
                        <p className="text-sm text-gray-400 mt-1 leading-relaxed">{item.explanation}</p>
                      </div>
                    ))}
                  </div>
                </section>
              )}
              {summary?.external_knowledge_notes?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-yellow-300 mb-2">External knowledge (not from the video)</h3>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-yellow-100/80">
                    {summary.external_knowledge_notes.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              )}
            </div>
          )}

          {activeTab === 'notes' && (
            <div className="space-y-5">
              {!notes && <p className="text-sm text-gray-400">No notes are stored for this analysis.</p>}
              {notes?.chapters?.map((chapter) => (
                <section key={chapter.title} className="rounded-xl border border-white/10 bg-black/10 p-4">
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    {chapter.timestamp && (
                      <button
                        type="button"
                        onClick={() => seek(chapter.start_seconds)}
                        className="text-xs rounded-full bg-brand-500/10 border border-brand-500/20 px-2 py-0.5 text-brand-200 hover:bg-brand-500/20"
                      >
                        {chapter.timestamp}
                      </button>
                    )}
                    <h3 className="text-sm font-semibold text-white">{chapter.title}</h3>
                  </div>
                  <MarkdownLite text={chapter.content_markdown} />
                </section>
              ))}
              {notes?.formulas?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Formulas from the video</h3>
                  <div className="space-y-1 rounded-xl bg-black/10 border border-white/10 p-3 font-mono text-sm text-brand-100">
                    {notes.formulas.map((item) => <p key={item}>{item}</p>)}
                  </div>
                </section>
              )}
              {notes?.step_by_step?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Step-by-step explanations</h3>
                  <ol className="list-decimal pl-5 space-y-1 text-sm text-gray-300">
                    {notes.step_by_step.map((item) => <li key={item}>{item}</li>)}
                  </ol>
                </section>
              )}
              {notes?.examples?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Examples mentioned in the video</h3>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-gray-300">
                    {notes.examples.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              )}
              {notes?.exam_points?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Important exam points</h3>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-gray-300">
                    {notes.exam_points.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              )}
              {notes?.revision_notes?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">Revision notes</h3>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-gray-300">
                    {notes.revision_notes.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              )}
              {notes?.external_knowledge_notes?.length > 0 && (
                <section>
                  <h3 className="text-sm font-semibold text-yellow-300 mb-2">External knowledge (not from the video)</h3>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-yellow-100/80">
                    {notes.external_knowledge_notes.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              )}
            </div>
          )}

          {activeTab === 'questions' && (
            <div className="space-y-6">
              {questions.length === 0 && <p className="text-sm text-gray-400">No questions are stored yet.</p>}
              {Object.keys(questionsByType).map((type) => (
                <section key={type}>
                  <h3 className="text-sm font-semibold text-brand-300 mb-2">{TYPE_LABELS[type] || type}</h3>
                  <div className="space-y-2">
                    {questionsByType[type].map((item) => (
                      <details key={item.question_id} className="rounded-xl border border-white/10 bg-black/10 px-4 py-3">
                        <summary className="cursor-pointer text-sm text-white">
                          <span className="text-gray-500 mr-2">{item.question_id}</span>
                          {item.question}
                          <span className="ml-2 text-xs text-gray-500">({item.marks} mark{item.marks === 1 ? '' : 's'})</span>
                        </summary>
                        <div className="mt-3 space-y-2">
                          {item.options?.length > 0 && (
                            <ul className="space-y-1 text-sm text-gray-300">
                              {item.options.map((option) => <li key={option}>{option}</li>)}
                            </ul>
                          )}
                          <p className="text-xs uppercase tracking-wide text-gray-500">Answer</p>
                          <div className="whitespace-pre-wrap text-sm leading-relaxed text-gray-300">
                            {item.answer || 'This answer could not be generated.'}
                          </div>
                          <div className="flex flex-wrap items-center gap-3 text-xs text-gray-500">
                            <span>Topic: {item.topic}</span>
                            {item.source_timestamp && (
                              <button
                                type="button"
                                onClick={() => seek(item.source_start_seconds)}
                                className="text-brand-300 hover:text-brand-200 underline"
                              >
                                Watch at {item.source_timestamp}
                              </button>
                            )}
                          </div>
                        </div>
                      </details>
                    ))}
                  </div>
                </section>
              ))}
              <p className="text-xs text-gray-500">
                These are AI-generated practice questions from the transcript. They are not verified previous-year questions.
              </p>
            </div>
          )}

          {activeTab === 'ask' && (
            <div className="space-y-4">
              <div className="max-h-[26rem] overflow-y-auto space-y-3 pr-1">
                {chat.length === 0 && (
                  <div className="text-sm text-gray-400 space-y-2">
                    <p>Ask anything about this video. Answers use the transcript and show the timestamp of the evidence.</p>
                    <div className="flex flex-wrap gap-2">
                      {['What is the main topic of this lecture?', 'Generate 10 important questions from this lecture.'].map((sample) => (
                        <button
                          key={sample}
                          type="button"
                          onClick={() => setQuestion(sample)}
                          className="rounded-full border border-white/10 bg-black/10 px-3 py-1 text-xs text-gray-300 hover:border-brand-400/40"
                        >
                          {sample}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {chat.map((message, index) => (
                  <div
                    key={index}
                    className={`rounded-xl p-3 text-sm ${
                      message.role === 'user'
                        ? 'bg-brand-500/15 border border-brand-500/20 text-brand-50 ml-auto max-w-[90%]'
                        : 'bg-black/10 border border-white/10 text-gray-200'
                    }`}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
                    {message.sources?.length > 0 && (
                      <div className="mt-2 space-y-1 border-t border-white/10 pt-2">
                        <p className="text-xs text-gray-500">Evidence from the transcript</p>
                        {message.sources.map((source) => (
                          <button
                            key={`${source.segment_index}-${source.start_seconds}`}
                            type="button"
                            onClick={() => source.start_seconds != null && seek(source.start_seconds)}
                            className="block w-full text-left text-xs text-gray-400 hover:text-brand-200"
                          >
                            {source.timestamp && <span className="text-brand-300 mr-1">{source.timestamp}</span>}
                            “{source.text}”
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
                {chatBusy && <p className="text-xs text-brand-300 animate-pulse">Reading the transcript and writing an answer...</p>}
              </div>
              <form onSubmit={ask} className="space-y-2">
                <textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  rows={2}
                  maxLength={1000}
                  placeholder="Ask a question about this video..."
                  className={inputClass}
                />
                <div className="flex flex-wrap items-center gap-2">
                  <select value={chatLanguage} onChange={(e) => setChatLanguage(e.target.value)} className="rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-sm text-white">
                    {QUESTION_LANGUAGES.map((lang) => <option key={lang} value={lang}>{lang}</option>)}
                  </select>
                  <button type="submit" disabled={chatBusy || !question.trim()} className="btn btn-primary disabled:opacity-50">
                    <QuestionMarkCircleIcon className="h-5 w-5" />
                    Ask AI
                  </button>
                </div>
              </form>
            </div>
          )}

          {activeTab === 'exam' && (
            <div className="space-y-4">
              <p className="text-sm text-gray-400 leading-relaxed">
                Optional exam context. The analysis already uses your subject and topic. Add course, stream and
                semester here and generate exam-focused practice questions with the answer length you want.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Course">
                  <input value={course} onChange={(e) => setCourse(e.target.value)} className={inputClass} placeholder="e.g. B.Sc" />
                </Field>
                <Field label="Stream">
                  <input value={stream} onChange={(e) => setStream(e.target.value)} className={inputClass} placeholder="e.g. MPC" />
                </Field>
                <Field label="Semester">
                  <input value={semester} onChange={(e) => setSemester(e.target.value)} className={inputClass} placeholder="e.g. 3" />
                </Field>
                <Field label="Subject">
                  <input value={subject} onChange={(e) => setSubject(e.target.value)} className={inputClass} placeholder="e.g. Mathematics" />
                </Field>
                <Field label="Topic">
                  <input value={topic} onChange={(e) => setTopic(e.target.value)} className={inputClass} placeholder="e.g. Linear programming" />
                </Field>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                {Object.entries(regenCounts).map(([key, value]) => (
                  <Field key={key} label={TYPE_LABELS[key].split(' ')[0]}>
                    <input
                      type="number"
                      min={0}
                      max={10}
                      value={value}
                      onChange={(e) => setRegenCounts((prev) => ({ ...prev, [key]: Math.max(0, Math.min(10, Number(e.target.value) || 0)) }))}
                      className={inputClass}
                    />
                  </Field>
                ))}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Answer length and depth">
                  <select value={regenDepth} onChange={(e) => setRegenDepth(e.target.value)} className={inputClass}>
                    {DEPTHS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                  </select>
                </Field>
                <Field label="Output language">
                  <select value={regenLanguage} onChange={(e) => setRegenLanguage(e.target.value)} className={inputClass}>
                    {QUESTION_LANGUAGES.map((lang) => <option key={lang} value={lang}>{lang}</option>)}
                  </select>
                </Field>
              </div>
              <button
                type="button"
                onClick={regenerateQuestions}
                disabled={regenBusy}
                className="btn btn-primary disabled:opacity-50"
              >
                <SparklesIcon className="h-5 w-5" />
                {regenBusy ? 'Generating questions...' : 'Generate exam-focused questions'}
              </button>
              <p className="text-xs text-gray-500">
                Generated questions are practice questions. SmartPYQ marks them as AI-generated and never presents
                them as verified previous-year questions.
              </p>
            </div>
          )}

          {activeTab === 'export' && (
            <div className="space-y-4">
              <Field label="What do you want to export?">
                <select value={exportKind} onChange={(e) => setExportKind(e.target.value)} className={inputClass}>
                  {EXPORT_KINDS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </Field>
              <button type="button" onClick={exportPdf} disabled={exportBusy} className="btn btn-primary disabled:opacity-50">
                <DocumentArrowDownIcon className="h-5 w-5" />
                {exportBusy ? 'Building the PDF...' : 'Export PDF'}
              </button>
              <p className="text-xs text-gray-500">
                The PDF contains the source title and URL, timestamp references, numbered questions with complete
                answers and clean A4 margins.
              </p>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
      {/* LEFT PANEL */}
      <div className="lg:col-span-2 space-y-5 min-w-0">
        <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 sm:p-6 space-y-4">
          {initialMode === 'url' && (
            <Field label="YouTube video URL">
              <div className="flex gap-2 mt-1">
                <input
                  value={url}
                  onChange={(e) => {
                    setUrl(e.target.value);
                    if (preview) setPreview(null);
                  }}
                  onBlur={() => {
                    if (url.trim() && !preview && !previewBusy) loadPreview();
                  }}
                  placeholder="https://www.youtube.com/watch?v=..."
                  className="w-full rounded-lg bg-black/20 border border-white/10 px-3 py-2 text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-brand-400/60"
                />
                <button
                  type="button"
                  onClick={loadPreview}
                  disabled={previewBusy || !url.trim()}
                  className="shrink-0 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-gray-200 hover:border-brand-400/40 disabled:opacity-50"
                >
                  {previewBusy ? '...' : 'Load'}
                </button>
              </div>
              <span className="mt-1 block text-xs text-gray-500">
                Supports youtube.com/watch, youtu.be, /shorts/ and /live/ links.
              </span>
            </Field>
          )}

          {initialMode === 'transcript' && (
            <>
              <Field label="YouTube video URL (for the source link and timestamps)">
                <input
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://www.youtube.com/watch?v=..."
                  className={inputClass}
                />
              </Field>
              <Field label="Paste transcript text, SRT or VTT">
                <textarea
                  value={pastedTranscript}
                  onChange={(e) => setPastedTranscript(e.target.value)}
                  rows={8}
                  placeholder="Paste the lecture transcript or captions here..."
                  className={inputClass}
                />
              </Field>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Transcript format">
                  <select value={pastedFormat} onChange={(e) => setPastedFormat(e.target.value)} className={inputClass}>
                    <option value="auto">Detect automatically</option>
                    <option value="srt">SRT</option>
                    <option value="vtt">VTT</option>
                    <option value="text">Plain text</option>
                  </select>
                </Field>
                <Field label="Or upload SRT / VTT file">
                  <input type="file" accept=".srt,.vtt,text/vtt,text/plain" onChange={onTranscriptFile} className="mt-2 w-full text-xs text-gray-300" />
                </Field>
              </div>
            </>
          )}

          {initialMode === 'url' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Output language">
                  <select value={outputLanguage} onChange={(e) => setOutputLanguage(e.target.value)} className={inputClass}>
                    {OUTPUT_LANGUAGES.map((lang) => <option key={lang} value={lang}>{lang}</option>)}
                  </select>
                </Field>
                <Field label="Questions">
                  <select value={questionCount} onChange={(e) => setQuestionCount(Number(e.target.value))} className={inputClass}>
                    {[6, 8, 10, 12, 16, 20].map((n) => <option key={n} value={n}>{n} questions</option>)}
                  </select>
                </Field>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Subject (optional)">
                  <input value={subject} onChange={(e) => setSubject(e.target.value)} maxLength={120} placeholder="Mathematics" className={inputClass} />
                </Field>
                <Field label="Topic (optional)">
                  <input value={topic} onChange={(e) => setTopic(e.target.value)} maxLength={160} placeholder="Linear programming" className={inputClass} />
                </Field>
              </div>
              <Field label="Answer length and depth">
                <select value={depth} onChange={(e) => setDepth(e.target.value)} className={inputClass}>
                  {DEPTHS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </Field>
              <button
                type="button"
                onClick={() => setShowExamContext((v) => !v)}
                className="text-xs text-brand-300 hover:text-brand-200"
              >
                {showExamContext ? 'Hide course details' : 'Add course details (optional)'}
              </button>
              {showExamContext && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <Field label="Course">
                    <input value={course} onChange={(e) => setCourse(e.target.value)} className={inputClass} placeholder="B.Sc" />
                  </Field>
                  <Field label="Stream">
                    <input value={stream} onChange={(e) => setStream(e.target.value)} className={inputClass} placeholder="MPC" />
                  </Field>
                  <Field label="Semester">
                    <input value={semester} onChange={(e) => setSemester(e.target.value)} className={inputClass} placeholder="3" />
                  </Field>
                </div>
              )}
            </>
          )}

          {initialMode === 'transcript' && (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Output language">
                <select value={outputLanguage} onChange={(e) => setOutputLanguage(e.target.value)} className={inputClass}>
                  {OUTPUT_LANGUAGES.map((lang) => <option key={lang} value={lang}>{lang}</option>)}
                </select>
              </Field>
              <Field label="Subject (optional)">
                <input value={subject} onChange={(e) => setSubject(e.target.value)} className={inputClass} placeholder="Mathematics" />
              </Field>
            </div>
          )}

          <button
            type="button"
            onClick={analyzeFromForm}
            disabled={busy || !url.trim() || (mode === 'transcript' && !pastedTranscript.trim())}
            className="btn btn-primary w-full disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <SparklesIcon className="h-5 w-5" />
            {busy ? 'Starting...' : mode === 'transcript' ? 'Analyze Transcript' : 'Analyze Video'}
          </button>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
              <ExclamationTriangleIcon className="h-5 w-5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <p className="text-xs text-gray-500 leading-relaxed">
            SmartPYQ never downloads the video or audio file. A YouTube link is enough when its transcript can be
            accessed lawfully. If it cannot, you can paste the transcript or upload SRT/VTT.
          </p>
        </div>

        {/* Video information */}
        {previewInfo?.title && (
          <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5 space-y-4">
            <div className="flex gap-3">
              <img
                src={previewInfo.thumbnail_url}
                alt=""
                className="h-20 w-32 object-cover rounded-lg border border-white/10 shrink-0"
                loading="lazy"
              />
              <div className="min-w-0">
                <h2 className="text-sm font-semibold text-white line-clamp-2">{previewInfo.title}</h2>
                <p className="text-xs text-gray-400 mt-1">{previewInfo.channel_name || 'YouTube'}</p>
                <p className="text-xs text-gray-500 mt-1">
                  {previewInfo.duration ? `Duration ${previewInfo.duration}` : 'Duration not available'}
                  {previewInfo.language ? ` · Language ${previewInfo.language}` : ''}
                </p>
                <p className="text-xs mt-1">
                  {analysis?.video?.transcript_available ? (
                    <span className="text-green-300">Transcript available ({analysis.video.transcript_words} words)</span>
                  ) : (
                    <span className="text-gray-500">Transcript: checked when you click Analyze Video</span>
                  )}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={analyzeFromForm} disabled={busy} className="btn btn-primary disabled:opacity-50">
                <PlayIcon className="h-4 w-4" /> Analyze Video
              </button>
              <a
                href={previewInfo.watch_url || `https://www.youtube.com/watch?v=${previewInfo.video_id}`}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-secondary"
              >
                <ArrowTopRightOnSquareIcon className="h-4 w-4" /> Open on YouTube
              </a>
              <button
                type="button"
                onClick={() => {
                  setTranscriptOpen(true);
                  if (analysis?.status === 'completed' && !transcript) loadTranscript(analysis.analysis_id);
                }}
                className="btn btn-secondary"
              >
                <DocumentTextIcon className="h-4 w-4" /> View Transcript
              </button>
              <button type="button" onClick={selectTabForNotes} className="btn btn-secondary">
                <SparklesIcon className="h-4 w-4" /> Generate Notes
              </button>
            </div>
          </div>
        )}

        {/* Embedded player */}
        {embedSrc && (
          <div id="smartpyq-youtube-player" className="bg-white/[0.03] rounded-2xl border border-white/10 p-3">
            <div className="aspect-video w-full overflow-hidden rounded-xl bg-black">
              <iframe
                key={embedSrc}
                src={embedSrc}
                title={previewInfo?.title || 'YouTube video player'}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
                loading="lazy"
                className="h-full w-full"
              />
            </div>
            {seekTo > 0 && (
              <p className="mt-2 text-xs text-brand-300">Playing from {formatClock(seekTo)}</p>
            )}
          </div>
        )}

        {/* Topic navigation from verified transcript segments */}
        {topics.length > 0 && (
          <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5">
            <h3 className="text-sm font-semibold text-white mb-3">Topics in this video</h3>
            <ol className="space-y-2">
              {topics.map((item) => (
                <li key={`${item.start_seconds}-${item.title}`}>
                  <button
                    type="button"
                    onClick={() => item.start_seconds != null && seek(item.start_seconds)}
                    className="flex w-full items-center gap-2 text-left rounded-lg px-2 py-1.5 text-sm text-gray-300 hover:bg-white/5"
                  >
                    <span className="text-brand-300 font-mono text-xs shrink-0">{item.timestamp}</span>
                    <span className="truncate">{item.title}</span>
                  </button>
                </li>
              ))}
            </ol>
          </div>
        )}

        {/* Transcript */}
        {analysis?.video?.transcript_available && (
          <div className="bg-white/[0.03] rounded-2xl border border-white/10 p-5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-white">Transcript</h3>
              <button
                type="button"
                onClick={() => {
                  const next = !transcriptOpen;
                  setTranscriptOpen(next);
                  if (next && !transcript && analysis?.analysis_id) loadTranscript(analysis.analysis_id);
                }}
                className="text-xs text-brand-300 hover:text-brand-200"
              >
                {transcriptOpen ? 'Hide' : 'Show'}
              </button>
            </div>
            {transcriptOpen && (
              <div className="mt-3 max-h-72 overflow-y-auto space-y-2 pr-1">
                {transcriptLoading && <p className="text-xs text-gray-400">Loading transcript...</p>}
                {!transcriptLoading && transcript?.segments?.length === 0 && (
                  <p className="text-xs text-gray-400">The transcript has no segments.</p>
                )}
                {transcript?.segments?.map((segment) => (
                  <div key={segment.segment_index} className="text-xs leading-relaxed text-gray-300">
                    {segment.timestamp && (
                      <button
                        type="button"
                        onClick={() => seek(segment.start_seconds)}
                        className="mr-2 font-mono text-brand-300 hover:text-brand-200"
                      >
                        {segment.timestamp}
                      </button>
                    )}
                    {segment.text}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* MAIN PANEL */}
      <div className="lg:col-span-3 min-w-0">{renderMainTab()}</div>
    </div>
  );
};

export default YouTubeLearning;
