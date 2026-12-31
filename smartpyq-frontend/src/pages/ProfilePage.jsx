import HoldConfirm from '../components/ui/HoldConfirm';
import NumberRoll from '../components/ui/NumberRoll';
import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Bookmark, User, Settings, Activity, Upload, Sparkles, Trash2,
  LogOut, ShieldCheck, GraduationCap,
} from 'lucide-react';
import api from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { useAcademicContext } from '../contexts/AcademicContext';
import { listSavedPapers, subscribeSavedPapers, setPaperSaved, clearSavedPapers } from '../lib/savedPapers';
import AcademicPicker from '../components/AcademicPicker';
import SectionTabs from '../components/ui/SectionTabs';
import TabContent from '../components/ui/TabContent';
import { academicLink, cachedAcademicCatalog, mergeAcademicCatalog, rememberAcademicCatalog, resolveAcademic, semesterLabel, validateCatalog } from '../lib/academicCatalog';
import { listLocalPractice, clearLocalPractice, subscribeLocalPractice } from '../lib/practiceHistory';

const TABS = [
  { id: 'saved', label: 'Saved papers', icon: Bookmark },
  { id: 'academic', label: 'Academic info', icon: GraduationCap },
  { id: 'activity', label: 'My activity', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
];

const ProfilePage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, isAuthenticated, isAdmin, logout } = useAuth();
  const { selection, update, clear, hasContext } = useAcademicContext();
  const [confirmAction,setConfirmAction]=useState(null);
  const [saved, setSaved] = useState(() => listSavedPapers());
  const [attempts, setAttempts] = useState([]);
  const [attemptsState, setAttemptsState] = useState('idle');
  const [localHistory, setLocalHistory] = useState(listLocalPractice);
  const [rawCatalog, setRawCatalog] = useState(cachedAcademicCatalog);

  const tab = TABS.some((item) => item.id === searchParams.get('tab'))
    ? searchParams.get('tab')
    : 'saved';

  useEffect(() => subscribeSavedPapers(() => setSaved(listSavedPapers())), []);
  useEffect(() => subscribeLocalPractice(() => setLocalHistory(listLocalPractice())), []);
  useEffect(() => {
    if (tab !== 'academic') return;
    let active = true;
    api.getPaperCatalog().then(validateCatalog).then(data => {
      if (active) { rememberAcademicCatalog(data); setRawCatalog(data); }
    }).catch(() => {});
    return () => { active = false; };
  }, [tab]);

  // Practice attempts are stored by the backend and need a signed-in session.
  // A guest sees a clear explanation instead of an invented history.
  useEffect(() => {
    if (tab !== 'activity') return undefined;
    let cancelled = false;
    if (!isAuthenticated) {
      setAttempts([]);
      setAttemptsState('guest');
      return undefined;
    }
    setAttemptsState('loading');
    api.getPracticeHistory()
      .then((data) => {
        if (cancelled) return;
        const list = Array.isArray(data) ? data : (data?.attempts || []);
        setAttempts(list);
        setAttemptsState('ready');
      })
      .catch(() => {
        if (cancelled) return;
        setAttempts([]);
        setAttemptsState(isAuthenticated ? 'error' : 'guest');
      });
    return () => { cancelled = true; };
  }, [tab, isAuthenticated]);

  const streams = useMemo(() => mergeAcademicCatalog(rawCatalog), [rawCatalog]);
  const resolved = useMemo(() => resolveAcademic(streams, selection), [streams, selection]);

  const setTab = (next) => {
    const params = new URLSearchParams(searchParams);
    params.set('tab', next);
    setSearchParams(params, { replace: true });
  };

  const handleLogout = () => {
    logout();
    navigate('/', { viewTransition: true });
  };

  return (
    <div className="min-h-screen">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8">
        <header className="mb-6">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-brand-500/10 border border-brand-500/20 flex items-center justify-center">
              <User className="h-5 w-5 text-brand-300" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white">Profile</h1>
              <p className="text-sm text-gray-400">
                {isAuthenticated && user?.name
                  ? user.name
                  : 'Browsing as a guest. Your saved papers stay in this browser.'}
              </p>
            </div>
          </div>
        </header>

        <SectionTabs items={TABS} value={tab} onChange={setTab} id="profile" label="Profile sections" className="mb-6" />
        {/* Keep destinations for aria-controls available for inactive tabs. */}


        <TabContent value={tab} index={TABS.findIndex(item => item.id === tab)}>
        {tab === 'saved' && (
          <section role="tabpanel" id="profile-panel-saved" aria-labelledby="profile-tab-saved" tabIndex={0} className="premium-tab-panel">
            <h2 id="saved-tab-heading" className="sr-only">Saved papers</h2>
            {saved.length === 0 ? (
              <div className="rounded-xl bg-white/[0.03] border border-white/10 p-6 text-sm text-gray-300">
                No saved papers yet.
                <Link to="/pyq" className="ml-2 text-brand-300 underline underline-offset-2">Find a paper</Link>
                {' '}and choose Save paper on its page.
              </div>
            ) : (
              <ul className="space-y-3">
                {saved.map((paper) => (
                  <li key={paper.id} className="flex items-start gap-3 p-4 rounded-xl bg-white/[0.03] border border-white/10">
                    <Bookmark className="h-4 w-4 text-accent-300 mt-1 shrink-0" aria-hidden="true" />
                    <div className="min-w-0 flex-1">
                      <Link to={`/paper/${paper.id}`} className="text-sm font-medium text-white hover:text-brand-200">
                        {paper.title}
                      </Link>
                      <p className="mt-1 text-xs text-gray-400">
                        {[paper.subject, paper.stream, semesterLabel(paper.semester), paper.year]
                          .filter(Boolean).join(' · ')}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setConfirmAction({title:"Remove saved paper?",description:paper.title,run:()=>setPaperSaved(paper,false)})}
                      className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-red-300 min-h-[44px] px-2"
                      aria-label={`Remove ${paper.title} from saved papers`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" /> Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {tab === 'academic' && (
          <section role="tabpanel" id="profile-panel-academic" aria-labelledby="profile-tab-academic" tabIndex={0} className="premium-tab-panel">
            <h2 id="academic-tab-heading" className="text-base font-semibold text-white mb-1">Academic information</h2>
            <p className="text-sm text-gray-400 mb-5">
              This selection is stored in this browser and used across Home, Papers,
              Practice and AI Analysis. Change it at any time.
            </p>

            <AcademicPicker streams={streams} resolved={resolved} update={update}/>
            {hasContext && (
              <div className="mt-5 flex flex-wrap gap-3">
                <Link to={academicLink(resolved)} className="btn btn-primary">Show my papers</Link>
                <button type="button" onClick={clear} className="btn btn-secondary">Clear selection</button>
              </div>
            )}
          </section>
        )}

        {tab === 'activity' && (
          <section role="tabpanel" id="profile-panel-activity" aria-labelledby="profile-tab-activity" tabIndex={0} className="premium-tab-panel">
            <h2 id="activity-tab-heading" className="sr-only">My activity</h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-6">
              <Link to="/my-papers" className="p-4 rounded-xl bg-white/[0.03] border border-white/10 hover:border-brand-500/40">
                <Upload className="h-5 w-5 text-brand-300 mb-2" aria-hidden="true" />
                <span className="block text-sm font-medium text-white">My contributions</span>
                <span className="block text-xs text-gray-400">Track uploaded papers and their review status.</span>
              </Link>
              <Link to="/analysis-history" className="p-4 rounded-xl bg-white/[0.03] border border-white/10 hover:border-brand-500/40">
                <Sparkles className="h-5 w-5 text-brand-300 mb-2" aria-hidden="true" />
                <span className="block text-sm font-medium text-white">Analysis history</span>
                <span className="block text-xs text-gray-400">Open earlier paper analyses.</span>
              </Link>
            </div>

            <h3 className="text-sm font-semibold text-white mb-2">Practice attempts</h3>
            {attemptsState === 'loading' && (
              <p role="status" className="text-sm text-gray-400">Loading practice history…</p>
            )}
            {attemptsState === 'guest' && (
              <p className="text-sm text-gray-400">
                Your latest review status per question is saved only in this browser. It is not synchronized to an account.
              </p>
            )}
            {attemptsState === 'guest' && (localHistory.length ? (
              <ul className="space-y-2 mt-3">{localHistory.slice(0,20).map(record => <li key={record.id} className="p-3 rounded-lg bg-white/[0.03] border border-white/10 text-sm text-gray-200"><span>{record.question_text || record.subject || 'Practice question'}</span><span className="block text-xs text-gray-400 mt-1">{record.status === 'reviewed' ? 'Reviewed' : 'Needs practice'} · {new Date(record.created_at).toLocaleDateString()}</span></li>)}</ul>
            ) : <p className="text-sm text-gray-400 mt-2">No recorded practice yet. <Link to="/practice" className="text-brand-300 underline">Start practising</Link>.</p>)}
            {attemptsState === 'error' && (
              <p role="alert" className="text-sm text-amber-200">
                Could not load practice history just now.
              </p>
            )}
            {attemptsState === 'ready' && attempts.length === 0 && (
              <p className="text-sm text-gray-400">No practice attempts yet. <Link to="/practice" className="text-brand-300 underline underline-offset-2">Start practising</Link>.</p>
            )}
            {attemptsState === 'ready' && attempts.length > 0 && (
              <ul className="space-y-2">
                {attempts.slice(0, 20).map((attempt, index) => (
                  <li key={attempt.id || index} className="p-3 rounded-lg bg-white/[0.03] border border-white/10 text-sm text-gray-200">
                    <span className="text-gray-300">
                      {attempt.question_text || attempt.question || 'Practice question'}
                    </span>
                    <span className="block text-xs text-gray-500 mt-1">
                      {attempt.created_at ? new Date(attempt.created_at).toLocaleDateString() : ''}
                      {attempt.score != null ? ` · score ${attempt.score}` : ''}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {tab === 'settings' && (
          <section role="tabpanel" id="profile-panel-settings" aria-labelledby="profile-tab-settings" tabIndex={0} className="premium-tab-panel">
            <h2 id="settings-tab-heading" className="text-base font-semibold text-white mb-4">Settings</h2>

            <div className="space-y-3">
              <div className="p-4 rounded-xl bg-white/[0.03] border border-white/10">
                <p className="text-sm text-white font-medium">Saved papers on this device</p>
                <p className="text-xs text-gray-400 mt-1"><NumberRoll value={saved.length} announce/> saved</p>
                <button
                  type="button"
                  onClick={() => setConfirmAction({title:"Clear saved papers?",description:"This removes all saved papers from this browser.",run:clearSavedPapers})}
                  disabled={saved.length === 0}
                  className="mt-3 text-sm text-red-300 disabled:text-gray-600 min-h-[44px]"
                >
                  Clear saved papers
                </button>
              </div>

              <div className="p-4 rounded-xl bg-white/[0.03] border border-white/10">
                <p className="text-sm text-white font-medium">Course selection</p>
                <p className="text-xs text-gray-400 mt-1">
                  {hasContext ? 'A course is selected in this browser.' : 'No course selected.'}
                </p>
                <button
                  type="button"
                  onClick={clear}
                  disabled={!hasContext}
                  className="mt-3 text-sm text-gray-300 disabled:text-gray-600 min-h-[44px]"
                >
                  Clear course selection
                </button>
              </div>

              {!isAuthenticated && <div className="p-4 rounded-xl bg-white/[0.03] border border-white/10">
                <p className="text-sm text-white font-medium">Practice progress on this device</p><p className="text-xs text-gray-400 mt-1"><NumberRoll value={localHistory.length}/> recorded questions</p>
                <button type="button" onClick={() => setConfirmAction({title:"Clear practice history?",description:"All practice progress on this device will be removed. This cannot be undone.",run:clearLocalPractice})} disabled={!localHistory.length} className="mt-3 text-sm text-red-300 disabled:text-gray-600 min-h-[44px]">Clear practice history</button>
              </div>}
              {isAdmin ? (
                <div className="p-4 rounded-xl bg-white/[0.03] border border-white/10">
                  <p className="text-sm text-white font-medium">Administrator</p>
                  <Link to="/admin" className="mt-2 inline-flex items-center gap-2 text-sm text-emerald-300 min-h-[44px]">
                    <ShieldCheck className="h-4 w-4" aria-hidden="true" /> Open admin dashboard
                  </Link>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-white/[0.03] border border-white/10">
                  <p className="text-sm text-white font-medium">Administrator access</p>
                  <p className="text-xs text-gray-400 mt-1">Review uploads and manage papers.</p>
                  <Link to="/admin/login" className="mt-2 inline-flex items-center gap-2 text-sm text-brand-300 min-h-[44px]">
                    <ShieldCheck className="h-4 w-4" aria-hidden="true" /> Admin login
                  </Link>
                </div>
              )}

              {isAuthenticated && (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-2 text-sm text-red-300 min-h-[44px]"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" /> Log out
                </button>
              )}
            </div>
          </section>
        )}

        </TabContent>
        {confirmAction&&<HoldConfirm action={confirmAction} onClose={()=>setConfirmAction(null)}/>}
        <p className="mt-8 text-xs text-gray-500">
          Need help? <Link to="/contact" className="underline underline-offset-2">Contact us</Link>
          {' '}or read the <Link to="/faq" className="underline underline-offset-2">FAQ</Link>.
        </p>
      </div>
    </div>
  );
};

export default ProfilePage;
