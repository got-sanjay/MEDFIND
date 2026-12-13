import React from 'react';
import { ChevronDown, LogOut, Settings } from 'lucide-react';
import { useDismissable } from '../hooks/useDismissable';
import { sectionHref } from '../navigation';

interface ProfileMenuProps {
  name: string;
  email: string;
  onLogout: () => void;
}

export const ProfileMenu: React.FC<ProfileMenuProps> = ({ name, email, onLogout }) => {
  const { open, setOpen, ref } = useDismissable();
  const displayName = name || 'Administrator';
  const initials = displayName.split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join('');

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label="Admin profile menu"
        className="flex items-center gap-2 rounded-lg p-1 hover:bg-slate-100"
      >
        <span className="grid h-8 w-8 place-items-center rounded-full bg-navy-900 text-xs font-bold text-white">{initials}</span>
        <span className="hidden max-w-36 truncate text-sm font-semibold xl:block">{displayName}</span>
        <ChevronDown className="hidden h-4 w-4 text-slate-500 sm:block" aria-hidden="true" />
      </button>
      {open && (
        <div className="absolute right-0 top-full mt-2 w-64 rounded-xl border border-slate-200 bg-white p-2 shadow-lg">
          <div className="border-b border-slate-100 px-2 pb-2 pt-1">
            <p className="truncate text-sm font-bold">{displayName}</p>
            <p className="truncate text-xs text-slate-500">{email}</p>
          </div>
          <a href={sectionHref('settings')} onClick={() => setOpen(false)} className="mt-1 flex items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-slate-50">
            <Settings className="h-4 w-4" /> Settings
          </a>
          <button type="button" onClick={onLogout} className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-slate-50">
            <LogOut className="h-4 w-4" /> Logout
          </button>
        </div>
      )}
    </div>
  );
};
