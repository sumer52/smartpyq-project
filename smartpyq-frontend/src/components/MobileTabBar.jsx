import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  EllipsisHorizontalIcon, XMarkIcon, UserIcon, BookmarkIcon,
  ClockIcon, Cog6ToothIcon, ArrowRightOnRectangleIcon,
  ChatBubbleLeftRightIcon, ShieldCheckIcon, CloudArrowUpIcon, SparklesIcon, AcademicCapIcon,
} from '@heroicons/react/24/outline';
import { useAuth } from '../contexts/AuthContext';
import { buildNavItems } from '../lib/navItems';
import { useChatOpen, requestChatToggle } from '../lib/chatLauncher';

/**
 * Primary navigation for phones (<768px). Four destinations plus More, which
 * opens a sheet with the account and secondary links. The sheet closes on every
 * route change and on Escape, so it cannot trap the page.
 */
const MobileTabBar = () => {
  const { isAdmin, isAuthenticated, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const chatOpen = useChatOpen();
  const [moreOpen, setMoreOpen] = useState(false);

  // One mobile bar on every page: Home, Papers, Practice, AI assistant, More.
  // The AI cell opens the chat panel instead of the analysis page.
  const allItems = buildNavItems(isAdmin);
  const navItems = ['/', '/pyq', '/intelligence', '/ai'].map(href => allItems.find(item => item.href === href)).filter(Boolean);

  useEffect(() => setMoreOpen(false), [location.pathname, location.search]);

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onKey = (event) => { if (event.key === 'Escape') setMoreOpen(false); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [moreOpen]);

  const handleHomeClick = (event) => {
    event.preventDefault();
    navigate('/', { viewTransition: true });
  };

  const handleLogout = () => {
    logout();
    setMoreOpen(false);
    navigate('/', { viewTransition: true });
  };

  const moreActive = moreOpen || ['/practice', '/profile', '/my-papers', '/analysis-history', '/admin', '/saved-papers'].some(
    (path) => location.pathname === path || location.pathname.startsWith(`${path}/`),
  );

  const moreLinks = [
    { to: '/my-papers', label: 'Contribute', icon: CloudArrowUpIcon },
    { to: '/practice', label: 'Practice', icon: AcademicCapIcon },
    { to: '/profile?tab=saved', label: 'Saved papers', icon: BookmarkIcon },
    { to: '/profile?tab=activity', label: 'My activity', icon: ClockIcon },
    { to: '/profile', label: 'Profile', icon: UserIcon },
    { to: '/profile?tab=settings', label: 'Settings', icon: Cog6ToothIcon },
  ];

  return (
    <>
      {moreOpen && (
        <div className="fixed inset-0 z-[60] md:hidden" role="dialog" aria-modal="true" aria-label="More navigation">
          <button
            type="button"
            className="absolute inset-0 bg-black/60"
            aria-label="Close menu"
            onClick={() => setMoreOpen(false)}
          />
          <div className="absolute left-3 right-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] rounded-2xl bg-[#15121B] border border-white/10 shadow-2xl p-2">
            <div className="flex items-center justify-between px-2 py-2">
              <span className="text-sm font-semibold text-white">More</span>
              <button
                type="button"
                onClick={() => setMoreOpen(false)}
                className="inline-flex items-center justify-center h-10 w-10 rounded-lg text-gray-300 hover:text-white hover:bg-white/10"
                aria-label="Close menu"
              >
                <XMarkIcon className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>

            <nav aria-label="More destinations">
              {moreLinks.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    viewTransition
                    onClick={() => setMoreOpen(false)}
                    className="flex items-center gap-3 min-h-[48px] px-3 rounded-lg text-sm text-gray-200 hover:bg-white/10"
                  >
                    <Icon className="h-5 w-5 text-brand-300" aria-hidden="true" />
                    {item.label}
                  </Link>
                );
              })}

              <button
                type="button"
                onClick={() => { setMoreOpen(false); requestChatToggle(); }}
                className="w-full flex items-center gap-3 min-h-[48px] px-3 rounded-lg text-sm text-gray-200 hover:bg-white/10"
              >
                <ChatBubbleLeftRightIcon className="h-5 w-5 text-brand-300" aria-hidden="true" />
                AI assistant
              </button>

              {isAdmin && (
                <Link
                  to="/admin"
                  viewTransition
                  onClick={() => setMoreOpen(false)}
                  className="flex items-center gap-3 min-h-[48px] px-3 rounded-lg text-sm text-emerald-300 hover:bg-white/10"
                >
                  <ShieldCheckIcon className="h-5 w-5" aria-hidden="true" />
                  Admin dashboard
                </Link>
              )}

              {isAuthenticated && (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-full flex items-center gap-3 min-h-[48px] px-3 rounded-lg text-sm text-red-300 hover:bg-red-500/10"
                >
                  <ArrowRightOnRectangleIcon className="h-5 w-5" aria-hidden="true" />
                  Log out
                </button>
              )}
            </nav>
          </div>
        </div>
      )}

      <nav className="mtb" aria-label="Primary navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          if (item.action === 'chat') {
            return (
              <button
                key={item.name}
                type="button"
                onClick={requestChatToggle}
                className={'mtb__item' + (chatOpen ? ' mtb__item--active' : '')}
                aria-expanded={chatOpen}
                aria-label={chatOpen ? 'Close the AI assistant' : 'Open the AI assistant'}
              >
                <Icon className="mtb__icon" aria-hidden="true" />
                <span className="mtb__label">AI</span>
              </button>
            );
          }
          const active = item.name === 'Home'
            ? location.pathname === '/'
            : location.pathname === item.href || location.pathname.startsWith(`${item.href}/`) || (item.href === '/pyq' && location.pathname.startsWith('/paper/'));
          return (
            <Link
              key={item.name}
              to={item.href}
              viewTransition
              onClick={item.name === 'Home' ? handleHomeClick : undefined}
              className={'mtb__item' + (active ? ' mtb__item--active' : '')}
              aria-current={active ? 'page' : undefined}
            >
              <Icon className="mtb__icon" aria-hidden="true" />
              <span className="mtb__label">{item.href === '/intelligence' ? 'Analysis' : item.href === '/ai' ? 'AI' : item.href === '/pyq' ? 'Papers' : item.name}</span>
            </Link>
          );
        })}

        <button
          type="button"
          onClick={() => setMoreOpen((open) => !open)}
          className={'mtb__item' + (moreActive ? ' mtb__item--active' : '')}
          aria-expanded={moreOpen}
          aria-haspopup="dialog"
          aria-label="More navigation"
        >
          <EllipsisHorizontalIcon className="mtb__icon" aria-hidden="true" />
          <span className="mtb__label">More</span>
        </button>
      </nav>
    </>
  );
};

export default MobileTabBar;

