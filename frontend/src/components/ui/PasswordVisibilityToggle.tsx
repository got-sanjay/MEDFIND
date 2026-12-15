import React from 'react';
import { Eye, EyeOff } from 'lucide-react';

interface PasswordVisibilityToggleProps {
  visible: boolean;
  fieldLabel: string;
  onToggle: () => void;
}

export const PasswordVisibilityToggle: React.FC<PasswordVisibilityToggleProps> = ({
  visible,
  fieldLabel,
  onToggle,
}) => (
  <button
    type="button"
    aria-label={`${visible ? 'Hide' : 'Show'} ${fieldLabel}`}
    aria-pressed={visible}
    onClick={onToggle}
    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30"
  >
    {!visible ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
  </button>
);
