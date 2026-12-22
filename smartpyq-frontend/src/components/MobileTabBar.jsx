import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { buildNavItems, buildAdminNavItems, isNavActive } from '../lib/navItems';

// Primary navigation is intentionally limited to five destinations.
// Account, saved papers and contributions are accessible from the header profile.
export default function MobileTabBar() {
  const { isAdmin } = useAuth();
  const { pathname } = useLocation();
  if (pathname === '/admin/login') return null;
  const adminMode = isAdmin && pathname.startsWith('/admin');
  const items = adminMode ? buildAdminNavItems() : buildNavItems();
  return (
    <nav className="mtb" aria-label={adminMode ? 'Admin navigation' : 'Primary navigation'}>
      {items.map(item => {
        const Icon = item.icon;
        const active = isNavActive(item, pathname);
        return (
          <Link key={item.href} to={item.href} viewTransition
            className={'mtb__item' + (active ? ' mtb__item--active' : '')}
            aria-current={active ? 'page' : undefined}>
            <Icon className="mtb__icon" aria-hidden="true" />
            <span className="mtb__label">{item.short || item.name}</span>
          </Link>
        );
      })}
    </nav>
  );
}
