import React, { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import api from '../lib/api';

const card = 'bg-white/5 rounded-2xl border border-white/10 p-5';
const label = 'text-gray-300 text-sm font-medium mb-1';
const input = 'bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-brand-400';
const RELATION_STYLE = {
  EXACT: 'bg-green-500/20 text-green-300 border-green-400/30',
  NEAR_DUPLICATE: 'bg-brand-500/20 text-brand-200 border-brand-400/30',
  SAME_TOPIC: 'bg-yellow-500/20 text-yellow-200 border-yellow-400/30',
  UNRELATED: 'bg-white/10 text-gray-400 border-white/20',
};
const STATUS_STYLE = {
  supported: 'bg-green-500/20 text-green-300 border-green-400/30',
  partial: 'bg-yellow-500/20 text-yellow-200 border-yellow-400/30',
  insufficient_evidence: 'bg-red-500/20 text-red-300 border-red-400/30',
};

const Pill = ({ tone = 'bg-white/10 text-gray-300 border-white/20', children }) => (
  <span className={`inline-block px-2 py-0.5 rounded-full text-[11px] border ${tone}`}>{children}</span>
);

const Card = ({ title, subtitle, action, children }) => (
  <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
    className={card}>
    <div className="flex flex-wrap items-start justify-between gap-2 mb-4">
      <div>
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        {subtitle && <p className="text-gray-400 text-sm mt-1">{subtitle}</p>}
      </div>
      {action}
    </div>
    {children}
  </motion.section>
);

const ErrorNote = ({ message }) => (
  message ? <p className="text-red-300 text-sm">{message}</p> : null
);

const QuestionIntelligencePage = () => {
  const [coverage, setCoverage] = useState(null);
  const [subject, setSubject] = useState('');
  const [semester, setSemester] = useState('');
  const [insights, setInsights] = useState({ repeats: null, topics: null, summary: null });
  const [loadingInsights, setLoadingInsights] = useState(false);
  const [insightsError, setInsightsError] = useState('');

  const [query, setQuery] = useState('');
  const [search, setSearch] = useState(null);
  const [searchError, setSearchError] = useState('');
  const [searching, setSearching] = useState(false);
  const [similar, setSimilar] = useState(null);
  const [similarError, setSimilarError] = useState('');

  const [askQuestion, setAskQuestion] = useState('');
  const [askResult, setAskResult] = useState(null);
  const [askError, setAskError] = useState('');
  const [asking, setAsking] = useState(false);

  const [yearA, setYearA] = useState('');
  const [yearB, setYearB] = useState('');

  const filters = useCallback(() => ({
    subject: subject.trim() || undefined,
    semester: semester.trim() || undefined,
  }), [subject, semester]);

  const loadInsights = useCallback(async () => {
    setLoadingInsights(true);
    setInsightsError('');
    setSimilar(null);
    try {
      const params = filters();
      const [repeats, topics, summary] = await Promise.all([
        api.aiRepeats(params),
        api.aiTopics(params),
        api.aiSummary(params),
      ]);
      setInsights({ repeats, topics, summary });
    } catch (err) {
      setInsightsError(err?.data?.detail || err?.message || 'Could not load the AI views.');
    } finally {
      setLoadingInsights(false);
    }
  }, [filters]);

  useEffect(() => {
    api.getAICorpus().then(setCoverage).catch(() => setCoverage(null));
    loadInsights();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSearch = async (event) => {
    event?.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError('');
    setSearch(null);
    setSimilar(null);
    try {
      const result = await api.aiSearch(query.trim(), { ...filters(), strategy: 'hybrid', k: 10 });
      setSearch(result);
    } catch (err) {
      setSearchError(err?.data?.detail || err?.message || 'Search failed.');
    } finally {
      setSearching(false);
    }
  };

  const openSimilar = async (id) => {
    setSimilarError('');
    setSimilar(null);
    try {
      setSimilar(await api.aiSimilar(id));
    } catch (err) {
      setSimilarError(err?.data?.detail || err?.message || 'Could not load related questions.');
    }
  };

  const runAsk = async (event) => {
    event?.preventDefault();
    if (!askQuestion.trim()) return;
    setAsking(true);
    setAskError('');
    setAskResult(null);
    try {
      setAskResult(await api.aiAsk({ question: askQuestion.trim(), ...filters() }));
    } catch (err) {
      setAskError(err?.data?.detail || err?.message || 'The grounded answer request failed.');
    } finally {
      setAsking(false);
    }
  };

  const runSummary = async () => {
    setInsightsError('');
    try {
      const body = { ...filters() };
      if (yearA && yearB) {
        body.year_a = Number(yearA);
        body.year_b = Number(yearB);
      }
      const summary = await api.aiSummary(body);
      setInsights((prev) => ({ ...prev, summary }));
    } catch (err) {
      setInsightsError(err?.data?.detail || err?.message || 'Could not build the summary.');
    }
  };

  const years = coverage?.observed_years || [];

  return (
    <div className="min-h-screen">
      <main className="max-w-7xl mx-auto px-4 py-8">
        <motion.header initial={{ opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }} className="mb-6">
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">
            AI question analysis
          </h1>
          <p className="text-gray-400 max-w-3xl">
            Find repeated questions, compare exam years, and discover related questions in published papers. Past patterns are not a guarantee of future exam questions.
          </p>
          {coverage && (
            <div className="flex flex-wrap gap-2 mt-3 text-xs text-gray-400">
              <Pill>{coverage.papers} papers</Pill>
              <Pill>{coverage.questions} extracted questions</Pill>
              <Pill>{years.length ? `years: ${years.join(', ')}` : 'no years recorded'}</Pill>
              {coverage.corpus_truncated && <Pill>Partial coverage</Pill>}
            </div>
          )}
          <p role="note" className="mt-4 rounded-lg border border-amber-500/25 bg-amber-500/10 p-3 text-sm text-amber-100">Some published papers are labeled samples. Check source PDFs before treating repetition counts as past-exam evidence.</p>
        </motion.header>

        <div className={card + ' mb-6'}>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className={label + " block"} htmlFor="analysis-subject">Subject</label>
              <input id="analysis-subject" value={subject} onChange={(e) => setSubject(e.target.value)}
                list="ai-subjects" placeholder="e.g. Data Structures" className={input + ' w-56 max-w-full'} />
              <datalist id="ai-subjects">
                {(coverage?.subjects || []).map((s) => <option key={s} value={s} />)}
              </datalist>
            </div>
            <div>
              <label className={label + " block"} htmlFor="analysis-semester">Semester</label>
              <input id="analysis-semester" value={semester} onChange={(e) => setSemester(e.target.value)}
                placeholder="e.g. sem3" className={input + ' w-40 max-w-full'} />
            </div>
            <button onClick={loadInsights} disabled={loadingInsights} className="btn btn-primary disabled:opacity-50">
              {loadingInsights ? 'Loading…' : 'Apply filters'}
            </button>
            <p className="text-xs text-gray-500 max-w-md">
              Leave filters blank to search all published questions.
            </p>
          </div>
          <ErrorNote message={insightsError} />
        </div>

        {/* A. Most repeated questions */}
        <div className="space-y-6">
          <Card title="Most repeated questions"
            subtitle="Only exact and paraphrased repeats are counted as repeats. Related-concept questions are kept separate.">
            {!insights.repeats ? (
              <p className="text-gray-400 text-sm">{loadingInsights ? 'Loading…' : 'No data yet.'}</p>
            ) : insights.repeats.empty ? (
              <p className="text-gray-400 text-sm">{insights.repeats.coverage_note}</p>
            ) : insights.repeats.groups.length === 0 ? (
              <p className="text-gray-400 text-sm">
                No question is confirmed in two or more papers in this selection.
                {' '}{insights.repeats.coverage_note}
              </p>
            ) : (
              <div className="space-y-3">
                {insights.repeats.groups.map((group) => (
                  <div key={group.group_id} className="bg-white/5 rounded-xl p-4">
                    <div className="flex flex-wrap items-center gap-2 mb-2">
                      <Pill tone={RELATION_STYLE[group.relation]}>
                        {group.relation === 'EXACT' ? 'Exact repeat' : 'Rephrased repeat'}
                      </Pill>
                      <span className="text-xs text-gray-300">{group.distinct_paper_count} papers · {group.distinct_exam_year_count} distinct years · {group.occurrence_count} observations</span>
                    </div>
                    <p className="text-white text-sm font-medium mb-2">{group.canonical_question}</p>
                    {group.observed_years.length > 0 && <p className="mb-2 text-xs text-gray-400">Years: {group.observed_years.join(', ')}</p>}
                    <details className="border-t border-white/10 pt-2">
                      <summary className="cursor-pointer text-sm text-brand-300 focus-visible:outline-2 focus-visible:outline-brand-400">Show source evidence</summary>
                    <ul className="space-y-2 mt-3">
                      {group.members.map((member) => (
                        <li key={member.question_id} className="text-gray-400 text-xs">
                          <span className="text-gray-300">
                            {member.year || 'year not recorded'} · {/^paper_\d+$/.test(member.paper_key) ? <Link className="text-brand-300 underline" to={`/paper/${member.paper_key.slice(6)}`}>{member.paper_title || member.paper_key}</Link> : (member.paper_title || member.paper_key)}
                          </span>
                          {' — '}{member.text}
                        </li>
                      ))}
                    </ul>
                    <p className="text-gray-500 text-[11px] mt-2">
                      Published question occurrences; not a prediction.
                      {group.pair_evidence?.[0]?.evidence?.length
                        ? ` Match evidence: ${group.pair_evidence[0].evidence.join('; ')}.`
                        : ''}
                    </p>
                    </details>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* B. Similar question finder */}
          <Card title="Similar question finder"
            subtitle="Enter a question to see related corpus questions with a relation label and its match evidence.">
            <form onSubmit={runSearch} className="flex flex-wrap gap-2 mb-4">
              <input aria-label="Question to search" value={query} onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g. significance of the statue in Lawley Road"
                className={input + ' flex-1 min-w-0 w-full sm:w-auto'} />
              <button disabled={searching || !query.trim()} className="btn btn-primary disabled:opacity-50">
                {searching ? 'Searching…' : 'Search'}
              </button>
            </form>
            <ErrorNote message={searchError} />
            {search && (
              <div>
                <div className="flex flex-wrap gap-2 mb-3 text-xs text-gray-400">
                  <Pill>{search.results.length} results</Pill>
                  <Pill>{search.questions_searched} questions searched</Pill>
                </div>
                {search.results.length === 0 ? (
                  <p className="text-gray-400 text-sm">{search.coverage_note}</p>
                ) : (
                  <ul className="space-y-2">
                    {search.results.map((row) => (
                      <li key={row.question_id} className="bg-white/5 rounded-xl p-3">
                        <div className="flex items-start justify-between gap-3">
                          <p className="text-gray-200 text-sm">
                            {row.text}
                            <span className="block text-gray-500 text-[11px] mt-1">
                              {row.source?.year || 'year not recorded'} · {row.source?.paper_title}
                              {row.source?.page ? ` · page ${row.source.page}` : ''}
                              {' · rank score '}{row.score}
                            </span>
                          </p>
                          {row.source?.id != null && (
                            <button onClick={() => openSimilar(row.source.id)}
                              className="btn btn-secondary btn-sm whitespace-nowrap">Related</button>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
                <p className="text-gray-500 text-[11px] mt-2">Ranking score only; not a probability.</p>
              </div>
            )}

            {similarError && <ErrorNote message={similarError} />}
            {similar && (
              <div className="mt-5 border-t border-white/10 pt-4">
                <p className="text-gray-300 text-sm font-medium mb-3">Related to: {similar.question.text}</p>
                <ul className="space-y-2">
                  {similar.results.map((row) => (
                    <li key={row.question_id} className="bg-white/5 rounded-xl p-3">
                      <div className="flex flex-wrap items-center gap-2 mb-1">
                        <Pill tone={RELATION_STYLE[row.relation]}>{row.relation.replace('_', ' ')}</Pill>
                        <span className="text-gray-500 text-[11px]">
                          {row.paper_title} · {row.year || 'year not recorded'}
                        </span>
                      </div>
                      <p className="text-gray-200 text-sm">{row.text}</p>
                      <p className="text-gray-500 text-[11px] mt-1">
                        {row.match.evidence?.join('; ') || 'No match evidence'}
                        {row.match.conflicts?.length ? ` · Conflict: ${row.match.conflicts.join('; ')}` : ''}
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Card>

          <div className="grid lg:grid-cols-2 gap-6">
            {/* C. Topic coverage */}
            <Card title="Topic coverage"
              subtitle="Observed topics and question tasks, with the sample size beside every count.">
              {!insights.topics ? (
                <p className="text-gray-400 text-sm">Loading…</p>
              ) : insights.topics.empty ? (
                <p className="text-gray-400 text-sm">{insights.topics.coverage_note}</p>
              ) : (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2">
                    <Pill>{insights.topics.papers_analyzed} papers</Pill>
                    <Pill>{insights.topics.total_questions} questions</Pill>
                    <Pill>{insights.topics.topics_detected} topic-labelled</Pill>
                  </div>
                  <div className="space-y-2">
                    {insights.topics.topics.slice(0, 8).map((topic) => (
                      <div key={topic.topic}>
                        <div className="flex justify-between text-sm mb-1">
                          <span className="text-gray-200">{topic.topic}</span>
                          <span className="text-gray-400">
                            {topic.count} · {topic.papers_count} papers
                          </span>
                        </div>
                        <div className="h-2 bg-white/10 rounded-full overflow-hidden">
                          <div className="h-full rounded-full bg-brand-500"
                            style={{ width: `${Math.max(4, topic.share)}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {insights.topics.question_tasks.slice(0, 6).map((task) => (
                      <Pill key={task.task}>{task.task}: {task.count}</Pill>
                    ))}
                  </div>
                  <p className="text-gray-500 text-xs">{insights.topics.coverage_note}</p>
                </div>
              )}
            </Card>

            {/* D+E. Year comparison and pattern summary */}
            <Card title="Year comparison & pattern summary"
              subtitle="Compare two observed years, or build a summary from the selected corpus.">
              <div className="flex flex-wrap gap-2 mb-3">
                <select aria-label="First exam year" value={yearA} onChange={(e) => setYearA(e.target.value)} className={input}>
                  <option value="">Year A</option>
                  {years.map((y) => <option key={y} value={y}>{y}</option>)}
                </select>
                <select aria-label="Second exam year" value={yearB} onChange={(e) => setYearB(e.target.value)} className={input}>
                  <option value="">Year B</option>
                  {years.map((y) => <option key={y} value={y}>{y}</option>)}
                </select>
                <button onClick={runSummary} className="btn btn-secondary">Build summary</button>
              </div>
              {insights.summary?.empty ? (
                <p className="text-gray-400 text-sm">{insights.summary.summary}</p>
              ) : insights.summary ? (
                <div className="space-y-3">
                  <Pill tone={STATUS_STYLE[insights.summary.answer_status] || STATUS_STYLE.insufficient_evidence}>
                    {insights.summary.answer_status?.replace('_', ' ')}
                  </Pill>
                  <p className="text-gray-200 text-sm">{insights.summary.summary}</p>
                  <div className="flex flex-wrap gap-2">
                    <Pill>{insights.summary.paper_count} papers</Pill>
                    <Pill>{insights.summary.question_count} questions</Pill>
                    <Pill>{insights.summary.repeat_groups} repeat groups</Pill>
                    {(insights.summary.observed_years || []).map((y) => <Pill key={y}>{y}</Pill>)}
                  </div>
                  {insights.summary.year_comparison && (
                    <div className="bg-white/5 rounded-xl p-3 text-sm text-gray-300">
                      <p className="text-white font-medium mb-1">
                        {insights.summary.year_comparison.year_a} vs {insights.summary.year_comparison.year_b}
                      </p>
                      <p>Recurring groups: {insights.summary.year_comparison.recurring_groups.length}</p>
                      <p>Shared topics: {insights.summary.year_comparison.shared_topics.join(', ') || 'none observed'}</p>
                      <p>New in {insights.summary.year_comparison.year_b}: {insights.summary.year_comparison.new_in_b.join(', ') || 'none observed'}</p>
                    </div>
                  )}
                  <ul className="space-y-1">
                    {(insights.summary.limitations || []).map((item) => (
                      <li key={item} className="text-gray-500 text-xs">· {item}</li>
                    ))}
                  </ul>
                </div>
              ) : <p className="text-gray-400 text-sm">Loading…</p>}
            </Card>
          </div>

          {/* F. Grounded ask */}
          <Card title="Ask about reviewed papers"
            subtitle="Find what the reviewed question papers actually asked, with source references. For worked solutions, use the AI Assistant.">
            <form onSubmit={runAsk} className="flex flex-wrap gap-2 mb-3">
              <input aria-label="Question about reviewed papers" value={askQuestion} onChange={(e) => setAskQuestion(e.target.value)}
                placeholder="e.g. What does the paper ask about the statue?"
                className={input + ' flex-1 min-w-[16rem]'} />
              <button disabled={asking || !askQuestion.trim()} className="btn btn-primary disabled:opacity-50">
                {asking ? 'Checking…' : 'Ask'}
              </button>
            </form>
            <ErrorNote message={askError} />
            {askResult && (
              <div className="space-y-3">
                <Pill tone={STATUS_STYLE[askResult.answer_status] || STATUS_STYLE.insufficient_evidence}>
                  {askResult.answer_status?.replace('_', ' ')}
                </Pill>
                <p className="text-gray-200 text-sm">{askResult.summary}</p>
                {askResult.source_refs?.length > 0 && (
                  <div>
                    <p className={label}>Sources</p>
                    <ul className="space-y-1">
                      {askResult.source_refs.map((ref) => (
                        <li key={ref.question_id} className="text-gray-400 text-xs">
                          {ref.question_id} · {ref.year || 'year not recorded'} · {ref.paper_title || ref.paper_key}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <ul className="space-y-1">
                  {(askResult.limitations || []).map((item) => (
                    <li key={item} className="text-gray-500 text-xs">· {item}</li>
                  ))}
                </ul>
              </div>
            )}
          </Card>

        </div>

        <div className="mt-6 flex flex-wrap gap-2">
          <Link to="/analyze" className="btn btn-secondary">Analyze selected papers</Link>
          <Link to="/pyq" className="btn btn-secondary">Browse papers</Link>
        </div>
      </main>
    </div>
  );
};

export default QuestionIntelligencePage;
