// Navigation — one clear job per tab, name matches destination.
//
// Laptop top nav (5): Home | PYQ Library | Search | AI Assistant | Contribute.
// Phone bottom nav (5, thumb-first): Home | PYQ | Search | AI | Contribute.
// Admin is never a
// student tab (small footer link only).
import {
  Home as HomeIcon,
  Library as BookOpenIcon,
  Upload as CloudArrowUpIcon,
  MessageSquare as ChatBubbleLeftRightIcon,
  Search as SearchIcon,
} from 'lucide-react';

const ITEMS = {
  home: { name: 'Home', href: '/', icon: HomeIcon, hiddenForAdmin: true },
  library: { name: 'PYQ Library', href: '/pyq', icon: BookOpenIcon, alsoActiveFor: ['/paper/', '/analyze', '/intelligence'] },
  search: { name: 'Search', href: '/search', icon: SearchIcon, description: 'Search papers & questions' },
  ai: { name: 'AI Assistant', href: '/ai', icon: ChatBubbleLeftRightIcon },
  contribute: { name: 'Contribute', href: '/contribute', icon: CloudArrowUpIcon, description: 'Contribute a paper and track your contributions', alsoActiveFor: ['/my-papers'] },
};

export const buildNavItems = (isAdmin) =>
  [ITEMS.home, ITEMS.library, ITEMS.search, ITEMS.ai, ITEMS.contribute]
    .filter((item) => !item.hiddenForAdmin || !isAdmin);

export const buildMobileNavItems = () => [
  ITEMS.home,
  { ...ITEMS.library, name: 'PYQ' },
  ITEMS.search,
  { ...ITEMS.ai, name: 'AI' },
  ITEMS.contribute,
];

export const isNavItemActive = (item, pathname) =>
  pathname === item.href
  || (item.href !== '/' && pathname.startsWith(item.href + '/'))
  || (item.alsoActiveFor || []).some((prefix) => pathname === prefix || pathname.startsWith(prefix));

export default buildNavItems;
