import React from 'react';
import { Bell } from 'lucide-react';
import type { AdminOverview } from '../../types/admin';
import { useDismissable } from '../hooks/useDismissable';
import { AdminSectionId, sectionHref } from '../navigation';

/** Notifications are derived from real pending work; there is no separate notification store yet. */
export const NotificationsMenu: React.FC<{ overview: AdminOverview | null }> = ({ overview }) => {
  const { open, setOpen, ref } = useDismissable();
  const pending = overview?.pending;
  const items: { section: AdminSectionId; count: number; text: string }[] = pending
    ? [
        { section: 'doctors' as const, count: pending.doctor_accounts, text: 'Doctor accounts awaiting verification' },
        { section: 'pharmacies' as const, count: pending.pharmacy_accounts, text: 'Pharmacy accounts awaiting verification' },
        { section: 'prescriptions' as const, count: pending.prescriptions ?? 0, text: 'Prescriptions awaiting doctor review' },
      ].filter((item) => item.count > 0)
    : [];
  const total = items.reduce((sum, item) => sum + item.count, 0);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label={total ? `Notifications, ${total} pending` : 'Notifications'}
        className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
      >
        <Bell className="h-5 w-5" />
        {total > 0 && (
          <span className="absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-red-600 px-1 text-center text-[10px] font-bold leading-4 text-white">
            {total > 99 ? '99+' : total}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-[-3rem] top-full mt-2 w-72 rounded-xl border border-slate-200 bg-white p-2 shadow-lg sm:right-0">
          <h2 className="px-2 py-1.5 text-sm font-bold">Notifications</h2>
          {!overview && <p className="px-2 py-2 text-sm text-slate-500">Notifications are not available yet.</p>}
          {overview && total === 0 && <p className="px-2 py-2 text-sm text-slate-500">Nothing needs your attention.</p>}
          {items.map((item) => (
            <a key={item.section} href={sectionHref(item.section)} onClick={() => setOpen(false)} className="flex items-start gap-3 rounded-lg px-2 py-2 text-sm hover:bg-brand-50">
              <span className="min-w-7 rounded-md bg-amber-100 px-1.5 text-center font-bold text-amber-800">{item.count}</span>
              <span className="text-slate-700">{item.text}</span>
            </a>
          ))}
        </div>
      )}
    </div>
  );
};
