import { useState, useEffect, useRef, memo } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { UploadCloud as CloudArrowUpIcon, User as UserIcon, LogOut as ArrowRightOnRectangleIcon, Settings as Cog6ToothIcon, ShieldCheck as ShieldCheckIcon, Bookmark as BookmarkIcon } from 'lucide-react';
import QuickFind from './QuickFind';
import { buildNavItems, buildAdminNavItems, isNavActive } from '../lib/navItems';
import BrandMark from './BrandMark';
import { useAuth } from '../contexts/AuthContext';
const FuturisticHeader = memo(() => {
  const [showUserMenu, setShowUserMenu] = useState(false);
  const menuContainer = useRef(null);
  const menuTrigger = useRef(null);
  const [entered, setEntered] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isAuthenticated, logout, isAdmin } = useAuth();
  
  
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
    const dismiss = (event) => {
      if (event.key === 'Escape') {
        setShowUserMenu(false);
        menuTrigger.current?.focus();
      }
    };
    const outside = (event) => {
      if (!menuContainer.current?.contains(event.target)) setShowUserMenu(false);
    };
    document.addEventListener('keydown', dismiss);
    document.addEventListener('pointerdown', outside);
    return () => {
      document.removeEventListener('keydown', dismiss);
      document.removeEventListener('pointerdown', outside);
    };
  }, [showUserMenu]);
  const handleLogout = () => {
    logout();
    setShowUserMenu(false);
    navigate('/', { viewTransition: true });
  };

  const adminMode = isAdmin && location.pathname.startsWith('/admin');
  const navItems = adminMode ? buildAdminNavItems() : buildNavItems();
  const isActive = (item) => isNavActive(item, location.pathname);

  return (
    <header className={'fh ' + (entered ? 'fh--entered' : '') + (scrolled ? ' fh--scrolled' : '')} role='banner'
      style={{ viewTransitionName: 'site-header' }}>
      <div className='fh__pill'>
        <Link to='/' viewTransition className='fh__logo' aria-label='SmartPYQ Home'>
          <BrandMark className='fh__logo-img' size={44} />
          <span className='fh__wordmark' aria-hidden='true'>Smart<span className='fh__wordmark-strong'>PYQ</span></span>
        </Link>

        <nav className='fh__nav' aria-label={adminMode ? 'Admin navigation' : 'Main navigation'}>
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = isActive(item);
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
          {!adminMode && location.pathname !== '/admin/login' && <QuickFind />}
          {isAuthenticated && isAdmin ? (
            <div ref={menuContainer} className='relative flex items-center gap-2'>
              {!adminMode && <Link to='/admin' viewTransition className='fh__login' aria-label='Admin Dashboard'>Dashboard</Link>}
              <button ref={menuTrigger} type='button' onClick={() => setShowUserMenu(!showUserMenu)} className='fh__avatar-btn' aria-label='Admin menu' aria-expanded={showUserMenu} aria-controls={showUserMenu ? 'fh-account-menu' : undefined}>
                <div className='fh__avatar'>{user?.name?.charAt(0)?.toUpperCase() || 'A'}</div>
              </button>
              <AnimatePresence>
                {showUserMenu && (
                  <motion.div id='fh-account-menu' className='fh__dropdown' initial={{ opacity: 0, y: -8, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: 0.95 }} transition={{ duration: 0.15 }}>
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
            <div ref={menuContainer} className='relative flex items-center gap-2'>
              <button ref={menuTrigger} type='button' onClick={() => setShowUserMenu(!showUserMenu)} className='fh__avatar-btn' aria-label='Profile menu' aria-expanded={showUserMenu} aria-controls={showUserMenu ? 'fh-account-menu' : undefined}>
                <div className='fh__avatar'>{user?.name?.charAt(0)?.toUpperCase() || 'S'}</div>
              </button>
              <AnimatePresence>
                {showUserMenu && (
                  <motion.div id='fh-account-menu' className='fh__dropdown' initial={{ opacity: 0, y: -8, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: 0.95 }} transition={{ duration: 0.15 }}>
                    <div className='fh__dd-head'>
                      <p className='fh__dd-name'>{user?.name}</p>
                      <p className='fh__dd-course'>{user?.email || 'Student'}</p>
                    </div>
                    <Link to='/profile' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><UserIcon className='h-4 w-4' /> Profile</Link>
                    <Link to='/my-papers' viewTransition className='fh__dd-item' onClick={() => setShowUserMenu(false)}><CloudArrowUpIcon className='h-4 w-4' /> Contribute papers</Link>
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
      <ShieldCheckIcon aria-hidden="true" className="h-4 w-4" />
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

