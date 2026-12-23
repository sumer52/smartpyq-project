import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, GraduationCap, BarChart3, BookOpen, Search, Download, Plus, ChevronDown, ArrowUp, Languages, PenSquare, UserRound, Loader2 } from 'lucide-react';
import { apiClient, downloadStudyPdf, isPdfRequest, pdfAnswerPrompt, syncChatPractice } from '../lib/api';
import ChatMarkdown from '../components/chat/ChatMarkdown';
import { studyModes, studyPlaceholder } from '../components/chat/StudyTools';
import { contextualPrompt } from '../lib/contextualPrompt';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { STUDY_MODES } from '../lib/studyLinks';
import './AIPage.css';

const mobileChat = () => window.matchMedia('(max-width: 767px)').matches;
const quickTools = [
  { Icon: GraduationCap, mode: 'plan', title: 'Plan my exam' },
  { Icon: BarChart3, mode: 'analysis', title: 'Analyze PYQs' },
  { Icon: BookOpen, mode: 'practice', title: 'Practice' },
  { Icon: Search, mode: 'search', title: 'Find papers' },
];
const starters = [
  { label: '7-day Statistics plan', prompt: 'Create a 7-day revision plan for B.Sc MSCS semester 5 Statistics', mode: 'plan' },
  { label: 'Repeated PYQs', prompt: 'Analyze repeated questions in Statistics semester 5', mode: 'analysis' },
  { label: 'Explain recursion in Hindi', prompt: 'Explain recursion in simple Hindi with an exam example', mode: 'doubt' },
];
const mobilePlaceholders = {
  auto: 'Ask anything in Hindi or English…', plan: 'Make a 7-day revision plan…',
  analysis: 'Find repeated questions in…', practice: 'Quiz me one question at a time…',
  search: 'Search papers by subject or year…', doubt: 'Ask your doubt…',
};
const newSession = () => `session_${Date.now()}_${Math.random().toString(36).slice(2, 11)}`;

