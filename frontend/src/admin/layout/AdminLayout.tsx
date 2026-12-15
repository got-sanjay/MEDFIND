import React, { useEffect, useState } from 'react';
import type { AdminOverview } from '../../types/admin';
import type { AdminSection } from '../navigation';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

interface AdminLayoutProps {
  section: AdminSection;
  sections: AdminSection[];
  overview: AdminOverview | null;
  admin: { name: string; email: string };
  onLogout: () => void;
  children: React.ReactNode;
}

export const AdminLayout: React.FC<AdminLayoutProps> = ({ section, sections, overview, admin, onLogout, children }) => {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => setMenuOpen(false), [section.id]);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [menuOpen]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Sidebar activeId={section.id} open={menuOpen} onClose={() => setMenuOpen(false)} onLogout={onLogout} sections={sections} />
      <div className="lg:pl-64">
        <Topbar
          title={section.label}
          overview={overview}
          admin={admin}
          onOpenMenu={() => setMenuOpen(true)}
          onLogout={onLogout}
        />
        <main className="mx-auto max-w-7xl p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
};
