import React from 'react';
import { LogOut, X } from 'lucide-react';
import { Logo } from '../../components/Logo';
import { sectionHref } from '../navigation';
import type { AdminSection, AdminSectionId } from '../navigation';

interface SidebarProps {
  activeId: AdminSectionId;
  open: boolean;
  onClose: () => void;
  onLogout: () => void;
  sections: AdminSection[];
}

const itemClass =
  'flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-brand-300';

export const Sidebar: React.FC<SidebarProps> = ({ activeId, open, onClose, onLogout, sections }) => (
  <>
    {open && <div className="fixed inset-0 z-40 bg-navy-950/60 lg:hidden" onClick={onClose} aria-hidden="true" />}
    <aside
      className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col bg-navy-900 transition-[translate,visibility] duration-200 lg:visible lg:translate-x-0 ${
        open ? 'visible translate-x-0' : 'invisible -translate-x-full'
      }`}
    >
      <div className="flex h-16 shrink-0 items-center justify-between px-5">
        <Logo size="sm" showSubtitle={false} inverse />
        <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-brand-200 hover:bg-navy-800 lg:hidden" aria-label="Close menu">
          <X className="h-5 w-5" />
        </button>
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Admin">
        {sections.map(({ id, label, icon: Icon }) => {
          const active = id === activeId;
          return (
            <a
              key={id}
              href={sectionHref(id)}
              onClick={onClose}
              aria-current={active ? 'page' : undefined}
              className={`${itemClass} ${active ? 'bg-brand-600 text-white' : 'text-brand-100 hover:bg-navy-800 hover:text-white'}`}
            >
              <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
              {label}
            </a>
          );
        })}
      </nav>
      <div className="border-t border-navy-700 p-3">
        <button type="button" onClick={onLogout} className={`${itemClass} text-brand-100 hover:bg-navy-800 hover:text-white`}>
          <LogOut className="h-[18px] w-[18px]" aria-hidden="true" />
          Logout
        </button>
      </div>
    </aside>
  </>
);
