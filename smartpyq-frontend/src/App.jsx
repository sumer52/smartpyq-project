import React, { Suspense } from 'react';
import { MotionConfig } from 'framer-motion';
import { Outlet, RouterProvider, Navigate, useLocation, createBrowserRouter } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { AcademicProvider } from './contexts/AcademicContext';
import { IntroExperienceProvider } from './components/intro/IntroExperienceContext';

import FuturisticHeader from './components/FuturisticHeader';
import Footer from './components/Footer';
import ErrorBoundary from './components/ErrorBoundary';
import { lazyWithRetry } from './lib/lazyWithRetry';
import ChatWidget from './components/ChatWidget';
import MobileTabBar from './components/MobileTabBar';
import ScrollToTop from './components/ScrollToTop';
import SessionExpiredBanner from './components/SessionExpiredBanner';
import BackendConfigBanner from './components/BackendConfigBanner';
import OfflineBanner from './components/OfflineBanner';
import MaintenanceBanner from './components/MaintenanceBanner';
import ScrollProgress from './components/ui/ScrollProgress';

const HomePage = lazyWithRetry(() => import('./pages/HomePage'));
const PYQPage = lazyWithRetry(() => import('./pages/PYQPage'));
const PaperPage = lazyWithRetry(() => import('./pages/PaperPage'));
const UploadPage = lazyWithRetry(() => import('./pages/UploadPage'));
const AIPage = lazyWithRetry(() => import('./pages/AIPage'));
const QuestionIntelligencePage = lazyWithRetry(() => import('./pages/QuestionIntelligencePage'));
const ContactPage = lazyWithRetry(() => import('./pages/ContactPage'));
const FAQPage = lazyWithRetry(() => import('./pages/FAQPage'));
const PrivacyPage = lazyWithRetry(() => import('./pages/PrivacyPage'));
const TermsPage = lazyWithRetry(() => import('./pages/TermsPage'));
const ReportIssuePage = lazyWithRetry(() => import('./pages/ReportIssuePage'));
const AnalysisPage = lazyWithRetry(() => import('./pages/AnalysisPage'));
const PracticePage = lazyWithRetry(() => import('./pages/PracticePage'));
const SearchPage = lazyWithRetry(() => import('./pages/SearchPage'));
const AnalysisHistoryPage = lazyWithRetry(() => import('./pages/AnalysisHistoryPage'));
const NotFoundPage = lazyWithRetry(() => import('./pages/NotFoundPage'));
const CookiePolicyPage = lazyWithRetry(() => import('./pages/CookiePolicyPage'));
const ErrorPage = lazyWithRetry(() => import('./pages/ErrorPage'));
const AccessibilityStatementPage = lazyWithRetry(() => import('./pages/AccessibilityStatementPage'));
const AcceptableUsePage = lazyWithRetry(() => import('./pages/AcceptableUsePage'));
const AdminLoginPage = lazyWithRetry(() => import('./pages/admin/AdminLoginPage'));
const AdminDashboardPage = lazyWithRetry(() => import('./pages/admin/AdminDashboardPage'));
const AdminAnswersPage = lazyWithRetry(() => import('./pages/admin/AdminAnswersPage'));
const MySubmissionsPage = lazyWithRetry(() => import('./pages/MySubmissionsPage'));
const ProfilePage = lazyWithRetry(() => import('./pages/ProfilePage'));

// Loading component with skeleton
const SpinLoader = () => (
  <div className="min-h-screen flex items-center justify-center">
    <div className="text-center">
      <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-brand-500 mx-auto mb-4"></div>
      <p className="text-muted-500">Loading...</p>
    </div>
  </div>
);

const SkipLink = () => (
  <a href="#main-content" className="skip-link">
    Skip to main content
  </a>
);

// Admin area guard: REQUIRES authentication AND an admin role. Students and
// guests are bounced to /admin/login. Backend authorization is the real
// enforcement layer — this is UX, not security.
const AdminRoute = ({ children }) => {
  const { isAuthenticated, isLoading, isAdmin } = useAuth();
  const location = useLocation();
  if (isLoading) return <SpinLoader />;
  if (!isAuthenticated || !isAdmin) {
    return <Navigate to="/admin/login" state={{ from: location }} replace />;
  }
  return children;
};

// Per-route error boundary. Keyed on the pathname so navigating somewhere
// else mounts a clean boundary and clears the previous crash — that is what
// keeps one broken page from blanking the whole app (header included).
function RouteBoundary({ children }) {
  const location = useLocation();
  return <ErrorBoundary key={location.pathname}>{children}</ErrorBoundary>;
}

// Route element helper: optional auth guard + per-route Suspense around the
// lazy page, all inside a route-level error boundary. Route changes animate
// via the native View Transition API (navigations tagged with
// `viewTransition`); no per-page motion wrappers.
function pageElement(Guard, Page) {
  const content = (
    <Suspense fallback={<SpinLoader />}>
      <Page />
    </Suspense>
  );
  return (
    <RouteBoundary>
      {Guard ? <Guard>{content}</Guard> : content}
    </RouteBoundary>
  );
}

const REDIRECTS_TO_HOME = ['/login', '/register', '/signup', '/forgot-password'];

