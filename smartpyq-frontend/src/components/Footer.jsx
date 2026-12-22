import React, { memo } from 'react';
import { Link } from 'react-router-dom';
import { useSmartPYQIntroSafe } from './intro/IntroExperienceContext';

const studyLinks = [
  ['Paper library', '/pyq'], ['AI question analysis', '/intelligence'], ['Practice', '/practice'],
  ['AI study assistant', '/ai'], ['Search', '/search'], ['Contribute papers', '/my-papers'],
];
const supportLinks = [
  ['Contact', '/contact'], ['FAQ', '/faq'], ['Report an issue', '/report-issue'],
  ['Accessibility', '/accessibility'], ['Admin login', '/admin/login'],
];
function Footer({ className = '' }) {
  const replayIntro = useSmartPYQIntroSafe()?.replayIntro;
  return (
    <footer className={'study-footer ' + className}>
      <div className="study-wrap study-footer-inner">
        <div className="study-footer-about">
          <Link to="/" viewTransition className="study-footer-brand"><img src="/logo-mark.webp" alt="" width="40" height="40" loading="lazy" /> SmartPYQ</Link>
          <p>Previous-year question papers and study tools for Osmania University students.</p>
          <a href="mailto:smartpyq@gmail.com">smartpyq@gmail.com</a>
          <p>Hyderabad, Telangana</p>
        </div>
        <nav aria-label="Study resources">
          <h2>Study resources</h2>
          <ul>{studyLinks.map(([label, href]) => <li key={href}><Link to={href} viewTransition>{label}</Link></li>)}</ul>
        </nav>
        <nav aria-label="Help and support">
          <h2>Help and support</h2>
          <ul>{supportLinks.map(([label, href]) => <li key={href}><Link to={href} viewTransition>{label}</Link></li>)}
          {replayIntro && <li><button type="button" onClick={replayIntro}>Watch introduction</button></li>}</ul>
        </nav>
      </div>
      <div className="study-wrap study-footer-end">
        <span>© {new Date().getFullYear()} SmartPYQ</span>
        <div><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><Link to="/cookies">Cookies</Link><Link to="/acceptable-use">Acceptable use</Link><a href="https://www.linkedin.com/in/sumer2201" target="_blank" rel="noopener noreferrer">LinkedIn</a><a href="https://github.com/sumer52/smartpyq-project" target="_blank" rel="noopener noreferrer">GitHub</a></div>
      </div>
    </footer>
  );
}
export default memo(Footer);
