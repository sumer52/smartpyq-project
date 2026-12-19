import React, { Suspense, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  SparklesIcon,
  PaperAirplaneIcon,
  StopIcon,
  ArrowPathIcon,
  TrashIcon,
  DocumentArrowDownIcon,
  ArrowTopRightOnSquareIcon,
  ExclamationTriangleIcon,
} from '@heroicons/react/24/outline';
import { apiClient } from '../lib/api';
import { BACKEND_URL } from '../lib/backendUrl';

const ChatMarkdown = React.lazy(() => import('../components/chat/ChatMarkdown'));

const STREAM_TIMEOUT_MS = 120000;
// Conversation history is kept on this device so a reload or back-navigation
// restores the chat. It is not shared between users or devices.
const SESSION_KEY = 'smartpyq.assistant.session.v1';

const QUICK_ACTIONS = [
  { id: 'papers', label: 'Find Question Papers', prompt: 'Find question papers for my current academic context.' },
  { id: 'analyze', label: 'Analyze Previous-Year Papers', prompt: 'Analyze the available previous-year papers for this subject and show repeated questions.' },
  { id: 'repeats', label: 'Find Repeated Questions', prompt: 'Show the repeated questions for this subject with their source years.' },
  { id: 'important', label: 'Generate Important Questions', prompt: 'List the most important questions from the available papers, with short answers.' },
  { id: 'answers', label: 'Generate Exam Answers', prompt: 'Give 4-mark answers for the main questions. Keep each answer about one A4 page.' },
  { id: 'pdf', label: 'Create Study PDF', action: 'pdf' },
  { id: 'practice', label: 'Practice with AI', prompt: 'Ask me 5 questions from this subject, one at a time, and check my answers.' },
  { id: 'ask', label: 'Ask Any Academic Question', action: 'focus' },
];

const prettySemester = (value) => {
  const text = (value || '').toString();
  const match = text.match(/sem\s*([1-9])/i);
  return match ? `Semester ${match[1]}` : (text || 'Semester not set');
};

