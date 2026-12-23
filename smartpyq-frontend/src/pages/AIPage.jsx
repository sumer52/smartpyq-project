import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, GraduationCap, BarChart3, BookOpen, Search, MessageCircle, Download, Plus, ChevronDown, ArrowUp } from 'lucide-react';
import { apiClient, downloadStudyPdf, isPdfRequest, pdfAnswerPrompt, syncChatPractice } from '../lib/api';
import ChatMarkdown from '../components/chat/ChatMarkdown';
import StudyTools, { studyModes, studyPlaceholder } from '../components/chat/StudyTools';
import { contextualPrompt } from '../lib/contextualPrompt';
import { useSearchParams } from 'react-router-dom';
import MagneticButton from '../components/ui/MagneticButton';
import CursorGlow from '../components/ui/CursorGlow';
import BorderBeam from '../components/ui/BorderBeam';
import { STUDY_MODES } from '../lib/studyLinks';
import './AIPage.css';

const mobileChat = () => window.matchMedia('(max-width: 767px)').matches;
const quickTools = [
  { Icon: GraduationCap, mode: 'plan', title: 'Plan my exam', description: 'Section A & B', prompt: 'Plan my exam' },
  { Icon: BarChart3, mode: 'analysis', title: 'Analyze PYQs', description: 'Repeated questions', prompt: '' },
  { Icon: BookOpen, mode: 'practice', title: 'Practice', description: 'One question at a time', prompt: '' },
  { Icon: Search, mode: 'search', title: 'Find papers', description: 'Search by subject or year', prompt: '' },
];
const mobilePlaceholders = {
  auto: 'Ask anything…', plan: 'Tell me your stream…',
  analysis: 'Subject and semester…', practice: 'What will you practice?',
  search: 'Search papers or questions…', doubt: 'Ask your doubt…',
};

