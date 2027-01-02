import { Link, useLocation } from 'react-router-dom';
import { buildMobileNavItems, isNavItemActive } from '../lib/navItems';

// Phone bottom nav: Home | PYQ | Search | AI | Contribute (5 thumb targets).
export default function MobileTabBar() {
  const { pathname } = useLocation();
  const items = buildMobileNavItems();
  const index = items.findIndex(item => isNavItemActive(item, pathname));
  return (
    <nav className="mtb sliding-nav" aria-label="Primary navigation" data-pill-ready={index >= 0} data-pill-animated="true" style={{ '--mobile-pill-index': Math.max(0, index), '--mobile-pill-count': items.length }}>
      <span className="sliding-nav__pill" aria-hidden="true" />
      {items.map(item => {
        const Icon = item.icon;
        const active = isNavItemActive(item, pathname);
        return <Link key={item.href} to={item.href}
          className={'mtb__item' + (active ? ' mtb__item--active' : '')}
          aria-current={active ? 'page' : undefined}
          aria-label={item.description || item.name}>
          <Icon className="mtb__icon" aria-hidden="true" />
          <span className="mtb__label">{item.name}</span>
        </Link>;
      })}
    </nav>
  );
}
