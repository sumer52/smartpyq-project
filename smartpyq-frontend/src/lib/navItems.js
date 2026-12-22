import {
  Home as HomeIcon, BookOpen as BookOpenIcon, GraduationCap as AcademicCapIcon, Sparkles as SparklesIcon,
  MessageCircle as ChatBubbleLeftRightIcon, ShieldCheck as ShieldCheckIcon, UploadCloud as CloudArrowUpIcon,
  ClipboardCheck as ClipboardDocumentCheckIcon, History as HistoryIcon,
} from 'lucide-react';

// The five core student tasks, in the same order on desktop and mobile.
export const buildNavItems = () => [
  { name: 'Home', href: '/', icon: HomeIcon },
  { name: 'PYQ Library', short: 'Papers', href: '/pyq', icon: BookOpenIcon },
  { name: 'AI Analysis', short: 'Analysis', href: '/intelligence', icon: SparklesIcon },
  { name: 'Practice', href: '/practice', icon: AcademicCapIcon },
  { name: 'AI Assistant', short: 'AI', href: '/ai', icon: ChatBubbleLeftRightIcon },
];

export const buildAdminNavItems = () => [
  { name: 'Dashboard', href: '/admin', icon: ShieldCheckIcon },
  { name: 'Upload papers', short: 'Upload', href: '/admin/upload', icon: CloudArrowUpIcon },
  { name: 'Manage answers', short: 'Answers', href: '/admin/answers', icon: ClipboardDocumentCheckIcon },
  { name: 'History', href: '/admin/analysis-history', icon: HistoryIcon },
  { name: 'Student site', short: 'Home', href: '/', icon: HomeIcon },
];

export const isNavActive = (item, pathname) =>
  pathname === item.href ||
  (item.href === '/pyq' && (pathname.startsWith('/paper/') || pathname === '/search')) ||
  (item.href === '/intelligence' && pathname === '/analyze');

export default buildNavItems;
