import { memo } from 'react';
import { Link } from 'react-router-dom';
import { Mail as EnvelopeIcon, MapPin as MapPinIcon, CheckCircle2 as CheckCircleIcon, ExternalLink as ArrowTopRightOnSquareIcon, MessageSquare as ChatBubbleLeftRightIcon } from 'lucide-react';
// Social media icons - using simple SVG since Heroicons doesn't have branded icons
const LinkedInIcon = () => (
  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
    <path fillRule="evenodd" d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" clipRule="evenodd" />
  </svg>
);
const GitHubIcon = () => (
  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
    <path fillRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" clipRule="evenodd" />
  </svg>
);
const Footer = ({ className = "" }) => {
  const currentYear = new Date().getFullYear();
  const socialLinks = [
    {
      name: 'LinkedIn',
      icon: LinkedInIcon,
      url: 'https://www.linkedin.com/in/sumer2201',
      color: 'hover:text-accent-300'
    },
    {
      name: 'GitHub',
      icon: GitHubIcon,
      url: 'https://github.com/sumer52/smartpyq-project',
      color: 'hover:text-[#9A3412]'
    }
  ];
  const quickLinks = [
    { name: 'PYQ Library', to: '/pyq' },
    { name: 'Search papers & questions', to: '/search' },
    { name: 'Repeated Questions', to: '/repeated-questions' },
    { name: 'Analyze PYQs', to: '/analyze' },
    { name: 'AI Assistant', to: '/ai' },
    { name: 'Contribute', to: '/contribute' }
  ];
  const footerQuickLinks = quickLinks;
  const supportLinks = [
    { name: 'Contact Us', to: '/contact' },
    { name: 'FAQ', to: '/faq' },
    { name: 'Report Issue', to: '/report-issue' },
    { name: 'Privacy Policy', to: '/privacy' },
    { name: 'Terms of Service', to: '/terms' },
    { name: 'Cookie Policy', to: '/cookies' }
  ];
  return (
    <footer className={`site-footer bg-surface-lowest border-t border-[#F0DFC4] text-[#1E2A44] ${className}`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Main footer content */}
        <div
          className="py-12 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-8"
        >
          {/* PYQ Portal - Brand Column */}
          <div className="lg:col-span-1">
            <div className="mb-6">
              <Link to="/" viewTransition className="flex items-center group">
                <img src="/smartpyq-logo.svg" alt="SmartPYQ" loading="lazy" decoding="async" width="168" height="40" className="h-9 w-auto" />
              </Link>
            </div>
            <p className="text-gray-300 mb-6 leading-relaxed">
              Osmania University previous-year papers: browse, search, and see which questions repeat. Real papers and sample papers are labelled separately.
            </p>
            {/* Social Links */}
            <div className="flex space-x-4">
              {socialLinks.map((social) => {
                const IconComponent = social.icon;
                return (
                  <a
                    key={social.name}
                    href={social.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={`text-gray-300 ${social.color} transition-colors p-2 rounded-lg hover:bg-[#FFF6E8] focus:outline-hidden focus:ring-2 focus:ring-brand-500/30`}
                    aria-label={`Follow us on ${social.name}`}
                  >
                    <IconComponent className="h-5 w-5" />
                  </a>
                );
              })}
            </div>
            {/* Contact Info */}
            <div className="mt-6 space-y-2 text-sm text-gray-300">
              <div className="flex items-center">
                <EnvelopeIcon className="h-4 w-4 mr-2" />
                <a href="mailto:smartpyq@gmail.com" className="relative inline-block hover:text-[#9A3412] transition-colors after:content-[''] after:absolute after:inset-x-0 after:-inset-y-3">
                  smartpyq@gmail.com
                </a>
              </div>

              <div className="flex items-start">
                <MapPinIcon className="h-4 w-4 mr-2 mt-0.5 shrink-0" />
                <span>Hyderabad, Telangana</span>
              </div>
            </div>
          </div>
          {/* Quick Links */}
          <div>
            <h2 className="text-lg font-semibold mb-6 text-[#1E2A44]">Quick Links</h2>
            <ul className="space-y-3">
              {footerQuickLinks.map((link) => link.action ? (
                <li key={link.name}>
                  <button
                    type="button"
                    onClick={link.action}
                    className="text-gray-400 hover:text-[#9A3412] transition-colors flex items-center group relative after:content-[''] after:absolute after:inset-x-0 after:-inset-y-2.5 text-left"
                  >
                    <span className="group-hover:translate-x-1 transition-transform">
                      {link.name}
                    </span>
                  </button>
                </li>
              ) : (
                <li key={link.name}>
                  <Link
                    viewTransition
                    to={link.to}
                    className="text-gray-400 hover:text-[#9A3412] transition-colors flex items-center group relative after:content-[''] after:absolute after:inset-x-0 after:-inset-y-2.5"
                  >
                    <span className="group-hover:translate-x-1 transition-transform">
                      {link.name}
                    </span>
                    <ArrowTopRightOnSquareIcon className="h-3 w-3 ml-1 opacity-0 group-hover:opacity-100 transition-opacity" />
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          {/* Course landing pages — internal links to the library scopes */}
          <div>
            <h2 className="text-lg font-semibold mb-6 text-[#1E2A44]">Papers by Course</h2>
            <ul className="space-y-3">
              {[
                { name: 'B.Sc papers', to: '/pyq?stream=bsc' },
                { name: 'B.Com papers', to: '/pyq?stream=bcom' },
                { name: 'BCA papers', to: '/pyq?stream=bca' },
                { name: 'BBA papers', to: '/pyq?stream=bba' },
                { name: 'Contribute a paper', to: '/contribute' },
              ].map((link) => (
                <li key={link.to}>
                  <Link
                    viewTransition
                    to={link.to}
                    className="text-gray-400 hover:text-[#9A3412] transition-colors flex items-center group relative after:content-[''] after:absolute after:inset-x-0 after:-inset-y-2.5"
                  >
                    <span className="group-hover:translate-x-1 transition-transform">
                      {link.name}
                    </span>
                    <ArrowTopRightOnSquareIcon className="h-3 w-3 ml-1 opacity-0 group-hover:opacity-100 transition-opacity" />
                  </Link>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-xs text-gray-500 leading-relaxed">
              Slots without a real paper yet show a labelled sample paper.
            </p>
          </div>
          {/* Support */}
          <div>
            <h2 className="text-lg font-semibold mb-6 text-[#1E2A44]">Support</h2>
            <ul className="space-y-3">
              {supportLinks.map((link) => (
                <li key={link.name}>
                  <Link
                    viewTransition
                    to={link.to}
                    className="text-gray-300 hover:text-[#9A3412] transition-colors flex items-center group relative after:content-[''] after:absolute after:inset-x-0 after:-inset-y-2.5"
                  >
                    <span className="group-hover:translate-x-1 transition-transform">
                      {link.name}
                    </span>
                    <ArrowTopRightOnSquareIcon className="h-3 w-3 ml-1 opacity-0 group-hover:opacity-100 transition-opacity" />
                  </Link>
                </li>
              ))}
            </ul>
            {/* Additional Support Info */}
            <div className="mt-6 p-4 bg-[#FFF6E8] rounded-lg border border-[#F0DFC4]">
              <h3 className="font-medium text-[#1E2A44] mb-2">Need Help?</h3>
              <p className="text-sm text-gray-300 mb-3">
                Our team is here to help with any questions about SmartPYQ.
              </p>                <Link
                  viewTransition
                  to="/contact"
                className="inline-flex items-center text-sm text-brand-400 hover:text-brand-300 transition-colors"
              >
                Contact Support
                <ArrowTopRightOnSquareIcon className="h-3 w-3 ml-1" />
              </Link>
            </div>
          </div>
          {/* Contact Info */}
          <div>
            <h2 className="text-lg font-semibold mb-6 text-[#1E2A44]">Get in Touch</h2>
            <p className="text-gray-300 mb-4">
              Questions or feedback? We are here to support your exam preparation journey.
            </p>
            <div className="space-y-3">
              <div className="flex items-center">
                <ChatBubbleLeftRightIcon className="h-5 w-5 mr-3 text-brand-400" />
                <span className="text-gray-400">AI Study Assistant available for instant help</span>
              </div>
            </div>
            {/* Features */}
            <div className="mt-6 space-y-2 text-sm text-gray-400">
              <div className="flex items-center">
                <CheckCircleIcon className="h-4 w-4 mr-2 text-green-400" />
                <span>Free access to previous year question papers</span>
              </div>
              <div className="flex items-center">
                <CheckCircleIcon className="h-4 w-4 mr-2 text-green-400" />
                <span>AI-powered study guidance and concept explanations</span>
              </div>
              <div className="flex items-center">
                <CheckCircleIcon className="h-4 w-4 mr-2 text-green-400" />
                <span>Community-contributed question papers</span>
              </div>
            </div>
          </div>
        </div>
        {/* Bottom section */}
        <div
          className="border-t border-gray-800 py-8"
        >
          <div className="flex flex-col md:flex-row justify-between items-center gap-y-4 md:gap-y-0">
            <div className="flex flex-col md:flex-row items-center w-full md:w-auto space-y-2 md:space-y-0 md:space-x-6 text-sm text-gray-500">
              <p className="text-center md:text-left">
                © {currentYear} SmartPYQ. All rights reserved.
              </p>
              <div className="flex flex-wrap items-center justify-center md:justify-start gap-x-4 gap-y-1">
                <Link to="/privacy" viewTransition className="hover:text-[#9A3412] transition-colors">
                
                  Privacy
                </Link>
                <span>•</span>
                <Link to="/terms" viewTransition className="hover:text-[#9A3412] transition-colors">
                  Terms
                </Link>
                <span>•</span>
                <Link to="/cookies" viewTransition className="hover:text-[#9A3412] transition-colors">
                  Cookies
                </Link>
                <span>•</span>
                <Link to="/admin/login" viewTransition className="hover:text-[#9A3412] transition-colors">
                  Admin
                </Link>
              </div>
            </div>
          </div>
          <div className="mt-4 pt-4 border-t border-gray-800 text-center">
            <p className="text-xs text-gray-400">
              SmartPYQ {currentYear}
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
};
export default memo(Footer);