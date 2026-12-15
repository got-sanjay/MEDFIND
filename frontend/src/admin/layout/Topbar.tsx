import React from 'react';
import { Menu } from 'lucide-react';
import type { AdminOverview } from '../../types/admin';
import { NotificationsMenu } from './NotificationsMenu';
import { ProfileMenu } from './ProfileMenu';
import { SearchBox } from './SearchBox';

interface TopbarProps {
  title: string;
  overview: AdminOverview | null;
  admin: { name: string; email: string };
  onOpenMenu: () => void;
  onLogout: () => void;
}

export const Topbar: React.FC<TopbarProps> = ({ title, overview, admin, onOpenMenu, onLogout }) => (
  <header className="sticky top-0 z-30 flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-slate-200 bg-white px-4 py-3 sm:px-6 md:h-16 md:flex-nowrap">
    <button type="button" onClick={onOpenMenu} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden" aria-label="Open menu">
      <Menu className="h-5 w-5" />
    </button>
    <h1 className="min-w-0 flex-1 truncate text-lg font-bold text-slate-900">{title}</h1>
    {overview?.admin.is_global_admin !== false && (
      <>
        <div className="order-last w-full md:order-none md:w-72">
          <SearchBox overview={overview} />
        </div>
        <NotificationsMenu overview={overview} />
      </>
    )}
    {overview?.admin.is_global_admin === false && (
      <p className="order-last w-full text-sm text-slate-600 md:order-none md:w-auto">
        {overview.admin.region_city}, {overview.admin.region_state}
      </p>
    )}
    <ProfileMenu {...admin} onLogout={onLogout} />
  </header>
);
