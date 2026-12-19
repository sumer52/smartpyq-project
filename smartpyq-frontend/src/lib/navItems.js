// One list for the header and the mobile bar. The student destinations are
// Home, Papers, Practice and AI Analysis. Contribute is the community upload
// entry. Search lives inside Papers so the two can never show different
// results. Profile is a separate action in the header.
import {
  HomeIcon,
  BookOpenIcon,
  AcademicCapIcon,
  SparklesIcon,
  CloudArrowUpIcon,
  ChatBubbleLeftRightIcon,
} from '@heroicons/react/24/outline';

export const buildNavItems = (isAdmin) =>
  [
    { name: 'Home', href: '/', icon: HomeIcon, hiddenForAdmin: true },
    { name: 'PYQ Library', href: '/pyq', icon: BookOpenIcon },
    { name: 'AI Analysis', href: '/intelligence', icon: SparklesIcon },
    { name: 'AI Assistant', href: '/ai', icon: ChatBubbleLeftRightIcon },
    { name: 'Practice', href: '/practice', icon: AcademicCapIcon },
    { name: 'Contribute', href: '/my-papers', icon: CloudArrowUpIcon },
  ].filter((item) => !item.hiddenForAdmin || !isAdmin);

export default buildNavItems;
