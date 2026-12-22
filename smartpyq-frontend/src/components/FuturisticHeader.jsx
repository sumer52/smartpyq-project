import { useState, useEffect, memo } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { CloudArrowUpIcon, UserIcon, ArrowRightOnRectangleIcon, Cog6ToothIcon, ShieldCheckIcon, BookmarkIcon } from '@heroicons/react/24/outline';
import { buildNavItems } from '../lib/navItems';
import { useAuth } from '../contexts/AuthContext';
import { useChatOpen, requestChatToggle } from '../lib/chatLauncher';
const FuturisticHeader = memo(() => {
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [entered, setEntered] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isAuthenticated, logout, isAdmin } = useAuth();
  const chatOpen = useChatOpen();
  
  
  useEffect(() => {
    const t = setTimeout(() => setEntered(true), 100);
    return () => clearTimeout(t);
  }, []);

  // Scrolled state: pill gains a stronger surface + shadow once the page
  // scrolls past the hero fold. rAF-throttled scroll listener.
  useEffect(() => {
    let raf = 0;
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        setScrolled(window.scrollY > 24);
        raf = 0;
      });
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);
  
  useEffect(() => {
    setShowUserMenu(false);
  }, [location.pathname, location.search]);
  useEffect(() => {
    if (!showUserMenu) return;
    const dismiss = (event) => { if (event.key === 'Escape') setShowUserMenu(false); };
    document.addEventListener('keydown', dismiss);
    return () => document.removeEventListener('keydown', dismiss);
  }, [showUserMenu]);
  const handleLogout = () => {
    logout();
    setShowUserMenu(false);
    navigate('/', { viewTransition: true });
  };

  // The whole student platform is public — no login needed for any of it.
  // Signed-in admins work from the Dashboard: the header swaps the Home link
  // for a prominent Dashboard button instead.
  // Shared with the mobile tab bar so the two navigations can't drift apart.
  // One navigation for the whole site, Home included.
  const navItems = buildNavItems(isAdmin);

  // Only highlight the item whose href exactly matches the current path
  const isActive = (item) => location.pathname === item.href ||
    (item.href === '/pyq' && location.pathname.startsWith('/paper/')) ||
    (item.href === '/intelligence' && ['/analyze', '/repeated-questions', '/analysis-history'].includes(location.pathname));

  return (
    <header className={'fh ' + (entered ? 'fh--entered' : '') + (scrolled ? ' fh--scrolled' : '')} role='banner'
      style={{ viewTransitionName: 'site-header' }}>
      <div className='fh__pill'>
        <Link to='/' viewTransition className='fh__logo' aria-label='SmartPYQ Home'>
          <img src='/logo-mark.webp' alt='SmartPYQ' className='fh__logo-img' width='256' height='256' />
          <span className='fh__wordmark' aria-hidden='true'>Smart<span className='fh__wordmark-strong'>PYQ</span></span>
        </Link>

        <nav className='fh__nav' role='navigation' aria-label='Main navigation'>
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = isActive(item);
            if (item.action === 'chat') {
              return (
                <button
                  key={item.name}
                  type='button'
                  onClick={requestChatToggle}
                  className={'fh__nav-item' + (chatOpen ? ' fh__nav-item--active' : '')}
                  aria-expanded={chatOpen}
                  aria-label={chatOpen ? 'Close the AI assistant' : 'Open the AI assistant'}>
                  <Icon aria-hidden='true' className='fh__nav-icon' />
                  <span className='fh__nav-label'>{item.name}</span>
                </button>
              );
            }
            return (
              <Link key={item.name} to={item.href} viewTransition
                className={'fh__nav-item' + (active ? ' fh__nav-item--active' : '')}
                aria-current={active ? 'page' : undefined}>
                <Icon aria-hidden='true' className='fh__nav-icon' />
                <span className='fh__nav-label'>{item.name}</span>
                {active && <motion.div className='fh__nav-indicator' layoutId='fh-indicator'
                  transition={{ type: 'spring', stiffness: 350, damping: 30 }} />}
              </Link>
            );
          })}
        </nav>

        <div className='fh__right'>
          {isAuthenticated && isAdmin ? (
            <div className='relative flex items-center gap-2'>
              <Link to='/admin' viewTransition className='fh__login' aria-label='Admin Dashboard' style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.25), rgba(5,150,105,0.2))', borderColor: 'rgba(16,185,129,0.4)', color: '#34D399' }}>
                Dashboard
              </Link>
              <button onClick={() => setShowUserMenu(!showUserMenu)} className='fh__avatar-btn' aria-label='Admin menu' aria-expanded={showUserMenu}>
                <div className='fh__avatar'>{user?.name?.charAt(0)?.toUpperCase() || 'A'}</div>
              </button>
              <AnimatePresence>
                {showUserMenu && (
                  <motion.div className='fh__dropdown' initial={{ opacity: 0, y: -8, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: 0.95 }} transition={{ duration: 0.15 }}>
                    <div className='fh__dd-head'>
                      <p className='fh__dd-name'>{user?.name}</p>
                      <p className='fh__dd-course'>Administrator</p>
                    </div>
                    <Link to='/admin' viewTransition className='fh__dd-item text-emerald-400' onClick={() => setShowUserMenu(false)}><ShieldCheckIcon className='h-4 w-4' /> Admin Dashboard</Link>
                    <Link to='/admin/upload' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><CloudArrowUpIcon className='h-4 w-4' /> Upload PDF</Link>
                    <hr className='border-white/[0.06] my-1' />
                    <button onClick={handleLogout} className='fh__dd-item text-red-400 hover:bg-red-500/10'><ArrowRightOnRectangleIcon className='h-4 w-4' /> Logout</button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ) : isAuthenticated ? (
            <div className='relative flex items-center gap-2'>
              <button onClick={() => setShowUserMenu(!showUserMenu)} className='fh__avatar-btn' aria-label='Profile menu' aria-expanded={showUserMenu}>
                <div className='fh__avatar'>{user?.name?.charAt(0)?.toUpperCase() || 'S'}</div>
              </button>
              <AnimatePresence>
                {showUserMenu && (
                  <motion.div className='fh__dropdown' initial={{ opacity: 0, y: -8, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: 0.95 }} transition={{ duration: 0.15 }}>
                    <div className='fh__dd-head'>
                      <p className='fh__dd-name'>{user?.name}</p>
                      <p className='fh__dd-course'>{user?.email || 'Student'}</p>
                    </div>
                    <Link to='/profile' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><UserIcon className='h-4 w-4' /> Profile</Link>
                    <Link to='/profile?tab=saved' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><BookmarkIcon className='h-4 w-4' /> Saved papers</Link>
                    <Link to='/profile?tab=settings' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><Cog6ToothIcon className='h-4 w-4' /> Settings</Link>
                    <hr className='border-white/[0.06] my-1' />
                    <button onClick={handleLogout} className='fh__dd-item text-red-400 hover:bg-red-500/10'><ArrowRightOnRectangleIcon className='h-4 w-4' /> Logout</button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ) : (
            <Link to='/profile' viewTransition className='fh__avatar-btn' aria-label='Open profile and saved papers' title='Profile'>
              <span className='fh__avatar'><UserIcon className='h-4 w-4' aria-hidden='true' /></span>
            </Link>
          )}
        </div>
      </div>
      {showUserMenu && <div className='fixed inset-0 z-40' onClick={() => setShowUserMenu(false)} />}
    </header>
  );
});

// Demo-mode badge. Rendered OUTSIDE <header> on purpose: the header has a
// transform (entrance animation), which makes it the containing block for
// position:fixed descendants — a fixed badge inside it gets positioned
// relative to the header and overlaps the nav links. From here it anchors to
// the real viewport, bottom-center, where it collides with nothing.
const DemoModeBadge = () => {
  const { isAuthenticated, isDemoUser } = useAuth();
  if (!(isAuthenticated && isDemoUser)) return null;
  return (
    <div className="demo-mode-badge" role="status">
      <span aria-hidden="true">🎯</span>
      Demo Mode — Full Access
    </div>
  );
};

const HeaderWithDemoBadge = (props) => (
  <>
    <FuturisticHeader {...props} />
    <DemoModeBadge />
  </>
);

export default HeaderWithDemoBadge;

