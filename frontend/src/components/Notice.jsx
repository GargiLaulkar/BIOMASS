import React from 'react';

export default function Notice({ kind = 'info', children }) {
  const role = kind === 'error' ? 'alert' : 'status';
  const ariaLive = kind === 'error' ? 'assertive' : 'polite';
  return (
    <div
      className={`notice notice--${kind}`}
      role={role}
      aria-live={ariaLive}
    >
      {children}
    </div>
  );
}
