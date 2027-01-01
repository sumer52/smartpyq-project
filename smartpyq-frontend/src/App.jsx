import { Suspense } from 'react';
import { Outlet, RouterProvider, Navigate, useLocation, createBrowserRouter, Link } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { AcademicProvider } from './contexts/AcademicContext';

import FuturisticHeader from './components/FuturisticHeader';
import Footer from './components/Footer';
import ErrorBoundary from './components/ErrorBoundary';
import { lazyWithRetry } from './lib/lazyWithRetry';
import DeferredChatWidget from './components/DeferredChatWidget';
import MobileTabBar from './components/MobileTabBar';
import ScrollToTop from './components/ScrollToTop';
import SessionExpiredBanner from './components/SessionExpiredBanner';
import BackendConfigBanner from './components/BackendConfigBanner';
import OfflineBanner from './components/OfflineBanner';
import MaintenanceBanner from './components/MaintenanceBanner';
import ScrollProgress from './components/ui/ScrollProgress';
import FirstVisitIntro from './components/FirstVisitIntro';
import { routeMetaFor, usePageMeta } from './lib/seo';
import { routeSkeletonKind } from './lib/routeSkeleton';

import HomePage from './pages/HomePage';

// Keep the motion runtime out of the common shell; pages that actually
// animate load it alongside their route, with the same user preference.
const lazyMotionPage = (factory) => lazyWithRetry(async () => {
  const [{ default: Page }, { withMotionPreference }] = await Promise.all([
    factory(), import('./components/MotionPreference'),
  ]);
  return { default: withMotionPreference(Page) };
});
const PYQPage = lazyMotionPage(() => import('./pages/PYQPage'));
const PaperPage = lazyMotionPage(() => import('./pages/PaperPage'));
const UploadPage = lazyMotionPage(() => import('./pages/UploadPage'));
const AIPage = lazyWithRetry(() => import('./pages/AIPage'));
const QuestionIntelligencePage = lazyMotionPage(() => import('./pages/QuestionIntelligencePage'));
const ContactPage = lazyMotionPage(() => import('./pages/ContactPage'));
const FAQPage = lazyMotionPage(() => import('./pages/FAQPage'));
const PrivacyPage = lazyMotionPage(() => import('./pages/PrivacyPage'));
const TermsPage = lazyMotionPage(() => import('./pages/TermsPage'));
const ReportIssuePage = lazyMotionPage(() => import('./pages/ReportIssuePage'));
const RepeatedQuestionsPage = lazyWithRetry(() => import('./pages/RepeatedQuestionsPage'));
const AnalysisPage = lazyMotionPage(() => import('./pages/AnalysisPage'));
const SearchPage = lazyWithRetry(() => import('./pages/SearchPage'));
const NotFoundPage = lazyMotionPage(() => import('./pages/NotFoundPage'));
const CookiePolicyPage = lazyMotionPage(() => import('./pages/CookiePolicyPage'));
const ErrorPage = lazyMotionPage(() => import('./pages/ErrorPage'));
const AccessibilityStatementPage = lazyMotionPage(() => import('./pages/AccessibilityStatementPage'));
const AcceptableUsePage = lazyMotionPage(() => import('./pages/AcceptableUsePage'));
const AdminLoginPage = lazyWithRetry(() => import('./pages/admin/AdminLoginPage'));
const AdminDashboardPage = lazyMotionPage(() => import('./pages/admin/AdminDashboardPage'));
const AdminAnswersPage = lazyMotionPage(() => import('./pages/admin/AdminAnswersPage'));
const MySubmissionsPage = lazyMotionPage(() => import('./pages/MySubmissionsPage'));
const ProfilePage = lazyWithRetry(() => import('./pages/ProfilePage'));

