import StudyCallout from '../components/chat/StudyCallout';
import './SearchPage.css';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Search, FileText, BookOpen, Flame, ExternalLink, ArrowRight, X } from 'lucide-react';
import api from '../lib/api';
import { EmptyState, ErrorState, LoadingState } from '../components/feedback/States';
import MathText from '../components/MathText';
import DemoBadge, { isDemoPaper } from '../components/DemoBadge';

// Only suggest searches that can actually return papers/questions today.
const EXAMPLES = ['DBMS', 'Mathematics', 'Computer Science'];

const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** Highlight the searched words inside a snippet. */
const Highlight = ({ text, terms }) => {
  const list = (terms || []).filter(Boolean);
  if (!list.length || !text) return text;
  const pattern = new RegExp(`(${list.map(escapeRegExp).join('|')})`, 'gi');
  const lowered = new Set(list.map((t) => t.toLowerCase()));
  return text.split(pattern).map((part, i) =>
    lowered.has(part.toLowerCase())
      ? <mark key={i} className="bg-brand-500/30 text-[#1E2A44] rounded px-0.5">{part}</mark>
      : <React.Fragment key={i}>{part}</React.Fragment>,
  );
};

const prettySemester = (name) => {
  const match = /^sem(?:ester)?\s*(\d+)$/i.exec(name || '');
  return match ? `Sem ${match[1]}` : name || '';
};

const formatFileSize = (bytes) => (bytes ? `${(bytes / 1048576).toFixed(1)} MB` : '');

const SearchPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get('q') || '';

  const [draft, setDraft] = useState(q);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(() => Boolean(q.trim()));
  const [error, setError] = useState('');
  const [retryKey, setRetryKey] = useState(0);
  const abortRef = useRef(null);

  useEffect(() => { setDraft(q); }, [q]);

  useEffect(() => {
    if (!q.trim()) {
      setResults(null);
      setLoading(false);
      setError('');
      return;
    }
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    let cancelled = false;

    setLoading(true);
    setResults(null);
    setError('');
    api.searchAll(q.trim(), { signal: controller.signal })
      .then((data) => { if (!cancelled) setResults(data); })
      .catch((err) => {
        if (cancelled || err?.name === 'AbortError') return;
        if (import.meta.env.DEV) console.error('Search failed:', err);
        setResults(null);
        setError(
          err?.code === 'TIMEOUT'
            ? `Search for “${q.trim()}” took too long to respond. The server may be waking up — try again in a moment.`
            : `Search for “${q.trim()}” isn't responding right now. Your query is safe in the address bar — retry in a moment.`
        );
      })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; controller.abort(); };
  }, [q, retryKey]);

  const submit = useCallback((e) => {
    e?.preventDefault();
    const next = draft.trim();
    if (!next) { setSearchParams({}); return; }
    setSearchParams({ q: next });
  }, [draft, setSearchParams]);

  const clear = () => { setDraft(''); setSearchParams({}); };

  const terms = results?.terms || [];
  const papers = results?.papers || [];
  const questions = results?.questions || [];
  const totalShown = papers.length + questions.length;
  const nothingFound = !!results && totalShown === 0;

  return (
    <div className="search-page min-h-screen">
      <div className="max-w-4xl mx-auto px-4 py-5 sm:py-8">
        <div className="mb-5">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-brand-500/10 border border-brand-500/20 flex items-center justify-center">
              <Search className="h-5 w-5 text-brand-400" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-[#1E2A44]">Search papers &amp; questions</h1>
          </div>
          <p className="text-gray-400 sm:ml-13">
            Find question papers and the questions inside them — by subject, course, topic, or year.
          </p>
        </div>

        <div className="mb-4">
          <form onSubmit={submit} role="search" aria-busy={loading}>
            <div className="search-form-row flex gap-2 sm:gap-3">
              <div className="relative flex-1 min-w-0">
                <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-gray-400 pointer-events-none" aria-hidden="true" />
                <input
                  type="search"
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Try “DBMS” or a topic"
                  aria-label="Search papers and questions"
                  className="w-full bg-[#FFF6E8] border border-[#F0DFC4] rounded-xl pl-12 pr-11 py-3.5 sm:py-3 text-[#1E2A44] placeholder-gray-500 focus:outline-hidden focus:border-brand-500/50 min-h-[48px] transition-colors"
                />
                {(draft || q) && (
                  <button
                    type="button"
                    onClick={clear}
                    aria-label="Clear search"
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-[#9A3412] p-2 rounded-md"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>
              <button type="submit" disabled={loading} className="btn btn-primary btn-lg shrink-0 search-submit">
                {loading ? 'Searching…' : 'Search'}
              </button>
            </div>
          </form>
        </div>
        <StudyCallout title="Search in conversation" description="Let the assistant find matching papers and questions, then analyze them." mode="search" prompt={q ? "Find " + q : ""} label="Search in AI chat" />

        {error && (
          <ErrorState
            className="mb-6"
            message={error}
            onRetry={() => setRetryKey((n) => n + 1)}
          />
        )}

        {/* Loading: labelled, so the page never shows an unlabelled spinner */}
        {loading && (
          <LoadingState label={`Searching for “${q}”…`} rows={2} />
        )}

        {/* Results */}
        {!loading && results && (
          <div className="space-y-5 sm:space-y-8">
            <div className="flex items-center justify-between text-sm text-gray-400" role="status">
              <p>
                {totalShown > 0
                  ? <><span className="text-[#1E2A44] font-medium">{totalShown}</span> result{totalShown === 1 ? '' : 's'} for <span className="text-[#1E2A44]">“{results.query}”</span></>
                  : <>No results for <span className="text-[#1E2A44]">“{results.query}”</span></>}
              </p>
              {typeof results.took_ms === 'number' && totalShown > 0 && (
                <span className="hidden sm:inline text-xs text-gray-500">{results.took_ms} ms</span>
              )}
            </div>

            {papers.length > 0 && (
              <section aria-labelledby="papers-heading">
                <div className="flex items-center gap-2 mb-3">
                  <FileText className="h-4 w-4 text-accent-400" aria-hidden="true" />
                  <h2 id="papers-heading" className="text-sm font-semibold uppercase tracking-wider text-gray-300">
                    Papers (showing {papers.length} of {results.counts?.papers ?? papers.length} matched
                    {results.counts?.demo_papers ? ` — ${results.counts.real_papers ?? 0} real · ${results.counts.demo_papers} demo, real first` : ''})
                  </h2>
                </div>
                <div className="space-y-3">
                  {papers.map((paper) => {
                    const meta = [
                      paper.subject,
                      paper.stream,
                      paper.specialization,
                      prettySemester(paper.semester),
                      paper.year,
                      formatFileSize(paper.file_size),
                    ].filter(Boolean);
                    return (
                      <div
                        key={paper.id}


                        className="search-result bg-[#FFF6E8] sm:backdrop-blur-sm rounded-xl border border-[#F0DFC4] p-4 hover:border-brand-500/30 transition-colors"
                      >
                        <h3 className="text-[#1E2A44] font-semibold leading-snug mb-1">
                          <Highlight text={paper.title} terms={terms} /> <DemoBadge paper={paper} />
                        </h3>
                        {paper.snippet && paper.snippet !== paper.title && (
                          <p className="text-sm text-gray-400 leading-relaxed mb-2 line-clamp-2">
                            <MathText text={paper.snippet} highlightTerms={terms} />
                          </p>
                        )}
                        <div className="flex flex-wrap items-center gap-2 mb-2">
                          {meta.map((item) => item === 'Maths' ? 'Mathematics' : item).map((item) => (
                            <span key={item} className="bg-[#FFF6E8] text-gray-300 text-xs px-2 py-1 rounded-full">{item}</span>
                          ))}
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Link to={paper.href} className="btn btn-sm btn-primary">
                            <ExternalLink className="h-4 w-4" aria-hidden="true" /> View paper
                          </Link>
                          {isDemoPaper(paper) ? (
                            <Link to={paper.href} className="btn btn-sm btn-secondary">
                              <BookOpen className="h-4 w-4" aria-hidden="true" /> Practice sample
                            </Link>
                          ) : (
                            <Link to="/analyze" state={{ paperIds: [paper.id] }} className="btn btn-sm btn-secondary">
                              <Flame className="h-4 w-4" aria-hidden="true" /> Analyze
                            </Link>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            {questions.length > 0 && (
              <section aria-labelledby="questions-heading">
                <div className="flex items-center gap-2 mb-3">
                  <BookOpen className="h-4 w-4 text-brand-400" aria-hidden="true" />
                  <h2 id="questions-heading" className="text-sm font-semibold uppercase tracking-wider text-gray-300">
                    Questions (showing {questions.length} of {results.counts?.questions ?? questions.length} matched)
                  </h2>
                </div>
                <div className="space-y-3">
                  {questions.map((item) => (
                    <div
                      key={item.id}


                      className="search-result bg-[#FFF6E8] sm:backdrop-blur-sm rounded-xl border border-[#F0DFC4] p-4"
                    >
                      <p className="text-[#1E2A44] text-sm leading-relaxed mb-2">
                        <MathText text={item.snippet} highlightTerms={terms} /> <DemoBadge paper={item} />
                      </p>
                      <div className="flex flex-wrap items-center gap-2 mb-3">
                        {item.subject && <span className="bg-brand-500/20 text-brand-400 text-xs px-2 py-1 rounded-full">{item.subject}</span>}
                        {item.marks && <span className="bg-[#FFF6E8] text-gray-400 text-xs px-2 py-1 rounded-full">{item.marks} marks</span>}
                        {item.frequency > 1 && <span className="bg-orange-500/15 text-orange-300 text-xs px-2 py-1 rounded-full">asked {item.frequency}×</span>}
                        {item.has_answer && <span className="bg-emerald-500/15 text-emerald-300 text-xs px-2 py-1 rounded-full">answer available</span>}
                        {item.paper_year && <span className="bg-[#FFF6E8] text-gray-400 text-xs px-2 py-1 rounded-full">{item.paper_year}</span>}
                      </div>
                      {item.paper_title && (
                        <p className="text-xs text-gray-500 mb-3">
                          From <span className="text-gray-300">{item.paper_title}</span>
                        </p>
                      )}
                      <div className="flex flex-wrap gap-2">
                        <Link to={item.href} className="btn btn-sm btn-secondary">
                          <ArrowRight className="h-4 w-4" aria-hidden="true" /> View paper
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Nothing found: point somewhere useful and say the gap was noted */}
            {nothingFound && (
              <EmptyState
                icon={Search}
                title="No papers or questions matched"
                message={'Try fewer words or a subject name — for example “DBMS” or “Mathematics”. ' +
                  'We have recorded this search so the missing content can be added.'}
                action={<Link to="/pyq" className="btn btn-secondary">Browse papers</Link>}
              />
            )}
          </div>
        )}

        {/* Initial state */}
        {!loading && !results && !error && (
          <div className="text-center py-8">
            <p className="text-gray-400 text-sm mb-6">Search across every published paper and its extracted questions.</p>
            <div className="flex flex-wrap justify-center gap-2">
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setSearchParams({ q: example })}
                  className="px-3 py-1.5 rounded-full bg-[#FFF6E8] border border-[#F0DFC4] text-sm text-gray-300 hover:text-[#9A3412] hover:border-brand-500/40 transition-colors"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default SearchPage;

