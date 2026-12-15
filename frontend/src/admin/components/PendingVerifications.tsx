import React from 'react';
import type { AdminOverview } from '../../types/admin';
import { formatDate } from '../format';

export const PendingVerifications: React.FC<{
  overview: AdminOverview | null;
  isGlobalAdmin?: boolean;
}> = ({ overview, isGlobalAdmin = true }) => {
  if (!overview) return <p className="py-6 text-center text-sm text-slate-500">No data to show.</p>;

  const { pending, pending_accounts: accounts, pending_prescriptions: prescriptions } = overview;
  const counts = [
    { label: 'Doctors', value: pending.doctor_accounts },
    { label: 'Pharmacies', value: pending.pharmacy_accounts },
    ...(isGlobalAdmin ? [{ label: 'Prescriptions', value: pending.prescriptions ?? 0 }] : []),
  ];
  const rows = [
    ...accounts.map((account) => ({
      key: `user-${account.user_id}`,
      title: account.name,
      detail: account.role === 'DOCTOR' ? 'Doctor account' : 'Pharmacy account',
      date: account.created_at,
    })),
    ...(isGlobalAdmin ? prescriptions : []).map((prescription) => ({
      key: `rx-${prescription.prescription_id}`,
      title: `Prescription #${prescription.prescription_id}`,
      detail: 'Awaiting doctor review',
      date: prescription.uploaded_at,
    })),
  ];

  return (
    <>
      <dl className="grid grid-cols-3 divide-x divide-slate-200 rounded-lg bg-slate-50 py-3 text-center">
        {counts.map((count) => (
          <div key={count.label} className="flex flex-col-reverse px-1">
            <dt className="truncate text-xs text-slate-500">{count.label}</dt>
            <dd className="text-xl font-extrabold tabular-nums text-navy-900">{count.value}</dd>
          </div>
        ))}
      </dl>
      {rows.length === 0 ? (
        <p className="pt-6 text-center text-sm text-slate-500">Nothing is waiting for verification.</p>
      ) : (
        <ul className="mt-2 divide-y divide-slate-100">
          {rows.map((row) => (
            <li key={row.key} className="flex items-center justify-between gap-3 py-2.5">
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{row.title}</span>
                <span className="block text-xs text-slate-500">{row.detail}</span>
              </span>
              <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                Since {formatDate(row.date)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
};
