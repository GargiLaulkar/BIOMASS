import React from 'react';

export default function BioPlanLogo({ size = 44, showText = false }) {
  return (
    <span className="bioplan-logo">
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="bioplan-logo__mark"
      >
        <rect x="2" y="2" width="44" height="44" rx="8" fill="#0F3B6C" />
        <rect x="2" y="2" width="44" height="5" rx="2" fill="#E07B1A" />
        <path
          d="M14 31C14 21 21 14 33 13C33 25 26 32 16 32"
          fill="#1E7B34"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M13 35C18 30 23 24 29 18"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <circle cx="33" cy="33" r="4" fill="#E07B1A" />
      </svg>
      {showText && <span className="bioplan-logo__text">BioPlan AI</span>}
    </span>
  );
}
