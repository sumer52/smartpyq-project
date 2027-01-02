import { useEffect, useState } from 'react';
import { MessageCircle, Loader2, RotateCcw } from 'lucide-react';
import { requestChatToggle, useChatOpen } from '../lib/chatLauncher';

/** Download the full floating conversation only when requested. Keep it
 * mounted after first use so closing the widget never discards a conversation. */
export default function DeferredChatWidget() {
  const open = useChatOpen();
  const [Widget, setWidget] = useState(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!open || Widget) return;
    let active = true;
    setError(false);
    import('./ChatWidget').then(({ default: Component }) => {
      if (active) setWidget(() => Component);
    }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [open, Widget, attempt]);
  if (Widget) return <Widget />;
  return (
    <div className="floating-chat">
      {open && error && <div className="chat-load-error" role="alert">
        Couldn't open the assistant. <button type="button" onClick={() => setAttempt(n => n + 1)}><RotateCcw size={14} aria-hidden="true"/> Retry</button>
      </div>}
      <button type="button" className="floating-chat__trigger btn btn-icon btn-lg w-14 h-14 btn-primary"
        onClick={requestChatToggle} aria-label={open ? 'Close chat' : 'Ask SmartPYQ'} aria-expanded={open}
        aria-busy={open && !error} title={open ? 'Close chat' : 'Ask SmartPYQ'}>
        {open && !error ? <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" /> : <MessageCircle className="h-6 w-6" aria-hidden="true" />}
      </button>
    </div>
  );
}
