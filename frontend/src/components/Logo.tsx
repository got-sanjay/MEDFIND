import React from 'react';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg';
  showSubtitle?: boolean;
  /** Use on navy or other dark backgrounds. */
  inverse?: boolean;
}

const sizes = {
  sm: { mark: 30, text: 'text-lg' },
  md: { mark: 36, text: 'text-xl' },
  lg: { mark: 48, text: 'text-3xl' },
};

/** MedBlitz mark: a medical cross with a lightning bolt cut through it. */
export const LogoMark: React.FC<{ size?: number }> = ({ size = 36 }) => (
  <svg width={size} height={size} viewBox="0 0 48 48" className="shrink-0" aria-hidden="true">
    <rect width="48" height="48" rx="12" fill="#1b66d6" />
    <path d="M18 8h12v10h10v12H30v10H18V30H8V18h10z" fill="#ffffff" />
    <path d="M27 11 16.5 26.5H23L20.5 37 31.5 21.5H25z" fill="#0b2244" />
  </svg>
);

export const Logo: React.FC<LogoProps> = ({ size = 'md', showSubtitle = true, inverse = false }) => (
  <span className="inline-flex select-none items-center gap-2.5">
    <LogoMark size={sizes[size].mark} />
    <span className="flex flex-col text-left leading-tight">
      <span className={`font-extrabold tracking-tight ${sizes[size].text} ${inverse ? 'text-white' : 'text-navy-900'}`}>
        Med<span className={inverse ? 'text-brand-300' : 'text-brand-600'}>Blitz</span>
      </span>
      {showSubtitle && (
        <span className={`text-xs font-medium ${inverse ? 'text-brand-200' : 'text-slate-500'}`}>
          Healthcare management
        </span>
      )}
    </span>
  </span>
);