const formatTime = (stamp) => {
  try {
    return new Date(stamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch {
    return '';
  }
};

const uid = () => `${Date.now()}_${Math.floor(Math.random() * 100000)}`;

const loadSession = () => {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    const parsed = raw ? JSON.parse(raw) : null;
    return {
      messages: Array.isArray(parsed?.messages) ? parsed.messages : [],
      context: parsed?.context && typeof parsed.context === 'object' ? parsed.context : {},
    };
  } catch {
    return { messages: [], context: {} };
  }
};

const AssistantPage = () => {
  const initial = loadSession();
  const [messages, setMessages] = useState(initial.messages);
  const [context, setContext] = useState(initial.context);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [answersBusyId, setAnswersBusyId] = useState(null);
  const [reportBusy, setReportBusy] = useState(false);
  const [savingReport, setSavingReport] = useState(false);
  const [savedReport, setSavedReport] = useState(null);
  const [reportError, setReportError] = useState('');
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const abortRef = useRef(null);
  const stopRequestedRef = useRef(false);
  const sendingRef = useRef(false);

  useEffect(() => {
    const list = listRef.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messages]);

  // Persist the session after each settled update. The stream itself is
  // throttled, so this does not write on every token.
  useEffect(() => {
    try {
      localStorage.setItem(SESSION_KEY, JSON.stringify({ messages, context }));
    } catch {
      // Storage full or blocked: the chat still works in memory.
    }
  }, [messages, context]);

  useEffect(() => {
    inputRef.current?.focus({ preventScroll: true });
    return () => abortRef.current?.abort();
  }, []);

  const lastUserMessage = () => {
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      if (messages[i].type === 'user') return messages[i].content;
    }
    return '';
  };

  const updateBot = (id, patch) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...patch } : m)));
  };

  const send = (raw) => {
    const text = (raw || '').trim();
    if (!text || loading || sendingRef.current) return;
    const history = messages
      .filter((m) => m.type === 'user' || (m.type === 'assistant' && m.content && !m.isError))
      .slice(-8)
      .map((m) => ({ role: m.type === 'user' ? 'user' : 'assistant', content: m.content }));

    const botId = uid();
    setMessages((prev) => [
      ...prev,
      { id: uid(), type: 'user', content: text, timestamp: new Date().toISOString() },
      { id: botId, type: 'assistant', content: '', papers: [], timestamp: new Date().toISOString(), streaming: true },
    ]);
    setInput('');
    setLoading(true);
    sendingRef.current = true;
    stopRequestedRef.current = false;
    setReportError('');

    const controller = new AbortController();
    abortRef.current = controller;
    const watchdog = setTimeout(() => controller.abort(), STREAM_TIMEOUT_MS);
    let accumulated = '';
    let settled = false;
    // Throttle content updates so a long streamed answer does not re-render
    // the whole chat on every token and freeze the page.
    let contentFlushTimer = null;
    const flushContent = () => {
      contentFlushTimer = null;
      updateBot(botId, { content: accumulated, streaming: true });
    };
    const scheduleContentFlush = () => {
      if (contentFlushTimer === null) {
        contentFlushTimer = setTimeout(flushContent, 80);
      }
    };

    const finish = () => {
      if (settled) return;
      settled = true;
      clearTimeout(watchdog);
      sendingRef.current = false;
      setLoading(false);
    };

    const handleEvent = (event) => {
      if (event.type === 'context') {
        setContext(event.context || {});
      } else if (event.type === 'papers') {
        updateBot(botId, { papers: event.papers || [] });
      } else if (event.type === 'analysis') {
        updateBot(botId, { analysis: event.analysis || null });
      } else if (event.type === 'topics') {
        updateBot(botId, { topics: event.topics || null });
      } else if (event.type === 'content' && event.content) {
        accumulated += event.content;
        scheduleContentFlush();
      } else if (event.type === 'notice') {
        updateBot(botId, { notice: event.message || '' });
      } else if (event.type === 'error') {
        if (!accumulated) {
          accumulated = event.message || 'Something went wrong. Please try again.';
          updateBot(botId, { content: accumulated, streaming: false, isError: true, retryPrompt: text });
        } else {
          updateBot(botId, { isError: true, retryPrompt: text, notice: event.message || '' });
        }
      } else if (event.type === 'done') {
        if (contentFlushTimer !== null) {
          clearTimeout(contentFlushTimer);
          contentFlushTimer = null;
        }
        updateBot(botId, { content: accumulated, streaming: false });
        finish();
      }
    };

    const token = localStorage.getItem('auth_token') || localStorage.getItem('authToken');
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;

    fetch(`${BACKEND_URL}/api/v1/assistant/stream`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ message: text, context, history }),
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok || !response.body) {
          throw new Error(`assistant unavailable (HTTP ${response.status})`);
        }
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let sawDone = false;
        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.replace(/\r\n/g, '\n').split('\n\n');
          buffer = frames.pop() || '';
          for (const frame of frames) {
            for (const line of frame.split('\n')) {
              if (!line.startsWith('data:')) continue;
              try {
                const event = JSON.parse(line.slice(5).trim());
                if (event.type === 'done') sawDone = true;
                handleEvent(event);
              } catch {
                // Ignore malformed frames; one bad line must not kill the stream.
              }
            }
          }
        }
        if (contentFlushTimer !== null) {
          clearTimeout(contentFlushTimer);
          contentFlushTimer = null;
        }
        if (!sawDone) {
          updateBot(botId, {
            content: accumulated || 'The assistant ended the reply early. Please try again.',
            streaming: false,
            isError: !accumulated,
            retryPrompt: text,
          });
          finish();
        }
      })
      .catch((error) => {
        if (contentFlushTimer !== null) {
          clearTimeout(contentFlushTimer);
          contentFlushTimer = null;
        }
        if (error?.name === 'AbortError') {
          if (stopRequestedRef.current) {
            updateBot(botId, { content: accumulated || '_Stopped._', streaming: false });
          } else {
            updateBot(botId, {
              content: accumulated || 'The assistant took too long to respond. Please try again.',
              streaming: false,
              isError: !accumulated,
              retryPrompt: text,
            });
          }
        } else {
          updateBot(botId, {
            content: accumulated || 'The AI assistant could not be reached. Check your connection and try again.',
            streaming: false,
            isError: true,
            retryPrompt: text,
          });
        }
        finish();
      });
  };

  const stop = () => {
    stopRequestedRef.current = true;
    abortRef.current?.abort();
  };

  const retry = (text) => send(text);

  const clearChat = () => {
    abortRef.current?.abort();
    setMessages([]);
    setContext({});
    setReportError('');
    try {
      localStorage.removeItem(SESSION_KEY);
    } catch {
      // Ignore a blocked storage API.
    }
  };

  const handleQuickAction = (action) => {
    if (action.action === 'focus') {
      inputRef.current?.focus();
      return;
    }
    if (action.action === 'pdf') {
      downloadQuestionBank();
      return;
    }
    send(action.prompt);
  };

  const generateAnswers = async (message) => {
    const groups = message.analysis?.groups || [];
    if (!groups.length) {
      setReportError('Ask for repeated questions first, then generate answers.');
      return;
    }
    setAnswersBusyId(message.id);
    setReportError('');
    try {
      const questions = groups.slice(0, 5).map((group) => ({
        question: group.question,
        marks: group.members?.[0]?.marks || null,
      }));
      const result = await apiClient.generateAssistantAnswers({ questions, context });
      updateBot(message.id, {
        answers: result.answers || [],
        answerNote: result.message || '',
      });
    } catch (error) {
      setReportError(error?.message || 'Could not write the answers.');
    } finally {
      setAnswersBusyId(null);
    }
  };

  const downloadAnswerPdf = async (message) => {
    const question = lastUserMessage() || 'SmartPYQ study question';
    setReportBusy(true);
    setReportError('');
    try {
      await apiClient.downloadAssistantReport({
        title: 'SmartPYQ Study Report',
        context,
        questions: [{ question, answer: message.content, marks: context.marks || null }],
        notes: [
          'AI-generated study help. This is not an official university answer key.',
          'Verify important facts and calculations against your syllabus.',
        ],
      });
    } catch (error) {
      setReportError(error?.message || 'Could not build the PDF report.');
    } finally {
      setReportBusy(false);
    }
  };

  const downloadQuestionBank = async (mode = 'answers') => {
    const source = [...messages].reverse().find((m) => m.analysis?.groups?.length);
    if (!source) {
      setReportError('Ask for repeated questions first, then create the study PDF.');
      return;
    }
    setReportBusy(true);
    setReportError('');
    const titles = {
      answers: 'SmartPYQ Repeated Questions Report',
      questions: 'SmartPYQ Questions Only',
      analysis: 'SmartPYQ Previous-Year Analysis',
    };
    try {
      await apiClient.downloadAssistantReport({
        title: titles[mode] || titles.answers,
        mode,
        context,
        questions: source.analysis.groups.map((group) => {
          const written = (source.answers || []).find((a) => a.question === group.question);
          return {
            question: group.question,
            answer: written?.answer || '',
            marks: group.members?.[0]?.marks || null,
          };
        }),
        notes: [
          'Questions are taken from the available approved papers.',
          `Papers analysed: ${source.analysis.papers_analyzed || 0}.`,
          'Historical frequency does not predict a future exam question.',
        ],
      });
    } catch (error) {
      setReportError(error?.message || 'Could not build the PDF report.');
    } finally {
      setReportBusy(false);
    }
  };

  const saveReportLink = async () => {
    const source = [...messages].reverse().find((m) => m.analysis?.groups?.length);
    if (!source) {
      setReportError('Ask for repeated questions first, then save the report.');
      return;
    }
    setSavingReport(true);
    setReportError('');
    setSavedReport(null);
    try {
      const job = await apiClient.createAssistantReportJob({
        title: 'SmartPYQ Repeated Questions Report',
        context,
        questions: source.analysis.groups.map((group) => {
          const written = (source.answers || []).find((a) => a.question === group.question);
          return {
            question: group.question,
            answer: written?.answer || '',
            marks: group.members?.[0]?.marks || null,
          };
        }),
        notes: [
          'Questions are taken from the available approved papers.',
          `Papers analysed: ${source.analysis.papers_analyzed || 0}.`,
          'Historical frequency does not predict a future exam question.',
        ],
      });
      for (let attempt = 0; attempt < 40; attempt += 1) {
        const status = await apiClient.getAssistantReportJob(job.job_id);
        if (status.status === 'completed' && status.download) {
          const url = status.download.url.startsWith('http')
            ? status.download.url
            : `${BACKEND_URL}${status.download.url}`;
          setSavedReport({ url, expiresAt: status.download.expires_at });
          return;
        }
        if (status.status === 'failed') {
          throw new Error(status.error || 'Could not save this report.');
        }
        await new Promise((resolve) => { setTimeout(resolve, 2500); });
      }
      throw new Error('The report is still being built. Please try again in a moment.');
    } catch (error) {
      setReportError(error?.message || 'Could not save the report.');
    } finally {
      setSavingReport(false);
    }
  };

  const downloadPaper = async (paper) => {
    setReportError('');
    try {
      await apiClient.authorizePaperDownload(paper.id);
    } catch (error) {
      setReportError(error?.message || 'Could not download this paper.');
    }
  };

  const onKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  };

  const contextChips = [
    ['Subject', context.subject],
    ['Semester', context.semester ? prettySemester(context.semester) : null],
    ['Year', context.year],
    ['Stream', context.stream],
  ].filter(([, value]) => value);

  return (
    <div className="min-h-screen bg-white/5">
      <header className="border-b border-white/10 bg-white/5">
        <div className="mx-auto max-w-5xl px-4 py-5 sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
                <SparklesIcon className="h-6 w-6 text-brand-400" aria-hidden="true" />
                AI Study Assistant
              </h1>
              <p className="mt-1 text-sm text-gray-400">
                Ask for papers, repeated questions, exam answers or a study PDF.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={clearChat} className="btn btn-sm btn-ghost">
                <TrashIcon className="h-4 w-4" aria-hidden="true" /> New chat
              </button>
              <button
                type="button"
                onClick={() => downloadQuestionBank('answers')}
                disabled={reportBusy}
                className="btn btn-sm btn-secondary disabled:opacity-50"
              >
                <DocumentArrowDownIcon className="h-4 w-4" aria-hidden="true" />
                {reportBusy ? 'Building PDF…' : 'Study PDF'}
              </button>
              <button
                type="button"
                onClick={() => downloadQuestionBank('questions')}
                disabled={reportBusy}
                className="btn btn-sm btn-ghost disabled:opacity-50"
              >
                Questions only
              </button>
              <button
                type="button"
                onClick={() => downloadQuestionBank('analysis')}
                disabled={reportBusy}
                className="btn btn-sm btn-ghost disabled:opacity-50"
              >
                Analysis PDF
              </button>
              <button
                type="button"
                onClick={saveReportLink}
                disabled={savingReport}
                className="btn btn-sm btn-secondary disabled:opacity-50"
              >
                <ArrowTopRightOnSquareIcon className="h-4 w-4" aria-hidden="true" />
                {savingReport ? 'Saving…' : 'Save report link'}
              </button>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-gray-400">Context:</span>
            {contextChips.length === 0 ? (
              <span className="text-xs text-gray-500">Not set yet — say it in a message.</span>
            ) : (
              contextChips.map(([label, value]) => (
                <span
                  key={label}
                  className="rounded-full border border-brand-500/30 bg-brand-500/10 px-2.5 py-1 text-xs text-brand-200"
                >
                  {label}: {value}
                </span>
              ))
            )}
          </div>
          {reportError && (
            <p role="alert" className="mt-2 text-sm text-red-300">{reportError}</p>
          )}
          {savedReport && (
            <p className="mt-2 text-sm text-green-300">
              Report saved.{' '}
              <a
                href={savedReport.url}
                target="_blank"
                rel="noopener noreferrer"
                className="underline hover:text-white"
              >
                Download it here
              </a>
              {' '}— the link is private and time-limited.
            </p>
          )}
        </div>
      </header>

      <div className="mx-auto max-w-5xl px-4 py-5 pb-24 sm:px-6 md:pb-5">
        <div className="grid gap-5 lg:grid-cols-[1fr_260px]">
          <section className="overflow-hidden rounded-2xl border border-white/10 bg-[#082f33]">
            <div
              ref={listRef}
              className="h-[min(40vh,620px)] space-y-4 overflow-y-auto p-4 sm:h-[min(62vh,620px)] sm:p-5"
              role="log"
              aria-live="polite"
              aria-label="AI assistant conversation"
            >
              {messages.length === 0 && (
                <div className="flex h-full flex-col items-center justify-center px-3 text-center">
                  <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-brand-500/30 bg-brand-500/15">
                    <SparklesIcon className="h-6 w-6 text-brand-300" aria-hidden="true" />
                  </div>
                  <p className="text-sm font-semibold text-white">What do you want to do?</p>
                  <p className="mt-1 max-w-sm text-xs text-gray-400">
                    Say what you need in your own words. For example: “Show me Physics papers for Semester 6”.
                  </p>
                </div>
              )}

              <AnimatePresence initial={false}>
                {messages.map((message) => (
                  <motion.div
                    key={message.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.2 }}
                    className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div className={`max-w-[92%] sm:max-w-[85%] ${message.type === 'user' ? 'items-end' : ''}`}>
                      <div
                        className={`rounded-2xl px-4 py-3 text-sm ${
                          message.type === 'user'
                            ? 'bg-brand-600 text-white'
                            : message.isError
                              ? 'border border-red-400/40 bg-red-500/15 text-red-100'
                              : 'border border-white/10 bg-white/10 text-white'
                        }`}
                      >
                        {message.type === 'user' ? (
                          <p className="whitespace-pre-wrap">{message.content}</p>
                        ) : message.isError ? (
                          <p className="flex items-start gap-2">
                            <ExclamationTriangleIcon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                            <span className="whitespace-pre-wrap">{message.content}</span>
                          </p>
                        ) : message.content ? (
                          <Suspense fallback={<p className="whitespace-pre-wrap">{message.content}</p>}>
                            <ChatMarkdown content={message.content} />
                          </Suspense>
                        ) : (
                          <span className="inline-flex items-center gap-2 text-gray-300">
                            <span className="h-2 w-2 animate-pulse rounded-full bg-brand-400" />
                            Searching the library…
                          </span>
                        )}
                        {message.streaming && (
                          <span className="ml-1 inline-block h-4 w-1.5 animate-pulse bg-current align-middle" aria-hidden="true" />
                        )}
                        {message.notice && (
                          <p className="mt-2 text-xs text-gray-400">{message.notice}</p>
                        )}
                      </div>

                      {/* Paper cards */}
                      {message.papers?.length > 0 && (
                        <div className="mt-3 grid gap-2 sm:grid-cols-2">
                          {message.papers.map((paper) => (
                            <div key={paper.id} className="rounded-xl border border-white/10 bg-white/5 p-3">
                              <Link to={paper.preview_url || `/paper/${paper.id}`} className="font-medium text-white hover:text-brand-200">
                                {paper.title}
                              </Link>
                              <p className="mt-1 text-xs text-gray-400">
                                {paper.subject} · {paper.year} · {prettySemester(paper.semester)}
                              </p>
                              <p className="text-xs text-gray-500">
                                {paper.university || 'University not set'}
                              </p>
                              <div className="mt-2 flex flex-wrap gap-2">
                                <Link
                                  to={paper.preview_url || `/paper/${paper.id}`}
                                  className="btn btn-xs btn-ghost"
                                >
                                  <ArrowTopRightOnSquareIcon className="h-3.5 w-3.5" aria-hidden="true" /> Preview
                                </Link>
                                {paper.has_file && (
                                  <button
                                    type="button"
                                    onClick={() => downloadPaper(paper)}
                                    className="btn btn-xs btn-primary"
                                  >
                                    <DocumentArrowDownIcon className="h-3.5 w-3.5" aria-hidden="true" /> Download
                                  </button>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Repeated-question groups */}
                      {message.analysis?.groups?.length > 0 && (
                        <div className="mt-3 rounded-xl border border-white/10 bg-white/5 p-3">
                          <p className="text-xs font-semibold text-white">
                            Repeated questions · {message.analysis.papers_analyzed} paper(s) analysed
                          </p>
                          <ul className="mt-2 space-y-2">
                            {message.analysis.groups.slice(0, 5).map((group, index) => (
                              <li key={`${group.id || index}`} className="text-xs text-gray-300">
                                <span className="text-white">{index + 1}. {group.question}</span>
                                <span className="ml-1 text-gray-500">
                                  ({group.distinct_papers} papers, years: {(group.years || []).join(', ') || 'unknown'})
                                </span>
                              </li>
                            ))}
                          </ul>
                          <div className="mt-3 flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => generateAnswers(message)}
                              disabled={answersBusyId === message.id}
                              className="btn btn-xs btn-secondary disabled:opacity-50"
                            >
                              {answersBusyId === message.id ? 'Writing answers…' : 'Generate 5 answers'}
                            </button>
                            {message.answerNote && (
                              <span className="text-xs text-gray-400">{message.answerNote}</span>
                            )}
                          </div>
                          {message.answers?.length > 0 && (
                            <ul className="mt-2 space-y-2">
                              {message.answers.map((item, index) => (
                                <li key={index} className="rounded-lg border border-white/10 bg-black/20 p-2 text-xs text-gray-200">
                                  <p className="font-medium text-white">{item.question}</p>
                                  {item.answer ? (
                                    <p className="mt-1 whitespace-pre-wrap text-gray-300">{item.answer}</p>
                                  ) : (
                                    <p className="mt-1 text-red-300">{item.error || 'No answer.'}</p>
                                  )}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}

                      {message.type === 'assistant' && !message.streaming && (
                        <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-gray-400">
                          <span>{formatTime(message.timestamp)}</span>
                          {message.content && !message.isError && (
                            <button
                              type="button"
                              onClick={() => downloadAnswerPdf(message)}
                              disabled={reportBusy}
                              className="inline-flex items-center gap-1 hover:text-white disabled:opacity-50"
                            >
                              <DocumentArrowDownIcon className="h-3.5 w-3.5" aria-hidden="true" /> Download answer as PDF
                            </button>
                          )}
                          {message.retryPrompt && (
                            <button
                              type="button"
                              onClick={() => retry(message.retryPrompt)}
                              disabled={loading}
                              className="inline-flex items-center gap-1 text-red-300 hover:text-white disabled:opacity-50"
                            >
                              <ArrowPathIcon className="h-3.5 w-3.5" aria-hidden="true" /> Try again
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>

            <div className="border-t border-white/10 p-3 sm:p-4">
              <div className="flex items-end gap-2">
                <label htmlFor="assistant-message" className="sr-only">Message the AI assistant</label>
                <textarea
                  id="assistant-message"
                  ref={inputRef}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={onKeyDown}
                  placeholder="Ask anything — e.g. Show me Physics papers for Semester 6"
                  rows={1}
                  className="min-h-[48px] w-full resize-none rounded-xl border border-white/15 bg-white/5 px-3 py-3 text-sm text-white placeholder-gray-500 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                  style={{ maxHeight: '160px' }}
                />
                {loading ? (
                  <button type="button" onClick={stop} className="btn btn-danger btn-icon h-12 w-12 shrink-0" aria-label="Stop generating">
                    <StopIcon className="h-5 w-5" aria-hidden="true" />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => send(input)}
                    disabled={!input.trim()}
                    className="btn btn-primary btn-icon h-12 w-12 shrink-0 disabled:opacity-50"
                    aria-label="Send message"
                  >
                    <PaperAirplaneIcon className="h-5 w-5" aria-hidden="true" />
                  </button>
                )}
              </div>
              <p className="mt-2 text-center text-[11px] text-gray-500">
                Answers are AI-generated study help. Verify important information. Enter to send, Shift+Enter for a new line.
              </p>
            </div>
          </section>

          <aside className="space-y-3">
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4">
              <h2 className="text-sm font-semibold text-white">Quick actions</h2>
              <div className="mt-2 grid gap-1.5">
                {QUICK_ACTIONS.map((action) => (
                  <button
                    key={action.id}
                    type="button"
                    onClick={() => handleQuickAction(action)}
                    disabled={loading && action.action !== 'focus'}
                    className="rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-left text-xs font-medium text-gray-100 hover:border-brand-500/50 hover:bg-brand-500/10 disabled:opacity-50"
                  >
                    {action.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-linear-to-br from-brand-600/30 to-accent-600/20 p-4 text-xs text-gray-200">
              <p className="font-semibold text-white">Tip</p>
              <p className="mt-1">
                Say the subject, semester and year together. Example: “Physics Semester 6 2025 paper”.
              </p>
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
};

export default AssistantPage;
