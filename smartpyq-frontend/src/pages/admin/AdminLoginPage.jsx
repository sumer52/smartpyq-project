import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Eye, EyeOff, LockKeyhole, AlertCircle, Loader2 } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import './admin-login.css';

// Only the interface is client-side. The existing admin endpoint verifies
// credentials and role; the page never stores a password or grants access.
const AdminLoginPage = () => {
  const [formData, setFormData] = useState({ email: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [waitingForServer, setWaitingForServer] = useState(false);
  const submitLock = useRef(false);
  const { adminLogin, isAuthenticated, isLoading, isAdmin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/admin';

  useEffect(() => {
    if (!isLoading && isAuthenticated && isAdmin) {
      navigate(from, { replace: true });
    }
  }, [isLoading, isAuthenticated, isAdmin, navigate, from]);

  useEffect(() => {
    if (!isSubmitting) {
      setWaitingForServer(false);
      return;
    }
    const timer = setTimeout(() => setWaitingForServer(true), 15000);
    return () => clearTimeout(timer);
  }, [isSubmitting]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitLock.current) return;
    setError('');
    if (!formData.email.trim() || !formData.password) {
      setError('Enter your username or email and password.');
      return;
    }
    submitLock.current = true;
    setIsSubmitting(true);
    try {
      const result = await adminLogin(formData.email.trim(), formData.password);
      if (result.success) {
        setFormData({ email: '', password: '' });
        navigate(from, { replace: true });
      } else {
        setError(result.error || 'Sign-in failed. Please try again.');
      }
    } catch {
      setError('Sign-in failed. Please try again.');
    } finally {
      submitLock.current = false;
      setIsSubmitting(false);
    }
  };

  return (
    <div className="admin-signin">
      <header className="admin-signin__top">
        <Link to="/" aria-label="SmartPYQ home" className="admin-signin__brand">
          <img src="/smartpyq-logo.svg?v=navy-20270102b" alt="SmartPYQ" width="178" height="40" />
        </Link>
        <Link to="/" className="admin-signin__back">
          <ArrowLeft size={17} aria-hidden="true" />
          <span>Back to home</span>
        </Link>
      </header>

      <div className="admin-signin__body">
        <section className="admin-signin__panel" aria-labelledby="admin-signin-title">
          <div className="admin-signin__heading">
            <LockKeyhole className="admin-signin__lock" size={23} strokeWidth={1.8} aria-hidden="true" />
            <h1 id="admin-signin-title">Admin login</h1>
            <p>Sign in to manage question papers and contributions.</p>
          </div>

          <form onSubmit={handleSubmit} className="admin-signin__form" aria-busy={isSubmitting}>
            {error && (
              <div className="admin-signin__error" role="alert">
                <AlertCircle size={19} aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}
            <div className="admin-signin__field">
              <label htmlFor="admin-email">Username or email</label>
              <input
                id="admin-email"
                name="username"
                type="text"
                inputMode="email"
                autoCapitalize="none"
                spellCheck={false}
                autoComplete="username"
                value={formData.email}
                onChange={(e) => setFormData((f) => ({ ...f, email: e.target.value }))}
                placeholder="admin"
                disabled={isSubmitting}
                required
              />
            </div>
            <div className="admin-signin__field">
              <label htmlFor="admin-password">Password</label>
              <div className="admin-signin__password">
                <input
                  id="admin-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={formData.password}
                  onChange={(e) => setFormData((f) => ({ ...f, password: e.target.value }))}
                  placeholder="Enter password"
                  disabled={isSubmitting}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="admin-signin__toggle"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  disabled={isSubmitting}
                >
                  {showPassword ? <EyeOff size={20} aria-hidden="true" /> : <Eye size={20} aria-hidden="true" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={isSubmitting} className="admin-signin__submit">
              {isSubmitting ? <Loader2 size={19} className="admin-signin__spinner" aria-hidden="true" /> : null}
              <span>{isSubmitting ? (waitingForServer ? 'Connecting…' : 'Signing in…') : 'Sign in'}</span>
              {!isSubmitting && <ArrowRight size={19} aria-hidden="true" />}
            </button>
            {isSubmitting && (
              <p className="admin-signin__wait" role="status">
                {waitingForServer ? 'This is taking a little longer than usual. Keep this page open.' : 'Checking your sign-in details…'}
              </p>
            )}
          </form>

          <p className="admin-signin__notice"><LockKeyhole size={14} aria-hidden="true" />Only administrators can access this area.</p>
        </section>
      </div>
    </div>
  );
};

export default AdminLoginPage;
