// The Home page keeps its original navigation, frozen with the page. The rest
// of the app uses navItems.js. Do not merge these lists: Home must not change.
import {
  HomeIcon,
  BookOpenIcon,
  AcademicCapIcon,
  MagnifyingGlassIcon,
  ChatBubbleLeftRightIcon,
  CloudArrowUpIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';

export const buildHomeNavItems = (isAdmin) =>
  [
    { name: 'Home', href: '/', icon: HomeIcon, hiddenForAdmin: true },
    { name: 'PYQ', href: '/pyq', icon: BookOpenIcon },
    { name: 'Practice', href: '/practice', icon: AcademicCapIcon },
    { name: 'Search', href: '/search', icon: MagnifyingGlassIcon },
    { name: 'AI', href: '/ai', icon: ChatBubbleLeftRightIcon },
    { name: 'AI Lab', href: '/intelligence', icon: SparklesIcon },
    {
      name: 'Upload',
      href: isAdmin ? '/upload' : '/my-papers',
      icon: CloudArrowUpIcon,
    },
  ].filter((item) => !item.hiddenForAdmin || !isAdmin);

export default buildHomeNavItems;
