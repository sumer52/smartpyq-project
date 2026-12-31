import StudyCallout from '../components/chat/StudyCallout';
import React, { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import api from '../lib/api';

const card = 'bg-white/5 rounded-2xl border border-white/10 p-5';
const label = 'text-gray-500 text-xs uppercase tracking-wide mb-1';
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
  const [strategy, setStrategy] = useState('hybrid');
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
  const [evaluation, setEvaluation] = useState(null);
  const [evaluationError, setEvaluationError] = useState('');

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
      // Malformed or partially deployed API responses are errors, not an
      // empty corpus, and must never crash the study workspace.
      if (!repeats || (!repeats.empty && !Array.isArray(repeats.groups)) ||
          !topics || (!topics.empty && (!Array.isArray(topics.topics) || !Array.isArray(topics.question_tasks))) ||
          !summary || typeof summary.summary !== 'string') {
        throw new Error('The study service returned incomplete insights. Refresh to try again.');
      }
      setInsights({ repeats, topics, summary });
    } catch (err) {
      setInsightsError(err?.data?.detail || err?.message || 'Could not load the AI views.');
    } finally {
      setLoadingInsights(false);
    }
  }, [filters]);

  useEffect(() => {
    api.getAICorpus().then(setCoverage).catch(() => setCoverage(null));
    api.getAIEvaluation().then(setEvaluation).catch((err) => {
      setEvaluationError(err?.data?.detail || err?.message || 'Benchmark report unavailable.');
    });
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
      const result = await api.aiSearch(query.trim(), { ...filters(), strategy, k: 10 });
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
  const evaluationScore = evaluation?.status === 'available' ? evaluation : null;

  return (
    <div className="min-h-screen">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <motion.header initial={{ opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }} className="mb-6">
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">
            AI <span className="text-brand-gradient">Question Intelligence</span>
          </h1>
          <p className="text-gray-400 max-w-3xl">
            Repeat labels, historical evidence and search are computed from the reviewed question
            corpus. Every claim links back to a source paper. Ranking scores are not probabilities,
            and history does not predict a future exam question.
          </p>
          {coverage && (
            <div className="flex flex-wrap gap-2 mt-3 text-xs text-gray-400">
              <Pill>{coverage.papers} papers</Pill>
              <Pill>{coverage.questions} extracted questions</Pill>
              <Pill>{years.length ? `years: ${years.join(', ')}` : 'no years recorded'}</Pill>
              <Pill>{coverage.corpus_truncated ? 'corpus truncated' : 'full corpus'}</Pill>
            </div>
          )}
        </motion.header>

        <StudyCallout title="Explore these insights in conversation" description="Ask the AI assistant to analyze repeats and explain historical evidence." mode="analysis" prompt={subject.trim() ? ['Analyze', subject.trim(), semester.trim()].filter(Boolean).join(' ') : ''} label="Analyze in AI chat" />
        <div className={card + ' mb-6'}>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label htmlFor="intelligence-subject" className={label}>Subject</label>
              <input id="intelligence-subject" value={subject} onChange={(e) => setSubject(e.target.value)}
                list="ai-subjects" placeholder="e.g. Data Structures" className={input + ' w-56'} />
              <datalist id="ai-subjects">
                {(coverage?.subjects || []).map((s) => <option key={s} value={s} />)}
              </datalist>
            </div>
            <div>
              <label htmlFor="intelligence-semester" className={label}>Semester</label>
              <input id="intelligence-semester" value={semester} onChange={(e) => setSemester(e.target.value)}
                placeholder="e.g. sem3" className={input + ' w-40'} />
            </div>
            <button onClick={loadInsights} disabled={loadingInsights} className="btn btn-primary disabled:opacity-50">
              {loadingInsights ? 'Loading…' : 'Refresh AI views'}
            </button>
            <p className="text-xs text-gray-500 max-w-md">
              Empty filters use the whole reviewed corpus. A subject with no extracted questions
              returns an explicit empty state.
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
                      <Pill>{group.distinct_paper_count} papers</Pill>
                      <Pill>{group.distinct_exam_year_count} distinct years</Pill>
                      <Pill>{group.occurrence_count} observations</Pill>
                      {group.observed_years.length > 0 && <Pill>{group.observed_years.join(', ')}</Pill>}
                    </div>
                    <p className="text-white text-sm font-medium mb-2">{group.canonical_question}</p>
                    <ul className="space-y-1">
                      {group.members.map((member) => (
                        <li key={member.question_id} className="text-gray-400 text-xs">
                          <span className="text-gray-300">
                            {member.year || 'year not recorded'} · {member.paper_title || member.paper_key}
                          </span>
                          {' — '}{member.text}
                        </li>
                      ))}
                    </ul>
                    <p className="text-gray-500 text-[11px] mt-2">
                      {group.coverage_note}
                      {group.pair_evidence?.[0]?.evidence?.length
                        ? ` Match evidence: ${group.pair_evidence[0].evidence.join('; ')}.`
                        : ''}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* B. Similar question finder */}
          <Card title="Similar question finder"
            subtitle="Enter a question to see related corpus questions with a relation label and its match evidence.">
            <form onSubmit={runSearch} className="flex flex-wrap gap-2 mb-4">
              <input aria-label="Question to find similar matches" value={query} onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g. significance of the statue in Lawley Road"
                className={input + ' flex-1 min-w-[16rem]'} />
              <select aria-label="Question matching strategy" value={strategy} onChange={(e) => setStrategy(e.target.value)} className={input}>
                <option value="hybrid">Hybrid (RRF)</option>
                <option value="keyword">Keyword (BM25)</option>
                <option value="semantic">Similarity ranking</option>
              </select>
              <button disabled={searching || !query.trim()} className="btn btn-primary disabled:opacity-50">
                {searching ? 'Searching…' : 'Search'}
              </button>
            </form>
            <ErrorNote message={searchError} />
            {search && (
              <div>
                <div className="flex flex-wrap gap-2 mb-3 text-xs text-gray-400">
                  <Pill>{search.results.length} results</Pill>
                  <Pill>{search.model?.model_id}</Pill>
                  <Pill>{search.questions_searched} questions searched</Pill>
                  <Pill>{search.took_ms} ms</Pill>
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
                <p className="text-gray-400 text-sm">{loadingInsights ? "Loading…" : "No data yet."}</p>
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
                          <div className="h-full rounded-full bg-linear-to-r from-brand-500 to-accent-500"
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
                <select aria-label="First comparison year" value={yearA} onChange={(e) => setYearA(e.target.value)} className={input}>
                  <option value="">Year A</option>
                  {years.map((y) => <option key={y} value={y}>{y}</option>)}
                </select>
                <select aria-label="Second comparison year" value={yearB} onChange={(e) => setYearB(e.target.value)} className={input}>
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
              ) : <p className="text-gray-400 text-sm">{loadingInsights ? "Loading…" : "No data yet."}</p>}
            </Card>
          </div>

          {/* F. Grounded ask */}
          <Card title="Ask about the corpus"
            subtitle="Answers are extractive and cite reviewed questions, or the response abstains. No solution is invented.">
            <form onSubmit={runAsk} className="flex flex-wrap gap-2 mb-3">
              <input aria-label="Question to ask from the corpus" value={askQuestion} onChange={(e) => setAskQuestion(e.target.value)}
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

          {/* F. Evaluation proof */}
          <Card title="AI evaluation proof"
            subtitle="Measured on the reviewed benchmark files in this repository. Absent evidence is shown as absent.">
            <ErrorNote message={evaluationError} />
            {!evaluation ? (
              <p className="text-gray-400 text-sm">{loadingInsights ? "Loading…" : "No data yet."}</p>
            ) : evaluation.status === 'not_run' ? (
              <div className="text-gray-400 text-sm">
                <p>{evaluation.message}</p>
                <code className="block mt-2 text-xs bg-black/30 rounded p-2 text-gray-300">{evaluation.command}</code>
              </div>
            ) : (
              <div className="space-y-4 text-sm">
                <div className="flex flex-wrap gap-2">
                  <Pill>dataset {evaluationScore.dataset_version}</Pill>
                  <Pill>generated {evaluationScore.generated_at}</Pill>
                </div>
                <div className="grid sm:grid-cols-2 gap-3">
                  <div className="bg-white/5 rounded-xl p-3">
                    <p className={label}>Extraction</p>
                    <p className="text-gray-200">CER {evaluationScore.extraction.CER} · WER {evaluationScore.extraction.WER}</p>
                    <p className="text-gray-400 text-xs">Question recall {evaluationScore.extraction.recall} on {evaluationScore.extraction.gold_questions} reviewed questions</p>
                  </div>
                  <div className="bg-white/5 rounded-xl p-3">
                    <p className={label}>Repeat engine (held out)</p>
                    <p className="text-gray-200">
                      Precision {evaluationScore.repetition?.test?.repeat?.precision} · Recall {evaluationScore.repetition?.test?.repeat?.recall}
                    </p>
                    <p className="text-gray-400 text-xs">
                      {evaluationScore.repetition?.test?.pairs} labeled pairs · model {evaluationScore.repetition?.model_id}
                    </p>
                  </div>
                </div>
                <div>
                  <p className={label}>Retrieval (same labeled queries)</p>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="text-left text-gray-400 border-b border-white/10">
                          <th className="py-1 pr-3">System</th>
                          <th className="py-1 pr-3">Recall@5</th>
                          <th className="py-1 pr-3">MRR@10</th>
                          <th className="py-1 pr-3">nDCG@10</th>
                          <th className="py-1">p95 ms</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(evaluationScore.retrieval?.systems || {}).map(([name, system]) => (
                          <tr key={name} className="border-b border-white/5 text-gray-300">
                            <td className="py-1 pr-3">{name}</td>
                            <td className="py-1 pr-3">{system.recall_at_5}</td>
                            <td className="py-1 pr-3">{system.mrr_at_10}</td>
                            <td className="py-1 pr-3">{system.ndcg_at_10}</td>
                            <td className="py-1">{system.p95_latency_ms}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
                <div className="bg-white/5 rounded-xl p-3">
                  <p className={label}>Grounded answers</p>
                  <p className="text-gray-200">
                    Status accuracy {evaluationScore.rag?.status_accuracy} · citation validity {evaluationScore.rag?.citation_validity}
                  </p>
                  <p className="text-gray-500 text-xs mt-1">{evaluationScore.rag?.note}</p>
                </div>
                <div>
                  <p className={label}>Quality gates</p>
                  <ul className="grid sm:grid-cols-2 gap-1">
                    {Object.entries(evaluationScore.quality_gates || {}).map(([gate, state]) => (
                      <li key={gate} className="text-gray-400 text-xs">
                        <span className="text-gray-200">{gate.replace('_', ' ')}:</span> {state}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
            <p className="text-gray-500 text-[11px] mt-3">
              Benchmarks are reproducible with <code>python -m app.ai.evaluation.run_benchmarks</code>.
              The corpus is one paper, far below the roadmap target; see the tracker for limits.
            </p>
          </Card>
        </div>

        <div className="mt-6 flex flex-wrap gap-2">
          <Link to="/analyze" className="btn btn-secondary">Open PYQ Analysis</Link>
          <Link to="/repeated-questions" className="btn btn-secondary">Repeated Questions</Link>
          <Link to="/pyq" className="btn btn-secondary">Browse PYQ Hub</Link>
        </div>
      </div>
    </div>
  );
};

export default QuestionIntelligencePage;