// Route-level placeholders reserve content space without inventing data.
function RouteSkeleton() {
  const { pathname } = useLocation();
  const kind = routeSkeletonKind(pathname);
  return <div className={`route-skeleton route-skeleton--${kind}`} role="status" aria-live="polite" aria-busy="true">
    <span className="sr-only">Loading page…</span>
    <div aria-hidden="true">
      <div className="route-skeleton__bar"/>
      <div className="route-skeleton__field"/>
      <div className="route-skeleton__grid">{Array.from({ length: kind === 'library' ? 6 : 3 }, (_, i) => <div key={i} className="route-skeleton__card"/>)}</div>
    </div>
  </div>;
}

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
  if (isLoading) return <RouteSkeleton />;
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
    <Suspense fallback={<RouteSkeleton />}>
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
      { path: '/repeated-questions', element: pageElement(null, RepeatedQuestionsPage) },
      { path: '/analyze', element: pageElement(null, AnalysisPage) },
      { path: '/practice', element: <Navigate to="/pyq" replace /> },
      { path: '/search', element: pageElement(null, SearchPage) },
      { path: '/analysis-history', element: <Navigate to="/repeated-questions?tab=history" replace /> },
      // Upload: admin-only content management. Non-admins are
      // routed to the admin login ("Upload PDF -> Admin Login").
      { path: '/upload', element: <Navigate to="/contribute" replace /> },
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
      // Public: community uploads need no account; the page
      // tracks anonymous contributions via a stored token.
      { path: '/contribute', element: pageElement(null, MySubmissionsPage) },
      { path: '/my-papers', element: <Navigate to="/contribute" replace /> },
      { path: '/profile', element: pageElement(null, ProfilePage) },
      { path: '/saved-papers', element: <Navigate to="/profile?tab=saved" replace /> },
      { path: '/activity', element: <Navigate to="/profile?tab=activity" replace /> },
      { path: '/settings', element: <Navigate to="/profile?tab=settings" replace /> },
      { path: '/dashboard', element: <Navigate to="/profile" replace /> },
      { path: '*', element: pageElement(null, NotFoundPage) },
    ],
  },
]);

const LOCATION_LABELS = {
  '/faq': 'FAQ', '/contact': 'Contact', '/privacy': 'Privacy Policy',
  '/terms': 'Terms of Service', '/cookies': 'Cookie Policy',
  '/accessibility': 'Accessibility', '/acceptable-use': 'Acceptable Use',
  '/report-issue': 'Report an issue', '/profile': 'Profile',
  '/analyze': 'Analyze PYQs', '/repeated-questions': 'Repeated questions',
  '/intelligence': 'Corpus insights',
};

function LocationCue() {
  const { pathname } = useLocation();
  const label = LOCATION_LABELS[pathname.replace(/\/+$/, '')];
  if (!label) return null;
  return (
    <nav aria-label="Breadcrumb" className="location-cue">
      <Link to="/">Home</Link>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{label}</span>
    </nav>
  );
}

// Per-route title/description/canonical/OG/Twitter/robots from the registry
// in lib/seo.js, so no page inherits the home page's canonical. Paper detail
// pages return null here and set their own meta from the loaded paper.
function RouteMeta() {
  const { pathname, search } = useLocation();
  usePageMeta(routeMetaFor(pathname, search) || {});
  return null;
}

function AppLayout() {
  const { pathname } = useLocation();
  const isAdminLogin = pathname.replace(/\/+$/, '') === '/admin/login';
  return (
    <AuthProvider>
      <AcademicProvider>
      <div className={`App min-h-screen${pathname === '/ai' ? ' App--study-chat' : ''}`} style={{position:"relative",zIndex:10}}>
        <RouteMeta />
        {/* ~1s logo intro, first visit only; content loads underneath. */}
        {!isAdminLogin && <FirstVisitIntro />}
        <SkipLink />
        {!isAdminLogin && <ScrollProgress />}

        <div className="study-atmosphere" aria-hidden="true">

        </div>
        {!isAdminLogin && <FuturisticHeader />}
        <ScrollToTop />
        <SessionExpiredBanner />
        <OfflineBanner />
        <BackendConfigBanner />
        <MaintenanceBanner />

        {/* .page-content owns the clearance for the fixed header and the
            floating chat widget (see index.css). */}
        {!isAdminLogin && <LocationCue />}
        <main id="main-content" className={isAdminLogin ? 'flex-1 relative' : 'page-content flex-1 relative'} tabIndex={-1} style={{ zIndex: 10 }}>
          <Outlet />
        </main>

        {/* Footer */}
        {!isAdminLogin && <Footer />}

        {/* Chat Widget */}
        {!isAdminLogin && <DeferredChatWidget />}

        {/* Primary navigation on phones; CSS-hidden at >=768px */}
        {!isAdminLogin && <MobileTabBar />}

        {/* Live Region for Screen Readers */}
        <div
          id="live-region"
          aria-live="polite"
          aria-atomic="true"
          className="sr-only"
        ></div>
      </div>
      </AcademicProvider>
    </AuthProvider>
  );
}

function App() {
  return <RouterProvider router={router} />;
}

export default App;
