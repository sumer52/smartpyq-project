import { Link, useLocation } from 'react-router-dom';
import { buildNavItems } from '../lib/navItems';

const phoneLabels = { '/': 'Home', '/pyq': 'Library', '/search': 'Search', '/ai': 'Assistant', '/my-papers': 'Contribute' };

export default function MobileTabBar() {
  const { pathname } = useLocation();
  const items = buildNavItems(false);
  const isActive = item => pathname === item.href || (item.href !== '/' && pathname.startsWith(item.href + '/')) || (item.href === '/pyq' && pathname.startsWith('/paper/'));
  const index = items.findIndex(isActive);
  return (
    <nav className="mtb sliding-nav" aria-label="Primary navigation" data-pill-ready={index >= 0} data-pill-animated="true" style={{ '--mobile-pill-index': Math.max(0, index), '--mobile-pill-count': items.length }}>
      <span className="sliding-nav__pill" aria-hidden="true" />
      {items.map(item => {
        const Icon = item.icon;
        const active = isActive(item);
        return <Link key={item.href} to={item.href}
          className={'mtb__item' + (active ? ' mtb__item--active' : '')}
          aria-current={active ? 'page' : undefined}
          aria-label={item.description || item.name}>
          <Icon className="mtb__icon" aria-hidden="true" />
          <span className="mtb__label">{phoneLabels[item.href]}</span>
        </Link>;
      })}
    </nav>
  );
}
