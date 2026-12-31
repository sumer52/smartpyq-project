import HoldConfirm from '../components/ui/HoldConfirm';
import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import api from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { ErrorState, LoadingState } from '../components/feedback/States';

const fadeUp = { hidden: { opacity: 0, y: 24 }, visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.22,1,0.36,1] } } };
const stagger = { hidden: { opacity: 0 }, visible: { opacity: 1, transition: { staggerChildren: 0.06 } } };
const cardUp = { hidden: { opacity: 0, y: 16 }, visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.22,1,0.36,1] } } };


const AnalysisHistoryPage = () => {
  const [analyses, setAnalyses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [deleteTarget,setDeleteTarget]=useState(null);
  const [notice, setNotice] = useState('');
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  // Analysis history is account-scoped: an anonymous visitor would always
  // get a 401 here, so show the empty state instead of firing the request.
  useEffect(() => {
    if (!isAuthenticated) { setAnalyses([]); setError(''); setLoading(false); return; }
    loadAnalyses();
  }, [isAuthenticated]);

  const loadAnalyses = async () => {
    setLoading(true); setError('');
    try {
      const data = await api.getAnalyses();
      setAnalyses(Array.isArray(data) ? data : []);
    } catch { setError('Could not load analysis history. Try again.'); }
    finally { setLoading(false); }
  };

  const handleDelete = async (id) => {
    if (deleting !== null) throw new Error('Deletion already in progress');
    setDeleting(id); setNotice('');
    try {
      await api.deleteAnalysis(id);
      setAnalyses(prev => prev.filter(a => a.id !== id));
      setNotice('Analysis deleted.');
    } catch (error) { setNotice('Could not delete analysis. Please try again.'); throw error; }
    finally { setDeleting(null); }
  };

  const statusColors = {
    completed: 'bg-green-500/20 text-green-400',
    pending: 'bg-yellow-500/20 text-yellow-400',
    extracting: 'bg-accent-500/20 text-accent-400',
    analyzing: 'bg-accent-500/20 text-accent-400',
    failed: 'bg-red-500/20 text-red-400',
  };

  return (
    <div className="min-h-screen">
      {deleteTarget!==null&&<HoldConfirm action={{title:'Delete this analysis?',description:'This action cannot be undone.',run:()=>handleDelete(deleteTarget)}} onClose={()=>setDeleteTarget(null)}/>}
      <div className="max-w-4xl mx-auto px-4 py-8">
        <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="mb-8">
          <h1 className="text-3xl font-bold text-white mb-2">Your Analysis <span className="text-brand-gradient">History</span></h1>
          <p className="text-gray-400">Browse past analyses to review extracted questions, repeated patterns, and exam insights.</p>
        </motion.div>

        {notice && <p role="status" className="mb-3 text-gray-300 text-sm">{notice}</p>}
        {loading ? (
          <LoadingState label="Loading analysis history…" rows={2} />
        ) : error ? <ErrorState message={error} onRetry={loadAnalyses} /> : analyses.length === 0 ? (
          <div className="text-center py-16 bg-white/5 rounded-2xl border border-white/10">
            <p className="text-gray-400 text-lg">No analyses yet</p>
            <button onClick={() => navigate('/analyze')}
              className="btn btn-primary mt-4">Start Your First Analysis</button>
          </div>
        ) : (
          <div className="space-y-4">
            {analyses.map((a, i) => (
              <motion.div key={a.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                className="bg-white/5 backdrop-blur-sm rounded-xl border border-white/10 p-5 hover:bg-white/10 transition-colors">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <h3 className="text-white font-semibold">{a.subject || 'Analysis #' + a.id}</h3>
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
                      <button onClick={() => navigate('/repeated-questions')}
                        className="text-brand-400 hover:text-brand-300 text-sm">View</button>
                    )}
                    <button onClick={() => setDeleteTarget(a.id)} disabled={deleting !== null}
                      className="text-gray-400 hover:text-red-400 text-sm min-h-[44px]">{deleting === a.id ? 'Deleting…' : 'Delete'}</button>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
export default AnalysisHistoryPage;
