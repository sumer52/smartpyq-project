import StudyCallout from '../components/chat/StudyCallout';
import { BarChart3 } from 'lucide-react';
import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import MathText from '../components/MathText';
import DemoBadge from '../components/DemoBadge';
import api from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import SectionTabs from '../components/ui/SectionTabs';
import { ErrorState, LoadingState } from '../components/feedback/States';

const RepeatedQuestionsPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get('tab') === 'history' ? 'history' : 'repeated';
  const setTab = (next) => setSearchParams(next === 'history' ? { tab: 'history' } : {});
  const [groups, setGroups] = useState([]);
  const [selectedGroup, setSelectedGroup] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState('');
  const [detailError, setDetailError] = useState('');
  const [historyError, setHistoryError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [deleteNotice, setDeleteNotice] = useState('');
  const [subjectOptions, setSubjectOptions] = useState([]);
  const groupsSequence = useRef(0);
  const detailSequence = useRef(0);
  const historySequence = useRef(0);
  const [subjectFilter, setSubjectFilter] = useState('');
  const [analyses, setAnalyses] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  useEffect(() => {
    loadGroups();
    return () => { groupsSequence.current++; detailSequence.current++; };
  }, []);

  // The Analysis History tab is account-scoped; skip the call for anonymous
  // visitors (it always 401s) and show its empty state instead.
  useEffect(() => {
    if (!isAuthenticated) { setAnalyses([]); setHistoryError(''); setHistoryLoading(false); return; }
    loadAnalyses();
    return () => { historySequence.current++; };
  }, [isAuthenticated]);

  const loadGroups = async (subject) => {
    const request = ++groupsSequence.current;
    setLoading(true); setError('');
    try {
      const data = await api.getRepeatedQuestions(subject || undefined, 2);
      if (request !== groupsSequence.current) return;
      const list = Array.isArray(data) ? data : [];
      setGroups(list);
      if (!subject) setSubjectOptions([...new Set(list.map(g => g.subject).filter(Boolean))]);
    } catch {
      if (request === groupsSequence.current) setError('Could not load repeated questions. Try again.');
    } finally {
      if (request === groupsSequence.current) setLoading(false);
    }
  };

  const loadAnalyses = async () => {
    const request = ++historySequence.current;
    setHistoryLoading(true); setHistoryError('');
    try {
      const data = await api.getAnalyses();
      if (request === historySequence.current) setAnalyses(Array.isArray(data) ? data : []);
    } catch {
      if (request === historySequence.current) setHistoryError('Could not load analysis history. Try again.');
    } finally {
      if (request === historySequence.current) setHistoryLoading(false);
    }
  };

  const loadDetail = async (groupId) => {
    const request = ++detailSequence.current;
    setDetailLoading(true); setSelectedGroup(groupId); setDetail(null); setDetailError('');
    try {
      const data = await api.getRepeatedQuestionDetail(groupId);
      if (request === detailSequence.current) setDetail(data);
    } catch {
      if (request === detailSequence.current) setDetailError('Could not load year-wise evidence. Try again.');
    } finally {
      if (request === detailSequence.current) setDetailLoading(false);
    }
  };

  const handleSubjectFilter = (subject) => {
    setSubjectFilter(subject);
    detailSequence.current++;
    setSelectedGroup(null); setDetail(null); setDetailError(''); setDetailLoading(false);
    loadGroups(subject);
  };

  const handleDeleteAnalysis = async (id) => {
    if (deleting !== null || !window.confirm('Delete this analysis? This cannot be undone.')) return;
    setDeleting(id); setDeleteNotice('');
    try {
      await api.deleteAnalysis(id);
      setAnalyses(prev => prev.filter(a => a.id !== id));
      setDeleteNotice('Analysis deleted.');
    } catch { setDeleteNotice('Could not delete the analysis. Please try again.'); }
    finally { setDeleting(null); }
  };

  const subjects = subjectOptions;
  const statusColors = {
    completed: 'bg-green-500/20 text-green-400',
    pending: 'bg-yellow-500/20 text-yellow-400',
    extracting: 'bg-accent-500/20 text-accent-400',
    analyzing: 'bg-accent-500/20 text-accent-400',
    failed: 'bg-red-500/20 text-red-400',
  };

  return (
    <div className="min-h-screen">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="mb-6">
          <h1 className="text-3xl font-bold text-[#1E2A44] mb-2">Repeated Questions</h1>
          <p className="text-gray-400">Repeated questions across exams and your analysis history.</p>
        </div>

        <StudyCallout title="Review repeated questions with AI" description="Explore historical repeats and study priorities in a conversation." mode="analysis" prompt={subjectFilter ? "Analyze " + subjectFilter : ""} label="Open AI analysis" />
        <SectionTabs items={[{ id: 'repeated', label: 'Repeated questions' }, { id: 'history', label: 'Analysis history' }]}
          value={tab} onChange={setTab} id="insights" label="Question insights" className="mb-6" />
        <section role="tabpanel" id={`insights-panel-${tab === 'repeated' ? 'history' : 'repeated'}`}
          aria-labelledby={`insights-tab-${tab === 'repeated' ? 'history' : 'repeated'}`} hidden />

        {tab === 'repeated' ? (
          <section role="tabpanel" id="insights-panel-repeated" aria-labelledby="insights-tab-repeated" tabIndex={0} className="premium-tab-panel">
            {/* Subject Filter */}
            {loading && subjects.length === 0 && <div aria-hidden="true" className="h-[30px] mb-6" />}
            {subjects.length > 0 && (
              <div className="flex flex-wrap gap-2 mb-6">
                <button type="button" aria-pressed={!subjectFilter} onClick={() => handleSubjectFilter('')}
                  className={`text-xs px-3 py-1.5 rounded-full border transition-all ${!subjectFilter ? 'bg-brand-600 text-[#1E2A44] border-brand-500' : 'bg-[#FFF6E8] text-gray-400 border-[#F0DFC4] hover:bg-[#FFF6E8]'}`}>
                  All subjects
                </button>
                {subjects.map(s => {
                  return (
                    <button key={s} type="button" aria-pressed={subjectFilter === s} onClick={() => handleSubjectFilter(s)}
                      className={`text-xs px-3 py-1.5 rounded-full border transition-all ${subjectFilter === s ? 'bg-brand-600 text-[#1E2A44] border-brand-500' : 'bg-[#FFF6E8] text-gray-400 border-[#F0DFC4] hover:bg-[#FFF6E8]'}`}>
                      {s}
                    </button>
                  );
                })}
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              <div className="lg:col-span-1 space-y-3">
                {loading ? (
                  <LoadingState label="Loading repeated questions…" rows={3} />
                ) : error ? <ErrorState message={error} onRetry={() => loadGroups(subjectFilter)} /> : groups.length === 0 ? (
                  <div className="text-center py-12 bg-[#FFF6E8] rounded-2xl border border-[#F0DFC4]">
                    <p className="text-gray-400">No repeated questions found yet.</p>
                    <button onClick={() => navigate('/analyze')} className="btn btn-primary mt-3"><BarChart3 aria-hidden="true" /> Run Analysis</button>
                  </div>
                ) : groups.map(group => (
                  <button type="button" aria-pressed={selectedGroup === group.id} key={group.id}
                    onClick={() => loadDetail(group.id)}
                    className={"w-full text-left cursor-pointer p-4 rounded-xl border transition-colors " + (selectedGroup === group.id ? "bg-brand-600/20 border-brand-500/50 shadow-lg" : "bg-[#FFF6E8] border-[#F0DFC4] hover:bg-[#FFF6E8]")}>
                    <div className="flex items-center gap-2 mb-2">
                      <span className="bg-orange-500/20 text-orange-400 text-xs font-bold px-2 py-1 rounded-full">{group.frequency}x</span>
                      <span className="text-gray-500 text-xs">{group.subject}</span>
                    </div>
                    <p className="text-[#1E2A44] text-sm font-medium line-clamp-2"><MathText text={group.representative_text} /> <DemoBadge paper={group} /></p>
                  </button>
                ))}
              </div>
              <div className="lg:col-span-2">
                {detailLoading ? (
                  <LoadingState label="Loading question evidence…" rows={2} />
                ) : detailError ? <ErrorState message={detailError} onRetry={() => loadDetail(selectedGroup)} /> : detail ? (
                  <div className="bg-[#FFF6E8] backdrop-blur-xl rounded-2xl border border-[#F0DFC4] p-6">
                    <div className="flex items-center gap-3 mb-4">
                      <span className="bg-orange-500 text-[#1E2A44] text-sm font-bold px-3 py-1 rounded-full">Asked {detail.frequency}x</span>
                      <span className="bg-brand-500/20 text-brand-400 text-sm px-3 py-1 rounded-full">{detail.subject}</span>
                    </div>
                    <h2 className="text-xl font-bold text-[#1E2A44] mb-6"><MathText text={detail.representative_text} /> <DemoBadge paper={detail} /></h2>
                    <h3 className="text-lg font-semibold text-[#1E2A44] mb-4">Evidence Across Years</h3>
                    <div className="space-y-4">
                      {detail.evidence?.map((ev, idx) => (
                        <div key={idx} className="bg-[#FFF6E8] rounded-xl p-4 border border-[#F0DFC4]">
                          <div className="flex items-center justify-between mb-2">
                            <div className="flex items-center gap-2">
                              <span className="bg-accent-500/20 text-accent-400 text-sm font-bold px-2 py-1 rounded">{ev.paper_year || 'N/A'}</span>
                              <span className="text-[#1E2A44] text-sm">{ev.paper_title || 'Untitled'}</span>
                            </div>
                          </div>
                          <p className="text-gray-300 text-sm"><MathText text={ev.question_text} /> <DemoBadge paper={ev} /></p>
                        </div>
                      ))}
                    </div>
                    <div className="mt-6 pt-4 border-t border-[#F0DFC4]">
                      <p className="text-gray-400 text-sm">Appeared in: {[...new Set(detail.years || [])].join(', ')}</p>
                    </div>
                  </div>
                ) : (
                  <div className="text-center py-16 bg-[#FFF6E8] rounded-2xl border border-[#F0DFC4]">
                    <p className="text-gray-400">Select a question from the list to see year-wise evidence and exam history.</p>
                  </div>
                )}
              </div>
            </div>
          </section>
        ) : (
          <section role="tabpanel" id="insights-panel-history" aria-labelledby="insights-tab-history" tabIndex={0} className="premium-tab-panel">
            {deleteNotice && <p role="status" className="mb-3 text-sm text-gray-300">{deleteNotice}</p>}
            {historyLoading ? (
              <LoadingState label="Loading analysis history…" rows={2} />
            ) : historyError ? <ErrorState message={historyError} onRetry={loadAnalyses} /> : analyses.length === 0 ? (
              <div className="text-center py-16 bg-[#FFF6E8] rounded-2xl border border-[#F0DFC4]">
                <p className="text-gray-400 text-lg">No analyses yet</p>
                <button onClick={() => navigate('/analyze')} className="btn btn-primary mt-4"><BarChart3 aria-hidden="true" /> Start Your First Analysis</button>
              </div>
            ) : (
              <div className="space-y-4">
                {analyses.map(a => (
                  <div key={a.id}
                    className="bg-[#FFF6E8] backdrop-blur-sm rounded-xl border border-[#F0DFC4] p-5 hover:bg-[#FFF6E8] transition-colors">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-2">
                          <h3 className="text-[#1E2A44] font-semibold">{a.subject || 'Analysis #' + a.id}</h3>
                          <span className={"text-xs px-2 py-1 rounded " + (statusColors[a.status] || 'bg-gray-500/20 text-gray-400')}>
                            {a.status}
                          </span>
                        </div>
                        <div className="flex items-center gap-4 text-sm text-gray-400">
                          <span>{a.paper_count} papers</span>
                          <span>{a.questions_extracted} questions</span>
                          <span>{a.repeated_groups} repeated</span>
                        </div>
                        {a.created_at && (
                          <p className="text-gray-500 text-xs mt-2">{new Date(a.created_at).toLocaleDateString()}</p>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {a.status === 'completed' && (
                          <button onClick={() => { setTab('repeated'); }}
                            className="text-brand-400 hover:text-brand-300 text-sm">View Questions</button>
                        )}
                        <button onClick={() => handleDeleteAnalysis(a.id)} disabled={deleting !== null}
                          className="text-gray-400 hover:text-red-400 text-sm min-h-[44px]">{deleting === a.id ? 'Deleting…' : 'Delete'}</button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
};
export default RepeatedQuestionsPage;