const AIPage = () => {
  const [isMobile, setIsMobile] = useState(mobileChat);
  const { isAdmin } = useAuth();
  const [language, setLanguage] = useState("auto");
  const [messages, setMessages] = useState([
    {
      id: 1,
      type: 'ai',
      content: 'Hi! I\'m your SmartPYQ study assistant. Choose your stream and semester for a personalized exam plan, analyze real PYQs, practice, search the live library, or ask any doubt in Hindi or English.',
      timestamp: new Date().toISOString(),
      suggestions: [
        "Plan my exam",
        "Analyze Statistics semester 5",
        "Find RDBMS papers 2023",
        "Practice RDBMS questions",
        "Explain recursion with examples"
      ]
    }
  ]);
  const [params] = useSearchParams();
  const linkedMode = STUDY_MODES.includes(params.get('mode')) ? params.get('mode') : 'auto';
  const linkedPrompt = (params.get('prompt') || (linkedMode === 'plan' ? 'Plan my exam' : '')).slice(0, 3500);
  const [studyMode, setStudyMode] = useState(linkedMode);
  const studyStateRef = useRef(null);
  const [inputMessage, setInputMessage] = useState(linkedPrompt);
  const [isLoading, setIsLoading] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfStatus, setPdfStatus] = useState('');
  const exportPdf = async (items) => {
    setPdfBusy(true);
    setPdfStatus('Preparing PDF…');
    try { await downloadStudyPdf(items); setPdfStatus('PDF downloaded.'); }
    catch (error) { setPdfStatus(error.message || 'PDF download failed. Please retry.'); }
    finally { setPdfBusy(false); }
  };
  const [sessionId, setSessionId] = useState(newSession);
  const messagesEndRef = useRef(null);
  const messagesRef = useRef(null);
  const inputRef = useRef(null);
  const pageRef = useRef(null);
  // Monotonic id per send: a slow reply that lands after a newer one is dropped
  // instead of overwriting the newer conversation state.
  const lastRequestRef = useRef(0);
  const linkedContextRef = useRef(JSON.stringify([linkedMode, linkedPrompt]));
  useEffect(() => {
    const key = JSON.stringify([linkedMode, linkedPrompt]);
    if (key === linkedContextRef.current) return;
    linkedContextRef.current = key;
    lastRequestRef.current += 1;
    studyStateRef.current = null;
    setStudyMode(linkedMode);
    setInputMessage(linkedPrompt);
    setIsLoading(false);
    setIsTyping(false);
  }, [linkedMode, linkedPrompt]);
  
  // Scroll the message list itself, never the page: scrollIntoView on the end
  // marker also scrolled the document, which pushed the composer under the
  // fixed header on first load at some viewport sizes.
  const scrollToLatest = () => {
    const list = messagesRef.current;
    if (!list) return;
    // A new long answer should open at its beginning, not below its
    // conclusion. A short answer still fits at the bottom of the log.
    if (messages.length === 1) { list.scrollTop = 0; return; }
    const latest = list.querySelector('[data-message-id="' + messages[messages.length - 1].id + '"]');
    if (latest && messages[messages.length - 1].type === 'ai') {
      const top = latest.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop - 12;
      list.scrollTop = Math.max(0, Math.min(top, list.scrollHeight - list.clientHeight));
    } else {
      list.scrollTop = list.scrollHeight;
    }
  };
  useEffect(() => {
    scrollToLatest();
  }, [messages]);
  useEffect(() => {
    // Don't summon a mobile keyboard until the student chooses to type.
    if (!mobileChat()) inputRef.current?.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    const viewport = window.visualViewport;
    const shell = pageRef.current?.closest('.App--study-chat');
    if (!shell) return undefined;
    let restingHeight = window.innerHeight;
    const resize = () => {
      const phone = mobileChat();
      setIsMobile(phone);
      if (!phone) {
        shell.style.removeProperty('--ai-visible-height');
        shell.removeAttribute('data-ai-keyboard');
        return;
      }
      const height = viewport?.height || window.innerHeight;
      const editing = document.activeElement === inputRef.current;
      if (!editing) restingHeight = Math.max(window.innerHeight, height);
      const keyboard = Math.max(window.innerHeight, restingHeight) - height > 110;
      shell.style.setProperty('--ai-visible-height', `${Math.floor(height)}px`);
      shell.toggleAttribute('data-ai-keyboard', keyboard);
    };
    resize();
    viewport?.addEventListener('resize', resize);
    window.addEventListener('resize', resize);
    return () => {
      viewport?.removeEventListener('resize', resize);
      window.removeEventListener('resize', resize);
      shell.style.removeProperty('--ai-visible-height');
      shell.removeAttribute('data-ai-keyboard');
    };
  }, []);
  useEffect(() => {
    const input = inputRef.current;
    if (!input) return;
    input.style.height = 'auto';
    input.style.height = `${Math.min(144, Math.max(isMobile ? 48 : messages.length === 1 ? 76 : 48, input.scrollHeight))}px`;
  }, [inputMessage, isMobile, messages.length]);
  const handleSendMessage = async (message = inputMessage, selectedMode = studyMode, priorState = studyStateRef.current) => {
    const text = message.trim();
    if (!text || isLoading) return;
    const requestId = lastRequestRef.current + 1;
    lastRequestRef.current = requestId;
    const userMessage = {
      id: Date.now(),
      type: 'user',
      content: text,
      timestamp: new Date().toISOString(),
      selectedMode, priorState
    };
    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);
    setIsTyping(true);
    try {
      // apiClient (not a bare fetch) so the request has a deadline: the old
      // fetch had none, so a stalled backend left the spinner running forever.
      const preferred = language === 'hi' ? 'Answer in Hindi (Devanagari), keeping technical terms readable.' : language === 'en' ? 'Answer in English.' : '';
      const question = pdfAnswerPrompt(text);
      const requested = preferred ? `${preferred}\n${question}` : question;
      // Preserve the original study query for exact paper lookup and guided steps.
      const data = await apiClient.simpleChat(contextualPrompt(requested, messages), sessionId, {
        study: { study_query: text, study_mode: selectedMode, study_state: priorState }
      });
      if (requestId !== lastRequestRef.current) return; // a newer send superseded this one
      const answer = typeof data?.response === 'string' ? data.response.trim() : '';
      if (!answer) {
        throw new Error('The AI assistant returned an empty answer.');
      }
      studyStateRef.current = data.study_state || null;
      void syncChatPractice(data.study_state, priorState);
      if (selectedMode === 'practice' && !data.study_state && /^\s*(stop|exit|end|quit)/i.test(text)) setStudyMode('auto');
      const reply = { id: Date.now() + 1, type: 'ai', content: answer,
        timestamp: new Date().toISOString(), suggestions: data.study_state?.mode === 'plan' ? data.study_state.guide_options || [] : data.study_state?.mode === 'practice' && data.study_state.practice_id
          ? ['Show answer', 'Reviewed', 'Needs practice', 'Next question', 'Stop practice']
          : data.study_state?.mode === 'analysis' && data.study_state.paper_ids?.length
            ? ['Practice these papers', 'Show marks weightage']
            : data.study_state?.mode === 'search' && data.study_state.paper_ids?.length
              ? ['Analyze these papers', 'Practice these papers']
              : data.study_state ? [] : generateSuggestions(text) };
      setMessages(prev => [...prev, reply]);
      if (isPdfRequest(text)) void exportPdf([userMessage, reply]);
    } catch (error) {
      if (requestId !== lastRequestRef.current) return;
      if (import.meta.env.DEV) console.error('Chat API error:', error);
      const reason = error?.code === 'TIMEOUT'
        ? 'The AI assistant did not respond in time.'
        : error?.name === 'BackendConfigurationError'
          ? 'The AI service is not configured for this deployment.'
          : error?.status
            ? `The AI assistant returned an error (HTTP ${error.status}).`
            : 'The AI assistant could not be reached.';
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        type: 'ai',
        content: `${reason} Please try again.`,
        timestamp: new Date().toISOString(),
        isError: true,
        retryPrompt: text, retryMode: selectedMode, retryState: priorState
      }]);
    } finally {
      if (requestId === lastRequestRef.current) {
        setIsLoading(false);
        setIsTyping(false);
      }
    }
  };
  // This function is no longer needed since we use real AI responses
  // Keeping generateSuggestions for follow-up questions
  const generateSuggestions = (message) => {
    const suggestions = [
      "Explain this in more detail",
      "Can you give an example?",
      "How does this work in practice?",
      "What are the key points to remember?",
      "Show me a code example",
      "How does this relate to exams?"
    ];
    const shuffled = suggestions.sort(() => 0.5 - Math.random());
    return shuffled.slice(0, 3);
  };
  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing && !mobileChat()) {
      e.preventDefault();
      handleSendMessage();
    }
  };
  const handleSuggestionClick = (suggestion) => {
    const mode = studyStateRef.current?.mode === 'plan' && studyStateRef.current.guide_options?.includes(suggestion) || /^plan my exam$/i.test(suggestion) ? 'plan' : /^(?:analyze|show marks)/i.test(suggestion) ? 'analysis'
      : /^(?:practice|show answer|reviewed|needs practice|next question|stop practice)/i.test(suggestion) ? 'practice'
      : /^find/i.test(suggestion) ? 'search' : 'auto';
    setStudyMode(mode);
    handleSendMessage(suggestion, mode);
  };
  const clearChat = () => {
    lastRequestRef.current += 1;
    studyStateRef.current = null;
    setStudyMode('auto');
    setInputMessage('');
    setIsLoading(false);
    setIsTyping(false);
    setPdfStatus('');
    setSessionId(newSession());
    setMessages([
      {
        id: 1,
        type: 'ai',
        content: 'Hi! I\'m your SmartPYQ study assistant. Choose your stream and semester for a personalized exam plan, analyze real PYQs, practice, search the live library, or ask any doubt in Hindi or English.',
        timestamp: new Date().toISOString(),
        suggestions: [
          "Plan my exam",
          "Analyze Statistics semester 5",
          "Find RDBMS papers 2023",
          "Practice RDBMS questions",
          "Explain recursion with examples"
        ]
      }
    ]);
  };
  const canExport = !isLoading && !pdfBusy && messages.some(m => m.type === 'ai' && m.id !== 1 && !m.isError);
  const chooseMode = (mode) => {
    if (mode !== studyMode) studyStateRef.current = null;
    setStudyMode(mode);
  };
  const openQuickTool = (mode) => {
    chooseMode(studyMode === mode ? 'auto' : mode);
    if (!isMobile) inputRef.current?.focus({ preventScroll: true });
  };
  const fillStarter = (starter) => {
    studyStateRef.current = null;
    setStudyMode(starter.mode);
    setInputMessage(starter.prompt);
    inputRef.current?.focus({ preventScroll: true });
  };
  const empty = messages.length === 1;
  const tools = (className) => (
    <div className={className} role="group" aria-label="Study tools">
      {quickTools.map(({Icon, mode, title}) => (
        <button key={mode} type="button" aria-pressed={studyMode === mode} disabled={isLoading}
          onClick={() => openQuickTool(mode)}><Icon size={17} aria-hidden="true" /><span>{title}</span></button>
      ))}
    </div>
  );
  const suggestions = (className) => (
    <div className={className} aria-label="Suggested questions">
      {starters.map(starter => <button key={starter.label} type="button" onClick={() => fillStarter(starter)}>{starter.label}</button>)}
    </div>
  );
  const pdfClick = () => exportPdf(messages.filter(m => m.id !== 1));
  return (
    <div ref={pageRef} className="ai-page">
      <header className="ai-mobile-header">
        <Link className="ai-mobile-brand" to="/" aria-label="SmartPYQ Home">
          <img src="/smartpyq-mark.svg" width="31" height="31" alt="" />
          <span>SmartPYQ</span><small>AI</small>
        </Link>
        <div className="ai-mobile-actions">
          {canExport && <button type="button" aria-label="Download answers (PDF)" title="Download PDF" onClick={pdfClick}><Download size={19} aria-hidden="true" /></button>}
          <button type="button" aria-label="New chat" title="New chat" onClick={clearChat}><PenSquare size={19} aria-hidden="true" /></button>
          <Link className="ai-account" to={isAdmin ? '/admin' : '/profile'} aria-label={isAdmin ? 'Admin dashboard' : 'Account profile'}><UserRound size={18} aria-hidden="true" /></Link>
        </div>
      </header>
      <div className="ai-desktop-header">
        <div className="ai-desktop-title"><h1>SmartPYQ AI</h1><span>Hindi &amp; English</span></div>
        <div className="ai-desktop-actions">
          <button type="button" disabled={!canExport} onClick={pdfClick}><Download size={16} aria-hidden="true" /> {pdfBusy ? 'Preparing PDF…' : 'Download PDF'}</button>
          <button type="button" onClick={clearChat}><Plus size={18} aria-hidden="true" /> New chat</button>
        </div>
      </div>
      {pdfStatus && <p className="ai-pdf-status" role="status">{pdfStatus}</p>}
      <div className={`ai-stage${empty ? ' ai-stage--empty' : ''}`}>
        <div ref={messagesRef} className="ai-conversation" role="log" aria-live="polite" aria-label="AI assistant conversation">
          {empty && (
            <div className="ai-welcome">
              <span className="ai-hero-mark"><Sparkles size={28} aria-hidden="true" /></span>
              <h2>What are you studying?</h2>
              <p>Ask for an exam plan, PYQ analysis, practice questions, or past papers in Hindi or English.</p>
              {tools('ai-mobile-quick-tools')}
              {suggestions('ai-mobile-starters')}
            </div>
          )}
                <AnimatePresence>
                  {messages.map((message) => (
                    <motion.div
                      key={message.id}
                      data-message-id={message.id}
                      className={`ai-message ai-message--${message.type} ${message.id === 1 ? 'ai-message--initial' : ''} flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
                      initial={false}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: -20, scale: 0.95 }}
                      transition={{ duration: 0.3 }}
                    >
                      <div className={`ai-message-content max-w-[80%] ${message.type === 'user' ? 'order-2' : 'order-1'}`}>
                        {message.type === 'ai' && (
                          <div className="flex items-center mb-2">
                            <span className="ai-message-mark"><Sparkles size={16} aria-hidden="true" /></span>
                            <span className="ai-message-author">SmartPYQ AI</span>
                          </div>
                        )}
                        <div
                          className={`ai-message-bubble rounded-2xl px-4 py-3 ${
                            message.type === 'user'
                              ? 'bg-linear-to-r from-brand-600 to-accent-600 text-white'
                              : message.isError
                              ? 'bg-red-50 text-red-800 border border-red-200'
                              : 'bg-white/10 text-white'
                          }`}
                          role={message.isError ? 'alert' : undefined}
                        >
                          {message.type === 'ai' && !message.isError && message.id !== 1
                            ? <ChatMarkdown content={message.content} />
                            : <div className="whitespace-pre-wrap">{message.content}</div>}
                          {message.isError && message.retryPrompt && (
                            <button
                              type="button"
                              onClick={() => handleSendMessage(message.retryPrompt, message.retryMode, message.retryState)}
                              disabled={isLoading}
                              aria-label="Retry the last message"
                              className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-white/70 px-3 py-2 text-sm font-medium text-red-800 hover:bg-white disabled:opacity-60"
                            >
                              Try again
                            </button>
                          )}
                        </div>
                        {message.type === 'ai' && message.id !== 1 && !message.isError && (
                          <button type="button" disabled={pdfBusy} className="mt-2 btn btn-sm btn-secondary"
                            onClick={() => exportPdf([messages[messages.indexOf(message) - 1], message].filter(Boolean))}>
                            Download answer PDF
                          </button>
                        )}
                        {/* AI Suggestions */}
                        {message.type === 'ai' && message.suggestions && (
                          <motion.div 
                            className="ai-followups mt-3 flex flex-wrap gap-2"
                            initial={false}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ duration: 0.3, delay: 0.2 }}
                          >
                            {message.suggestions.map((suggestion, index) => (
                              <motion.button
                                key={index}
                                onClick={() => handleSuggestionClick(suggestion)}
                                disabled={isLoading}
                                className="btn btn-sm btn-ghost btn-pill"
                              >
                                {suggestion}
                              </motion.button>
                            ))}
                          </motion.div>
                        )}
                      </div>
                    </motion.div>
                  ))}
                </AnimatePresence>
                {/* Typing Indicator */}
                <AnimatePresence>
                  {isTyping && (
                    <motion.div
                      className="flex justify-start"
                      initial={false}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -20 }}
                      transition={{ duration: 0.3 }}
                    >
                      <div className="max-w-[80%]">
                        <div className="flex items-center mb-2">
                          <span className="ai-message-mark"><Sparkles size={16} aria-hidden="true" /></span>
                          <span className="text-xs text-gray-300">typing…</span>
                        </div>
                        <div className="bg-white/10 rounded-2xl px-4 py-3">
                          <div className="flex space-x-1">
                            <div className="w-2 h-2 bg-white/30 rounded-full animate-pulse"></div>
                            <div className="w-2 h-2 bg-white/30 rounded-full animate-pulse" style={{ animationDelay: '0.1s' }}></div>
                            <div className="w-2 h-2 bg-white/30 rounded-full animate-pulse" style={{ animationDelay: '0.2s' }}></div>
                          </div>
                        </div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>

          <div ref={messagesEndRef} />
        </div>
        <form className="ai-composer" onSubmit={(event) => { event.preventDefault(); handleSendMessage(); }}>
          <div className="ai-composer-box">
            <textarea ref={inputRef} id="ai-page-message" aria-label="Ask the AI assistant"
              value={inputMessage} onChange={(event) => setInputMessage(event.target.value)} onKeyDown={handleKeyPress}
              placeholder={studyMode === 'auto' ? 'Ask anything in Hindi or English, or pick a study tool…' : isMobile ? mobilePlaceholders[studyMode] : studyPlaceholder(studyMode)}
              rows={1} enterKeyHint="enter" disabled={isLoading} maxLength={3500} />
            <div className="ai-composer-controls">
              {tools('ai-desktop-tools')}
              <div className="ai-mobile-mode">
                <label className="sr-only" htmlFor="ai-mobile-mode">Study mode</label>
                <select id="ai-mobile-mode" value={studyMode} disabled={isLoading} onChange={e => chooseMode(e.target.value)}>
                  {studyModes.map(({id,label}) => <option key={id} value={id}>{({plan:'Plan',analysis:'Analyze',practice:'Practice',search:'Search',doubt:'Ask AI',auto:'Auto'})[id] || label}</option>)}
                </select>
                <ChevronDown size={14} aria-hidden="true" />
              </div>
              <div className="ai-composer-actions">
                <label className="ai-language">
                  <Languages size={16} aria-hidden="true" />
                  <span className="sr-only">Answer language</span>
                  <select value={language} onChange={event => setLanguage(event.target.value)} disabled={isLoading} aria-label="Answer language">
                    <option value="auto">{isMobile ? "EN / हिंदी" : "English / हिंदी"}</option>
                    <option value="en">English</option>
                    <option value="hi">हिंदी में</option>
                  </select>
                  <ChevronDown size={13} aria-hidden="true" />
                </label>
                <button type="submit" className="ai-send" aria-label="Send message" title="Send message" disabled={!inputMessage.trim() || isLoading}>
                  {isLoading ? <Loader2 size={20} className="animate-spin" aria-hidden="true" /> : <ArrowUp size={22} aria-hidden="true" />}
                </button>
              </div>
            </div>
          </div>
          {empty && suggestions('ai-desktop-starters')}
        </form>
      </div>
      <p className="ai-footer-note">Model papers are revision suggestions, not guaranteed exam questions.<span> · Enter to send</span></p>
    </div>
  );
};
export default AIPage;
