import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AlertCircle as ExclamationCircleIcon, X as XMarkIcon } from 'lucide-react';

/**
 * Displays a banner when the user's session has expired.
 * Detects the ?session=expired query parameter and shows a notification.
 */
const SessionExpiredBanner = () => {
  const [visible, setVisible] = useState(false);
  const location = useLocation();

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (params.get('session') === 'expired') {
      setVisible(true);
      // Clean URL without reload
      const url = new URL(window.location);
      url.searchParams.delete('session');
      window.history.replaceState({}, '', url);
    }
  }, [location]);

  // Auto-dismiss after 10 seconds
  useEffect(() => {
    if (visible) {
      const timer = setTimeout(() => setVisible(false), 10000);
      return () => clearTimeout(timer);
    }
  }, [visible]);

  return (
    <>
      {visible && (
        <div
          className="fixed top-20 left-1/2 transform -translate-x-1/2 z-50 max-w-lg w-[calc(100%-2rem)]"




        >
          <div className="bg-amber-500/15 backdrop-blur-xl border border-amber-500/30 rounded-xl p-4 shadow-2xl flex items-start space-x-3">
            <ExclamationCircleIcon className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="text-sm font-semibold text-amber-300">Session Expired</p>
              <p className="text-sm text-gray-300 mt-1">
                Your admin session has expired. Please sign in again to continue managing content.
              </p>
              <div className="mt-3 flex items-center space-x-3">
                <Link
                  to="/admin/login"
                  className="btn btn-sm btn-primary font-semibold"
                  onClick={() => setVisible(false)}
                >
                  Admin Login
                </Link>
                <button
                  onClick={() => setVisible(false)}
                  className="text-xs text-gray-400 hover:text-[#9A3412] transition-colors"
                >
                  Dismiss
                </button>
              </div>
            </div>
            <button
              onClick={() => setVisible(false)}
              className="text-gray-400 hover:text-[#9A3412] transition-colors shrink-0"
              aria-label="Dismiss"
            >
              <XMarkIcon className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </>
  );
};

export default SessionExpiredBanner;
