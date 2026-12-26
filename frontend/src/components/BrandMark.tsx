import React from "react";

/**
 * Independent geometric shield emblem for Sentinel AI.
 * Does NOT copy official Tamil Nadu Police logos or government seals.
 */
export function BrandMark({ size = 34 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Sentinel AI Emblem"
    >
      <path
        d="M20 3L6 8.5V19.5C6 28.1 12.1 35.1 20 37.5C27.9 35.1 34 28.1 34 19.5V8.5L20 3Z"
        fill="#15437E"
        stroke="#D4941E"
        strokeWidth="1.8"
      />
      <path
        d="M20 7.5L10 11.5V19.2C10 25.4 14.3 30.6 20 32.5C25.7 30.6 30 25.4 30 19.2V11.5L20 7.5Z"
        fill="#0B2342"
      />
      <circle cx="20" cy="19.5" r="5.5" stroke="#93C5FD" strokeWidth="1.7" />
      <circle cx="20" cy="19.5" r="2" fill="#C81E2B" />
      <path d="M20 11V14M20 25V28M11.5 19.5H14.5M25.5 19.5H28.5" stroke="#93C5FD" strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  );
}
