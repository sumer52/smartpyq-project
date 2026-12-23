// Primary navigation: the assistant contains analysis, practice, search and exam planning.
// Detailed study pages remain available through contextual links.
import {
  Home as HomeIcon,
  Library as BookOpenIcon,
  Upload as CloudArrowUpIcon,
  MessageSquare as ChatBubbleLeftRightIcon,
  Search as SearchIcon,
} from 'lucide-react';

export const buildNavItems = (isAdmin) =>
  [
    { name: 'Home', href: '/', icon: HomeIcon, hiddenForAdmin: true },
    { name: 'PYQ Library', href: '/pyq', icon: BookOpenIcon },
    { name: 'Search', href: '/search', icon: SearchIcon, description: 'Search papers & questions' },
    { name: 'AI Assistant', href: '/ai', icon: ChatBubbleLeftRightIcon },
    { name: 'Contribute', href: '/my-papers', icon: CloudArrowUpIcon },
  ].filter((item) => !item.hiddenForAdmin || !isAdmin);

export default buildNavItems;
