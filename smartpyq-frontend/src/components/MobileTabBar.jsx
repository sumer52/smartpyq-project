import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { buildNavItems } from '../lib/navItems';
import { useChatOpen, requestChatToggle } from '../lib/chatLauncher';

/**
 * Primary navigation for phones (<768px), where the header's inline nav is
 * hidden. Fixed to the bottom edge above the safe area; the matching bottom
 * padding on `.page-content` keeps page content and form controls clear of it.
 * Hidden by CSS on tablets and desktops, which keep the header nav unchanged.
 *
 * The AI cell is the assistant's launcher on phones. It sits inside this
 * reserved bar rather than floating above the page, so it can never cover
 * body text or a control (the floating launcher handles that job at >=768px).
 */
const MobileTabBar = () => {
  const { isAdmin } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const chatOpen = useChatOpen();
  const navItems = buildNavItems(isAdmin);

  // Same behaviour as the header's logo/Home link: intercept so the route
  // transition runs instead of a full page load.
  const handleHomeClick = (event) => {
    event.preventDefault();
    navigate('/', { viewTransition: true });
  };

  return (
    <nav className='mtb' aria-label='Primary navigation'>
      {navItems.map((item) => {
        const Icon = item.icon;

        if (item.name === 'AI') {
          return (
            <button
              key={item.name}
              type='button'
              onClick={requestChatToggle}
              className={'mtb__item' + (chatOpen ? ' mtb__item--active' : '')}
              aria-expanded={chatOpen}
              aria-label={chatOpen ? 'Close the AI assistant' : 'Open the AI assistant'}
            >
              <Icon className='mtb__icon' aria-hidden='true' />
              <span className='mtb__label'>{item.name}</span>
            </button>
          );
        }

        const active = location.pathname === item.href;
        return (
          <Link
            key={item.name}
            to={item.href}
            viewTransition
            onClick={item.name === 'Home' ? handleHomeClick : undefined}
            className={'mtb__item' + (active ? ' mtb__item--active' : '')}
            aria-current={active ? 'page' : undefined}
          >
            <Icon className='mtb__icon' aria-hidden='true' />
            <span className='mtb__label'>{item.name}</span>
          </Link>
        );
      })}
    </nav>
  );
};

export default MobileTabBar;