const router = createBrowserRouter([
  {
    // Pathless layout: persistent chrome renders once, <Outlet /> swaps pages.
    element: <AppLayout />,
    children: [
      { path: '/', element: pageElement(null, HomePage) },
      // Student auth removed — the platform is fully public.
      // Old auth URLs redirect instead of showing login screens.
      ...REDIRECTS_TO_HOME.map((p) => ({ path: p, element: <Navigate to="/" replace /> })),

      { path: '/pyq', element: pageElement(null, PYQPage) },
      // One linkable, indexable page per paper (sitemap.xml points here).
      { path: '/paper/:id', element: pageElement(null, PaperPage) },
      { path: '/repeated-questions', element: <Navigate to="/intelligence" replace /> },
      { path: '/analyze', element: pageElement(null, AnalysisPage) },
      { path: '/practice', element: pageElement(null, PracticePage) },
      { path: '/search', element: pageElement(null, SearchPage) },
      { path: '/analysis-history', element: <Navigate to="/profile?tab=activity" replace /> },
      // Upload: admin-only content management. Non-admins are
      // routed to the admin login ("Upload PDF -> Admin Login").
      { path: '/upload', element: <Navigate to="/my-papers" replace /> },
      { path: '/admin/upload', element: pageElement(AdminRoute, UploadPage) },
      { path: '/ai', element: pageElement(null, AIPage) },
      { path: '/intelligence', element: pageElement(null, QuestionIntelligencePage) },
      { path: '/contact', element: pageElement(null, ContactPage) },
      { path: '/faq', element: pageElement(null, FAQPage) },
      { path: '/privacy', element: pageElement(null, PrivacyPage) },
      { path: '/terms', element: pageElement(null, TermsPage) },
      { path: '/report-issue', element: pageElement(null, ReportIssuePage) },
      { path: '/cookies', element: pageElement(null, CookiePolicyPage) },
      { path: '/error/:code', element: pageElement(null, ErrorPage) },
      { path: '/accessibility', element: pageElement(null, AccessibilityStatementPage) },
      { path: '/acceptable-use', element: pageElement(null, AcceptableUsePage) },
      // Admin area — separate UI, backend-enforced authorization
      { path: '/admin/login', element: pageElement(null, AdminLoginPage) },
      { path: '/admin', element: pageElement(AdminRoute, AdminDashboardPage) },
      { path: '/admin/answers', element: pageElement(AdminRoute, AdminAnswersPage) },
      { path: '/admin/analysis-history', element: pageElement(AdminRoute, AnalysisHistoryPage) },
      // Public: community uploads need no account; the page
      // tracks anonymous contributions via a stored token.
      { path: '/my-papers', element: pageElement(null, MySubmissionsPage) },
      { path: '/profile', element: pageElement(null, ProfilePage) },
      { path: '/saved-papers', element: <Navigate to="/profile?tab=saved" replace /> },
      { path: '/activity', element: <Navigate to="/profile?tab=activity" replace /> },
      { path: '/settings', element: <Navigate to="/profile?tab=settings" replace /> },
      { path: '/dashboard', element: <Navigate to="/profile" replace /> },
      { path: '*', element: pageElement(null, NotFoundPage) },
    ],
  },
]);

function AppLayout() {
  const { pathname } = useLocation();
  const adminArea = pathname.startsWith('/admin');
  return (
    <AuthProvider>
      <AcademicProvider>
      <IntroExperienceProvider>
      <div className="App min-h-screen" style={{position:"relative",zIndex:10}}>
        <SkipLink />
        <ScrollProgress />

        {/* Ambient background orbs - wrapped in overflow:hidden to prevent mobile horizontal scroll */}
        <div className="fixed inset-0 overflow-hidden pointer-events-none" aria-hidden="true">
          <div className="ambient-orb ambient-orb--purple" style={{width:'600px',height:'600px',top:'-200px',right:'-200px'}} />
          <div className="ambient-orb ambient-orb--blue" style={{width:'500px',height:'500px',bottom:'-150px',left:'-150px'}} />
          <div className="ambient-orb ambient-orb--pink" style={{width:'400px',height:'400px',top:'40%',left:'30%'}} />
        </div>
        <FuturisticHeader />
        <ScrollToTop />
        <SessionExpiredBanner />
        <OfflineBanner />
        <BackendConfigBanner />
        <MaintenanceBanner />

        {/* .page-content owns the clearance for the fixed header and the
            floating chat widget (see index.css). */}
        <main id="main-content" className="page-content flex-1 relative" style={{ zIndex: 10 }}>
          <Outlet />
        </main>

        {/* Footer */}
        <Footer />

        {/* Chat Widget */}
        {!adminArea && pathname !== '/ai' && <ChatWidget />}

        {/* Primary navigation on phones; CSS-hidden at >=768px */}
        <MobileTabBar />

        {/* Live Region for Screen Readers */}
        <div
          id="live-region"
          aria-live="polite"
          aria-atomic="true"
          className="sr-only"
        ></div>
      </div>
      </IntroExperienceProvider>
      </AcademicProvider>
    </AuthProvider>
  );
}

function App() {
  return <MotionConfig reducedMotion="user"><RouterProvider router={router} /></MotionConfig>;
}

export default App;
