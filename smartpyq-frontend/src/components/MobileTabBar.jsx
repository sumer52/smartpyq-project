import { Link, useLocation } from 'react-router-dom';
import { buildMobileNavItems, isNavItemActive } from '../lib/navItems';
import { useSlidingNavPill } from '../lib/useSlidingNavPill';

// Phone bottom nav: Home | PYQ | Repeated | Search | AI (5 thumb targets).
export default function MobileTabBar() {
  const { pathname } = useLocation();
  const navRef = useSlidingNavPill(pathname);
  return (
    <nav ref={navRef} className="mtb sliding-nav" aria-label="Primary navigation">
      <span className="sliding-nav__pill" aria-hidden="true" />
      {buildMobileNavItems().map(item => {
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
