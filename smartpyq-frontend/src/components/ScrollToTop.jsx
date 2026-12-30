import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';

// Move keyboard focus with navigations, but never steal it from a control
// when a search/filter changes only the query string or on initial load.
export default function ScrollToTop() {
  const { pathname } = useLocation();
  const previous = useRef(pathname);
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    window.scrollTo({ top: 0, behavior: 'instant' });
    document.getElementById('main-content')?.focus({ preventScroll: true });
  }, [pathname]);
  return null;
}
