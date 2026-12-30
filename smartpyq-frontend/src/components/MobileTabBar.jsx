import { Link, useLocation } from 'react-router-dom';
import { buildNavItems } from '../lib/navItems';
import { useSlidingNavPill } from '../lib/useSlidingNavPill';

const phoneLabels = { '/': 'Home', '/pyq': 'Library', '/search': 'Search', '/ai': 'Assistant', '/my-papers': 'Contribute' };

export default function MobileTabBar() {
  const { pathname } = useLocation();
  const navRef = useSlidingNavPill(pathname);
  return (
    <nav ref={navRef} className="mtb sliding-nav" aria-label="Primary navigation">
      <span className="sliding-nav__pill" aria-hidden="true" />
      {buildNavItems(false).map(item => {
        const Icon = item.icon;
        const active = pathname === item.href || (item.href !== '/' && pathname.startsWith(item.href + '/')) || (item.href === '/pyq' && pathname.startsWith('/paper/'));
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
