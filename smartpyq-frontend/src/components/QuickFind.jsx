import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import * as Dialog from '@radix-ui/react-dialog';
import { ArrowRight, Search, X } from 'lucide-react';
import { buildNavItems } from '../lib/navItems';
import { useSmartPYQIntroSafe } from './intro/IntroExperienceContext';

// A quick find action, not another navigation destination. Radix supplies focus
// trapping, Escape dismissal, background inertness and return focus.
export default function QuickFind() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const input = useRef(null);
  const trigger = useRef(null);
  const previousFocus = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();
  const introActive = useSmartPYQIntroSafe()?.introActive;
  const items = buildNavItems();
  const openSearch = () => {
    previousFocus.current = document.activeElement;
    setOpen(true);
  };

  useEffect(() => {
    const shortcut = event => {
      if (introActive || event.defaultPrevented || !(event.ctrlKey || event.metaKey) || event.altKey || event.key.toLowerCase() !== 'k') return;
      // Do not steal focus from another open dialog (for example PDF preview).
      if (!open && document.querySelector('[role="dialog"][aria-modal="true"], [data-state="open"][role="dialog"]')) return;
      event.preventDefault();
      if (!open) {
        previousFocus.current = document.activeElement;
        setOpen(true);
      }
    };
    document.addEventListener('keydown', shortcut);
    return () => document.removeEventListener('keydown', shortcut);
  }, [introActive, open]);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname, location.search]);

  function onOpenChange(next) {
    if (next) openSearch();
    else setOpen(false);
  }

  function search(event) {
    event.preventDefault();
    setOpen(false);
    const term = query.trim();
    navigate(term ? '/pyq?q=' + encodeURIComponent(term) : '/pyq');
    setQuery('');
  }

  return (
    <Dialog.Root open={open && !introActive} onOpenChange={onOpenChange}>
      <Dialog.Trigger asChild>
        <button ref={trigger} type="button" className="quick-find-trigger" aria-label="Quick find papers and tools" title="Quick find (Ctrl or ⌘ K)" aria-keyshortcuts="Control+K Meta+K">
          <Search size={19} strokeWidth={1.8} aria-hidden="true" />
          <span className="quick-find-trigger-label">Find</span>
          <kbd aria-hidden="true">⌘/Ctrl K</kbd>
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="quick-find-overlay" />
        <Dialog.Content className="quick-find" onOpenAutoFocus={event => {
          event.preventDefault();
          input.current?.focus();
        }} onCloseAutoFocus={event => {
          event.preventDefault();
          const target = previousFocus.current;
          if (target instanceof HTMLElement && target.isConnected && target !== document.body) target.focus();
          else trigger.current?.focus();
        }}>
          <div className="quick-find-head">
            <div>
              <Dialog.Title className="quick-find-title">Quick find</Dialog.Title>
              <Dialog.Description>Search question papers or open a study tool.</Dialog.Description>
            </div>
            <Dialog.Close asChild><button className="quick-find-close" type="button" aria-label="Close quick find"><X size={20} aria-hidden="true" /></button></Dialog.Close>
          </div>
          <form className="quick-find-form" onSubmit={search} role="search">
            <label className="quick-find-field">
              <Search size={19} aria-hidden="true" />
              <input ref={input} type="search" name="q" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search papers by subject or year" placeholder="Mathematics, DBMS, 2025…" autoComplete="off" />
            </label>
            <button className="study-primary" type="submit">Search papers</button>
          </form>
          <p className="quick-find-section">Study tools</p>
          <div className="quick-find-links">
            {items.map(({name, href, icon: Icon}) => (
              <Link key={href} to={href} className="quick-find-link" onClick={() => { setOpen(false); setQuery(''); }}>
                <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
                <span>{name}</span><ArrowRight size={16} className="quick-find-arrow" aria-hidden="true" />
              </Link>
            ))}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