const AIPage = () => {
  const [isMobile, setIsMobile] = useState(mobileChat);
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
  const [sessionId] = useState(() => `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`);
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
    input.style.height = `${Math.min(120, Math.max(48, input.scrollHeight))}px`;
  }, [inputMessage, isMobile]);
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
      const data = await apiClient.simpleChat(contextualPrompt(pdfAnswerPrompt(text), messages), sessionId, {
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
          : data.study_state?.mode === 'analysis' && data.study_state.paper_ids.length
            ? ['Practice these papers', 'Show marks weightage']
            : data.study_state?.mode === 'search' && data.study_state.paper_ids.length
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
    setStudyMode(mode);
    if (mode === 'doubt') studyStateRef.current = null;
  };
  const openQuickTool = ({mode, prompt}) => {
    studyStateRef.current = null;
    chooseMode(mode);
    if (mode === 'plan') { handleSendMessage(prompt, mode, null); return; }
    setInputMessage(prompt);
    inputRef.current?.focus({ preventScroll: true });
  };
  return (
    <div ref={pageRef} className="ai-page min-h-screen">
      <div className="ai-mobile-header">
        <div className="ai-mobile-brand">
          <img src="/smartpyq-mark.svg" width="30" height="30" alt="" />
          <div><h1>SmartPYQ AI</h1><p>Study assistant</p></div>
        </div>
        <div className="ai-mobile-actions">
          <button type="button" aria-label="Download answers (PDF)" title="Download answers (PDF)"
            disabled={!canExport} onClick={() => exportPdf(messages.filter(m => m.id !== 1))}><Download size={20} aria-hidden="true" /></button>
          <button type="button" aria-label="New chat" title="New chat" onClick={clearChat}><Plus size={22} aria-hidden="true" /></button>
        </div>
        {pdfStatus && <p className="ai-mobile-pdf-status" role="status">{pdfStatus}</p>}
      </div>
      {/* Header */}
      <div className="ai-desktop-header bg-white/5 border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3">
          <motion.div
            initial={false}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
          >
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <h1 className="text-xl sm:text-2xl font-bold text-white mb-1 flex items-center gap-2">
                  <Sparkles className="h-6 w-6 text-brand-400" /> SmartPYQ AI Assistant
                </h1>
                <p className="text-sm text-gray-300">
                  Exam plans, PYQ analysis, practice and answers in Hindi or English.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
              <button type="button" className="btn btn-sm btn-secondary"
                disabled={!canExport}
                onClick={() => exportPdf(messages.filter(m => m.id !== 1))}>
                {pdfBusy ? 'Preparing PDF…' : 'Download answers (PDF)'}
              </button>
              {pdfStatus && <span role="status" className="text-sm text-gray-300">{pdfStatus}</span>}
              <motion.button
                onClick={clearChat}
                className="btn btn-sm btn-ghost"
              >
                New chat
              </motion.button>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
      <div className="ai-layout max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 sm:py-8">
        <div className="ai-grid grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* Chat Interface */}
          <div className="ai-chat-column lg:col-span-3">
            <BorderBeam className="ai-chat-frame rounded-xl" colorFrom="rgba(124,58,237,0.2)" colorTo="rgba(246,80,59,0.15)">
            <CursorGlow
              className="ai-chat-surface bg-white/5 rounded-xl shadow-xs border border-white/10 h-[max(340px,calc(100dvh-340px))] sm:h-[clamp(440px,65dvh,660px)]"
              contentClassName="flex h-full min-h-0 flex-col"
              glowColor="rgba(124,58,237,0.06)"
            >
              {/* Chat Messages */}
              <div
                ref={messagesRef}
                className="ai-conversation flex-1 min-h-0 overflow-y-auto p-3 sm:p-6 space-y-4"
                role="log"
                aria-live="polite"
                aria-label="AI assistant conversation"
              >
                {messages.length === 1 && (
                  <div className="ai-mobile-welcome">
                    <img src="/smartpyq-mark.svg" alt="" width="48" height="48" />
                    <h2>What are you studying?</h2>
                    <p>Choose a study tool, or ask a question in Hindi or English.</p>
                    <div className="ai-quick-tools">
                      {quickTools.map(({Icon, ...tool}) => (
                        <button key={tool.mode} type="button" onClick={() => openQuickTool(tool)}>
                          <Icon size={19} aria-hidden="true" />
                          <span><strong>{tool.title}</strong><small>{tool.description}</small></span>
                        </button>
                      ))}
                    </div>
                    <p className="ai-welcome-note">Model papers are revision suggestions, not guaranteed exam questions.</p>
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
                            <div className="w-8 h-8 bg-linear-to-r from-brand-500 to-accent-500 rounded-full flex items-center justify-center text-white text-sm font-medium mr-2">
                              AI
                            </div>
                            <span className="text-xs text-gray-500">
                              {new Date(message.timestamp).toLocaleTimeString()}
                            </span>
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
                        {message.type === 'user' && (
                          <div className="flex items-center justify-end mt-2">
                            <span className="text-xs text-gray-500 mr-2">
                              {new Date(message.timestamp).toLocaleTimeString()}
                            </span>
                            <div className="w-6 h-6 bg-white/20 rounded-full flex items-center justify-center text-white text-xs">
                              U
                            </div>
                          </div>
                        )}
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
                          <div className="w-8 h-8 bg-linear-to-r from-brand-500 to-accent-500 rounded-full flex items-center justify-center text-white text-sm font-medium mr-2">
                            AI
                          </div>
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
              {/* Input Area */}
              <div className="ai-composer border-t border-white/10 p-2.5 sm:p-4">
                <div className="ai-desktop-modes"><StudyTools mode={studyMode} disabled={isLoading} onChange={(mode) => {
                  chooseMode(mode);
                  inputRef.current?.focus({ preventScroll: true });
                }} /></div>
                <div className="ai-mobile-mode">
                  <label htmlFor="ai-mobile-mode">Study mode</label>
                  <div className="ai-mode-select">
                    <select id="ai-mobile-mode" aria-label="Study mode" value={studyMode}
                      onChange={(e) => chooseMode(e.target.value)} disabled={isLoading}>
                      {studyModes.map(({id, label}) => <option key={id} value={id}>{id === 'auto' ? 'Auto · All tools' : label}</option>)}
                    </select>
                    <ChevronDown size={16} aria-hidden="true" />
                  </div>
                </div>
                <div className="ai-composer-row flex items-end space-x-3">
                  <div className="ai-input-wrap flex-1">
                    <textarea
                      ref={inputRef}
                      id="ai-page-message"
                      aria-label="Ask the AI assistant"
                      value={inputMessage}
                      onChange={(e) => setInputMessage(e.target.value)}
                      onKeyDown={handleKeyPress}
                      placeholder={isMobile ? mobilePlaceholders[studyMode] || mobilePlaceholders.auto : studyPlaceholder(studyMode)}
                      className="w-full px-4 py-3 border border-white/15 rounded-xl focus:ring-2 focus:ring-brand-500/50 focus:border-brand-500/50 resize-none transition-colors bg-white/5 text-white placeholder-gray-500"
                      rows={1}
                      enterKeyHint="enter"
                      style={{ minHeight: '48px', maxHeight: '120px' }}
                      disabled={isLoading}
                    />
                  </div>
                  <MagneticButton
                    onClick={() => handleSendMessage()}
                    disabled={!inputMessage.trim() || isLoading}
                    aria-label="Send message"
                    title="Send message"
                    className="ai-send btn btn-primary btn-lg"
                  >
                    {isLoading ? (
                      <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                    ) : (
                      <svg className="ai-desktop-send h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                      </svg>
                    )}
                    {!isLoading && <ArrowUp className="ai-mobile-send" size={22} aria-hidden="true" />}
                  </MagneticButton>
                </div>
                <p className="ai-desktop-hint hidden sm:block text-xs text-gray-500 mt-2">
                  Press Enter to send, Shift+Enter for new line
                </p>
              </div>
            </CursorGlow>
            </BorderBeam>
          </div>
          {/* Sidebar */}
          <div className="ai-sidebar space-y-6">
            
            <section className="rounded-xl border border-white/10 bg-white/5 p-4">
              <h2 className="text-lg font-semibold text-white mb-3">Start studying</h2>
              <div className="divide-y divide-white/10">
                {[
                  {Icon:GraduationCap, label:'Plan my exam', mode:'plan', prompt:'Plan my exam'},
                  {Icon:BarChart3, label:'Analyze repeated questions', mode:'analysis', prompt:'Analyze PYQ'},
                  {Icon:BookOpen, label:'Practice questions', mode:'practice', prompt:'Practice questions'},
                  {Icon:Search, label:'Search papers and questions', mode:'search', prompt:''},
                  {Icon:MessageCircle, label:'Ask a doubt', mode:'doubt', prompt:''}
                ].map(({Icon,label,mode,prompt}) => <button key={mode} type="button" disabled={isLoading} onClick={() => { studyStateRef.current = null; setStudyMode(mode); setInputMessage(prompt); inputRef.current?.focus({preventScroll:true}); }} className="flex w-full items-center gap-3 py-3 text-left text-sm text-gray-200 hover:text-white disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-brand-300 rounded"><Icon className="h-4 w-4 text-brand-300 shrink-0" aria-hidden="true" />{label}</button>)}
              </div>
            </section>
            <section className="rounded-xl border border-white/10 bg-white/[0.03] p-4 text-sm text-gray-300 space-y-2">
              <h2 className="font-semibold text-white">About your results</h2>
              <p>New approved papers enter search and analysis after their questions are extracted.</p>
              <p>Model papers are revision suggestions, not guaranteed exam questions. AI-generated answers may need checking.</p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
};
export default AIPage;

