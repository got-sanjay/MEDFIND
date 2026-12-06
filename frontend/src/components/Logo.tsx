import React from 'react';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg';
  showSubtitle?: boolean;
}

export const Logo: React.FC<LogoProps> = ({ size = 'md', showSubtitle = true }) => {
  const iconSize = size === 'sm' ? 24 : size === 'lg' ? 44 : 32;
  const textSize = size === 'sm' ? 'text-lg' : size === 'lg' ? 'text-2xl' : 'text-xl';

  return (
    <div className="flex items-center gap-3 select-none">
      {/* Precision Industrial Vector Emblem: Geometric Cross & Pin Matrix */}
      <div className="relative flex items-center justify-center shrink-0">
        <svg
          width={iconSize}
          height={iconSize}
          viewBox="0 0 48 48"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="transition-transform duration-300 hover:scale-105"
        >
          {/* Subtle Outer Hexagonal Shield */}
          <rect
            x="3"
            y="3"
            width="42"
            height="42"
            rx="12"
            fill="#0F172A"
            stroke="#10B981"
            strokeWidth="1.5"
            strokeOpacity="0.4"
          />

          {/* Precision Cross Base */}
          <path
            d="M24 10V38M10 24H38"
            stroke="#10B981"
            strokeWidth="4"
            strokeLinecap="round"
          />

          {/* Intersecting Pin Geo Marker in Center */}
          <circle cx="24" cy="24" r="6" fill="#0F172A" stroke="#34D399" strokeWidth="2.5" />
          <circle cx="24" cy="24" r="2.5" fill="#10B981" />

          {/* Tech Corner Calibration Marks */}
          <circle cx="9" cy="9" r="1.5" fill="#10B981" opacity="0.8" />
          <circle cx="39" cy="9" r="1.5" fill="#10B981" opacity="0.8" />
          <circle cx="9" cy="39" r="1.5" fill="#10B981" opacity="0.8" />
          <circle cx="39" cy="39" r="1.5" fill="#10B981" opacity="0.8" />
        </svg>
      </div>

      <div className="flex flex-col">
        <div className="flex items-center tracking-tight">
          <span className={`font-black tracking-wider text-slate-900 ${textSize}`}>
            MED<span className="text-emerald-600 font-extrabold">FINDER</span>
          </span>
          <span className="ml-2 px-1.5 py-0.5 text-[9px] font-mono tracking-widest bg-emerald-50 text-emerald-700 border border-emerald-200 rounded font-semibold uppercase">
            v1.1
          </span>
        </div>
        {showSubtitle && (
          <p className="text-[10px] font-medium tracking-wide text-slate-600 uppercase">
            AI Prescription Verification & Proximity Locator
          </p>
        )}
      </div>
    </div>
  );
};

