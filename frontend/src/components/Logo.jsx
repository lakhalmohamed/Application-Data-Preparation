import React from 'react';

const Logo = ({ className = 'w-10 h-10' }) => (
  <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
    <defs>
      <linearGradient id="adp-logo-g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#22d3ee" />
        <stop offset=".5" stopColor="#6366f1" />
        <stop offset="1" stopColor="#d946ef" />
      </linearGradient>
    </defs>
    <rect width="64" height="64" rx="16" fill="url(#adp-logo-g)" opacity=".16" />
    <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="url(#adp-logo-g)" strokeOpacity=".5" strokeWidth="2" />
    <path d="M16 44 L28 20 L36 34 L42 26 L50 44" fill="none" stroke="url(#adp-logo-g)" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
    <circle cx="28" cy="20" r="4" fill="#22d3ee" />
    <circle cx="42" cy="26" r="4" fill="#d946ef" />
  </svg>
);

export default Logo;
