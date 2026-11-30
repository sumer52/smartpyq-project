// Single source of truth for the primary destinations, shared by the header
// nav (tablet/desktop) and the mobile tab bar (phones). Keeping one list is
// what stops the two navigations from drifting apart.
import {
  HomeIcon,
  BookOpenIcon,
  AcademicCapIcon,
  MagnifyingGlassIcon,
  ChatBubbleLeftRightIcon,
  CloudArrowUpIcon,
} from '@heroicons/react/24/outline';

/**
 * Primary navigation for the signed-out public platform or a signed-in admin.
 * Home is omitted for admins (the header swaps it for a Dashboard button); the
 * Upload entry points at the admin wizard for admins and the public submission
 * page for everyone else.
 */
export const buildNavItems = (isAdmin) =>
  [
    { name: 'Home', href: '/', icon: HomeIcon, hiddenForAdmin: true },
    { name: 'PYQ', href: '/pyq', icon: BookOpenIcon },
    { name: 'Practice', href: '/practice', icon: AcademicCapIcon },
    { name: 'Search', href: '/search', icon: MagnifyingGlassIcon },
    { name: 'AI', href: '/ai', icon: ChatBubbleLeftRightIcon },
    {
      name: 'Upload',
      href: isAdmin ? '/upload' : '/my-papers',
      icon: CloudArrowUpIcon,
    },
  ].filter((item) => !item.hiddenForAdmin || !isAdmin);

export default buildNavItems;
