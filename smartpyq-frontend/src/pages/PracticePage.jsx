import { paperStudyPrompt } from '../lib/studyLinks';
import StudyCallout from '../components/chat/StudyCallout';
import React, { useState, useEffect, useRef, Suspense } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Link, useSearchParams } from 'react-router-dom';
import api from '../lib/api';
import { listLocalPractice, recordLocalPractice } from '../lib/practiceHistory';
import { Counter } from '../components/ui/Loaders';
import { Button } from '@/components/ui/button';
import { lazyWithRetry } from '../lib/lazyWithRetry';
const AnswerView = lazyWithRetry(() => import('../components/AnswerView'));
import { EASE } from '../lib/motion';
import { EmptyState, ErrorState, LoadingState } from '../components/feedback/States';

const PracticePage = () => {
  const [questions, setQuestions] = useState([]);
  const [allQuestions, setAllQuestions] = useState([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [showAnswer, setShowAnswer] = useState(false);
  const [userAnswer, setUserAnswer] = useState('');
  const [history, setHistory] = useState(() => api.isAuthenticated() ? [] : listLocalPractice());
  const [searchParams] = useSearchParams();
  const subjectParam = searchParams.get('subject') || '';
  const [subjectFilter, setSubjectFilter] = useState(subjectParam);
  const [semesterFilter, setSemesterFilter] = useState('');
  // Teacher answer (Exam Practice Mode): fetched from the question detail API
  // when the answer is revealed. Local fallback questions keep their built-in
  // answer string; backend questions render via <AnswerView> in the teacher's
  // original format (text / image / pdf).
  const [answerDetail, setAnswerDetail] = useState(null);
  const [answerLoading, setAnswerLoading] = useState(false);
  // Load outcome: a failed question fetch must say so (with a retry) instead of
  // spinning, and a silent fallback to the built-in bank is announced.
  const [loadError, setLoadError] = useState('');
  const [usingFallback, setUsingFallback] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  // PYQ Analysis Dashboard integration: ?papers=1,2,3 restricts practice to
  // the analyzed papers (most-repeated first); &q=<id> deep-links a question.
  // ?subject=... opens practice filtered to one subject.
  const papersParam = searchParams.get('papers');
  const focusQuestionId = searchParams.get('q') ? Number(searchParams.get('q')) : null;

  useEffect(() => {
    // `cancelled` stops a slower earlier load (e.g. the previous ?papers= value)
    // from overwriting the newer result when the effect re-runs.
    let cancelled = false;
    // Load local practice questions from question bank
    const loadQuestions = async () => {
      setLoading(true);
      setCurrentIdx(0); setShowAnswer(false); setUserAnswer('');
      setLoadError('');
      setUsingFallback(false);
      let loadedFromPapers = false;
      if (papersParam) {
        try {
          const qs = await api.getQuestions({ paper_ids: papersParam, limit: 300 });
          if (cancelled) return;
          const sourceIds = new Set(papersParam.split(',').map(id => id.trim()));
          const scoped = Array.isArray(qs) ? qs.filter(q => sourceIds.has(String(q.paper_id))) : [];
          if (scoped.length > 0) {
            const sorted = [...scoped].sort((a, b) => (b.frequency || 1) - (a.frequency || 1));
            setAllQuestions(sorted);
            setQuestions(sorted);
            if (focusQuestionId) {
              const idx = sorted.findIndex(q => q.id === focusQuestionId);
              if (idx >= 0) setCurrentIdx(idx);
            }
            loadedFromPapers = true;
          }
        } catch (e) { if (!cancelled) setLoadError('Selected paper questions could not be loaded. Retry, or choose General practice explicitly.'); }
        if (!loadedFromPapers && !cancelled) { setAllQuestions([]); setQuestions([]); if (!cancelled) setUsingFallback(false); }
        if (cancelled) return;
      }
      if (!papersParam && !loadedFromPapers) {
        try {
          // Try backend first
          const qs = await api.getQuestions({ limit: 200 });
          if (cancelled) return;
          if (Array.isArray(qs) && qs.length > 0) {
            setAllQuestions(qs);
            setQuestions(qs);
          } else {
            throw new Error('No backend questions');
          }
        } catch (e) {
          if (cancelled) return;
          if (import.meta.env.DEV) console.warn('[practice] question library unreachable, using the built-in set:', e?.message);
          // Only download the built-in bank when the live library has no questions.
          let practiceQuestions;
          try { ({ default: practiceQuestions } = await import('../data/practiceQuestions.json')); }
          catch {
            if (!cancelled) {
              setAllQuestions([]); setQuestions([]);
              setLoadError('The built-in practice set could not be loaded. Please retry.');
              setLoading(false);
            }
            return;
          }
          if (cancelled) return;
          setUsingFallback(true);
          // Fall back to local question bank
          const localQs = [];
          let qNum = 1;
          for (const [subject, topics] of Object.entries(practiceQuestions)) {
            for (const [topic, qs] of Object.entries(topics)) {
              for (const q of qs) {
                localQs.push({
                  id: 'local_' + qNum,
                  question_text: q.q,
                  subject: subject,
                  topic: topic,
                  question_number: qNum,
                  answer: q.a,
                  marks: null,
                  question_type: null,
                  paper_id: null
                });
                qNum++;
              }
            }
          }
          setAllQuestions(localQs);
          setQuestions(localQs);
          if (localQs.length === 0) {
            setLoadError('No practice questions could be loaded. Please try again in a moment.');
          }
        }
      }
      // Practice history is account-scoped. Without a token the call always
      // returns 401, so skip it and render the empty history state.
      if (!api.isAuthenticated()) {
        setHistory(listLocalPractice());
      } else {
        try {
          const hist = await api.getPracticeHistory();
          setHistory(hist || []);
        } catch (e) {
          if (cancelled) return;
          setHistory([]);
        }
      }
      if (cancelled) return;
      setLoading(false);
    };
    loadQuestions();
    return () => { cancelled = true; };
  }, [papersParam, focusQuestionId, reloadKey]);

  // Build filter options
  const subjects = [...new Set(allQuestions.map(q => q.subject).filter(Boolean))];

  // Get semester from paper mapping (questions have paper_id, papers have semester)
  const [semesterMap, setSemesterMap] = useState({});
  useEffect(() => {
    if (allQuestions.length === 0) return;
    const paperIds = [...new Set(allQuestions.map(q => q.paper_id).filter(Boolean))];
    // Extract semester info from question context or use a simple heuristic
    // Since questions don't have semester directly, we'll group by what we know
  }, [allQuestions]);

  const handleFilter = (subject) => {
    setSubjectFilter(subject);
    setCurrentIdx(0);
    setShowAnswer(false);
    setUserAnswer('');
    if (subject) {
      setQuestions(allQuestions.filter(q => q.subject === subject));
    } else {
      setQuestions(allQuestions);
    }
  };

  // A ?subject= link from Home, Papers or AI Analysis opens that subject first.
  useEffect(() => {
    if (!subjectParam || allQuestions.length === 0) return;
    setSubjectFilter(subjectParam);
    setQuestions(allQuestions.filter((q) => q.subject === subjectParam));
    setCurrentIdx(0);
  }, [subjectParam, allQuestions]);

  const current = questions[currentIdx];
  const currentId = current ? current.id : null;

  // The id of the question on screen as of the latest committed render. Async
  // answer callbacks compare against this to detect that their question has
  // navigated away. The effect also resets all answer state per question —
  // a slow fetch must never display question X's answer under question Y.
  const answerReqRef = useRef(null);
  const currentIdRef = useRef(null);
  useEffect(() => {
    currentIdRef.current = currentId;
    answerReqRef.current = null;
    setAnswerDetail(null);
    setAnswerLoading(false);
  }, [currentId]);

  const handleRevealAnswer = async () => {
    // AnimatePresence keeps the previous question's card mounted during its
    // exit animation — its handlers still fire on click. Ignore any reveal
    // from a card whose question is no longer the one on screen.
    if (currentIdRef.current !== current?.id) return;
    setShowAnswer(true);
    if (typeof current.id === 'number' && !current.answer && !answerDetail) {
      const qid = current.id;
      answerReqRef.current = qid;
      setAnswerLoading(true);
      try {
        const detail = await api.request(`/api/v1/analysis/questions/${qid}/detail`);
        if (currentIdRef.current === qid) setAnswerDetail(detail || null);
      } catch (e) {
        if (currentIdRef.current === qid) setAnswerDetail(null);
      } finally {
        if (currentIdRef.current === qid) setAnswerLoading(false);
      }
    }
  };

  const handlePractice = async (status) => {
    if (!current) return;
    // Record the attempt locally first so anonymous visitors keep full
    // practice functionality; the server sync is best-effort (guests get 401).
    const record = { question_id: typeof current.id === 'number' ? 'db:' + current.id : current.id, status, question_text: current.question_text, subject: current.subject };
    if (!api.isAuthenticated()) {
      recordLocalPractice(record);
      setHistory(prev => [{ ...record, created_at: new Date().toISOString() }, ...prev.filter(item => String(item.question_id) !== String(record.question_id))]);
    } else {
      setHistory(prev => [...prev, { ...record, created_at: new Date().toISOString() }]);
    }
    setShowAnswer(false);
    setUserAnswer('');
    if (currentIdx < questions.length - 1) {
      setCurrentIdx(currentIdx + 1);
    }
    try {
      if (api.isAuthenticated() && typeof current.id === 'number') { const attempt = await api.startPractice(current.id); if (attempt?.id && status === 'reviewed') await api.updatePractice(attempt.id, 'reviewed'); }
    } catch (err) { /* anonymous users have no server-side history — fine */ }
  };

  const stats = {
    total: allQuestions.length,
    reviewed: history.filter(h => h.status === 'reviewed').length,
    needsPractice: history.filter(h => h.status === 'attempted').length,
  };

  if (loading) {
    return (
      <div className="min-h-screen">
        <div className="max-w-4xl mx-auto px-4 py-8">
          <h1 className="text-3xl font-bold text-white mb-2">Exam Practice Mode</h1>
          <p className="text-gray-400 mb-8">Sharpen your preparation by practicing with real questions extracted from previous year examinations.</p>
          <LoadingState
            label="Loading questions…"
            hint="Fetching extracted questions from the paper library"
            rows={3}
          />
        </div>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="min-h-screen">
        <div className="max-w-4xl mx-auto px-4 py-8">
          <h1 className="text-3xl font-bold text-white mb-2">Exam Practice Mode</h1>
          <p className="text-gray-400 mb-8">Sharpen your preparation by practicing with real questions extracted from previous year examinations.</p>
          <ErrorState
            message={loadError}
            onRetry={() => setReloadKey((n) => n + 1)}
          />
          {papersParam && <Link to="/practice" className="btn btn-secondary mt-4">Open general practice instead</Link>}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <div className="max-w-4xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-white mb-2">Exam Practice Mode</h1>
          <p className="text-gray-400">Sharpen your preparation by practicing with real questions extracted from previous year examinations.</p>
        </div>

        <StudyCallout title="Practice with the AI assistant" description="Review questions one at a time, ask for explanations and continue at your own pace." mode="practice" prompt={papersParam ? paperStudyPrompt("Practice", papersParam) : subjectFilter ? "Practice " + subjectFilter : ""} label="Practice in AI chat" />
        {papersParam && (
          <div className="bg-brand-500/10 border border-brand-500/30 text-brand-200 rounded-xl p-4 text-sm mb-6">
            Practicing questions from your {papersParam.split(',').length} analyzed paper{papersParam.split(',').length > 1 ? 's' : ''} — most repeated questions first.
          </div>
        )}

        {usingFallback && (
          <div role="status" className="bg-amber-500/10 border border-amber-500/30 text-amber-200 rounded-xl p-4 text-sm mb-6">
            Showing the built-in practice set — not verified PYQs. No live extracted questions were available.
          </div>
        )}

        {allQuestions.length === 0 ? (
          <EmptyState
            title="No questions available for practice yet"
            message="Run a paper analysis first to extract questions that you can practice with here."
          />
        ) : (
          <>
            {/* Stats Bar */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4 mb-6">
              {[ 
                { val: stats.total, label: 'Total Questions', color: 'text-white' },
                { val: stats.reviewed, label: 'Reviewed', color: 'text-green-400' },
                { val: stats.needsPractice, label: 'Needs Practice', color: 'text-orange-400' },
              ].map((s, i) => (
                <div key={i} className="bg-white/5 rounded-xl border border-white/10 p-4 text-center">
                  <p className={`text-2xl font-bold ${s.color}`}><Counter value={s.val} /></p>
                  <p className="text-xs text-gray-400 mt-1">{s.label}</p>
                </div>
              ))}
            </div>

            {/* Subject Filter */}
            <div className="flex flex-wrap gap-2 mb-6">
              <button onClick={() => handleFilter('')}
                className={`touch-target text-xs px-3 py-1.5 rounded-full border transition-colors ${!subjectFilter ? 'bg-brand-600 text-white border-brand-500' : 'bg-white/5 text-gray-400 border-white/10 hover:bg-white/10'}`}>
                All ({allQuestions.length})
              </button>
              {subjects.map(s => {
                const count = allQuestions.filter(q => q.subject === s).length;
                return (
                  <button key={s} onClick={() => handleFilter(s)}
                    className={`touch-target text-xs px-3 py-1.5 rounded-full border transition-colors ${subjectFilter === s ? 'bg-brand-600 text-white border-brand-500' : 'bg-white/5 text-gray-400 border-white/10 hover:bg-white/10'}`}>
                    {s} ({count})
                  </button>
                );
              })}
            </div>

            {questions.length === 0 ? (
              <div className="text-center py-12 bg-white/5 rounded-2xl border border-white/10">
                <p className="text-gray-400">No questions found for this subject.</p>
              </div>
            ) : (
              <>
                <div className="text-center mb-6">
                  <span className="text-gray-400 text-sm">Question {currentIdx + 1} of {questions.length}</span>
                  <div className="w-full bg-white/10 rounded-full h-2 mt-2">
                    <div className="bg-brand-500 h-2 rounded-full transition-all" style={{width: ((currentIdx + 1) / questions.length * 100) + '%'}}></div>
                  </div>
                </div>

                {current && (
                  <AnimatePresence mode="popLayout" initial={false}>
                  <motion.div key={current.id} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.25, ease: EASE }}
                    className="bg-white/5 backdrop-blur-xl rounded-2xl border border-white/10 p-8 mb-6">
                    <div className="flex items-center gap-2 mb-4">
                      <span className="bg-brand-500/20 text-brand-400 text-xs px-2 py-1 rounded">Q{current.question_number || currentIdx + 1}</span>
                      <span className="bg-white/10 text-gray-400 text-xs px-2 py-1 rounded">{current.subject}</span>
                      {current.marks && <span className="bg-white/10 text-gray-400 text-xs px-2 py-1 rounded">{current.marks} marks</span>}
                      {current.question_type && <span className="bg-white/10 text-gray-400 text-xs px-2 py-1 rounded">{current.question_type}</span>}
                      {current.frequency > 1 && <span className="bg-orange-500/20 text-orange-300 text-xs px-2 py-1 rounded">repeated {current.frequency}×</span>}
                    </div>
                    <p className="text-white text-lg font-medium mb-6">{current.question_text}</p>

                    {showAnswer ? (
                      <div className="space-y-4">
                        {current.answer ? (
                          <div className="bg-green-500/10 border border-green-500/20 rounded-xl p-4">
                            <p className="text-green-400 text-xs font-semibold mb-2">ANSWER</p>
                            <p className="text-white text-sm leading-relaxed">{current.answer}</p>
                          </div>
                        ) : typeof current.id === 'number' ? (
                          answerLoading ? (
                            <div className="bg-green-500/10 border border-green-500/20 rounded-xl p-4 flex items-center gap-3">
                              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-green-400"></div>
                              <p className="text-green-300 text-sm">Loading answer…</p>
                            </div>
                          ) : (
                            <Suspense fallback={<p role="status" className="text-green-300 text-sm">Loading answer viewer…</p>}>
                              <AnswerView answer={answerDetail} answerUrl={api.answerFileUrl(current.id)} />
                            </Suspense>
                          )
                        ) : null}
                        <a className="touch-target text-sm text-brand-300 underline mb-3" href={'/ai?prompt=' + encodeURIComponent('Provide an exam-ready model answer, with reasoning and marks-appropriate detail, for: ' + current.question_text)}>Ask AI for a model answer (not teacher-verified)</a>
                        <textarea value={userAnswer} onChange={(e) => setUserAnswer(e.target.value)}
                          placeholder="Write your own answer here to test your understanding..."
                          className="w-full h-32 bg-white/5 border border-white/10 rounded-xl p-4 text-white placeholder-gray-500 focus:outline-hidden focus:border-brand-500 resize-none" />
                        <div className="flex flex-col sm:flex-row gap-3">
                          <Button onClick={() => handlePractice('reviewed')} size="sm"
                            className="flex-1">I Knew This</Button>
                          <Button onClick={() => handlePractice('attempted')} size="sm"
                            className="flex-1 bg-linear-to-b from-orange-600 to-orange-700 shadow-none hover:from-orange-500 hover:to-orange-600">Needs Practice</Button>
                        </div>
                      </div>
                    ) : (
                      <Button onClick={handleRevealAnswer} variant="secondary" className="w-full">
                        Show Answer
                      </Button>
                    )}
                  </motion.div>
                  </AnimatePresence>
                )}

                <div className="flex gap-3 justify-center">
                  <Button onClick={() => { if (currentIdx > 0) { setCurrentIdx(currentIdx - 1); setShowAnswer(false); } }}
                    disabled={currentIdx === 0}
                    variant="secondary">Previous</Button>
                  <Button onClick={() => { if (currentIdx < questions.length - 1) { setCurrentIdx(currentIdx + 1); setShowAnswer(false); } }}
                    disabled={currentIdx >= questions.length - 1}
                    variant="secondary">Next</Button>
                </div>
              </>
            )}

            {history.length > 0 && (
              <div className="mt-12">
                <h2 className="text-xl font-bold text-white mb-4">Your Practice History</h2>
                <div className="space-y-2">
                  {(api.isAuthenticated() ? history.slice(-10).reverse() : history.slice(0,10)).map((h, i) => (
                    <div key={i} className="bg-white/5 rounded-xl p-3 border border-white/5 flex items-center gap-3">
                      <span className={"text-xs px-2 py-1 rounded " + (h.status === 'reviewed' ? 'bg-green-500/20 text-green-400' : 'bg-orange-500/20 text-orange-400')}>
                        {h.status === 'reviewed' ? 'Reviewed' : 'Needs practice'}
                      </span>
                      <p className="text-white text-sm flex-1 min-w-0 truncate">{h.question_text}</p>
                      <span className="text-gray-500 text-xs">{h.subject}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
export default PracticePage;
