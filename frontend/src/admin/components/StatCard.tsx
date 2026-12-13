import React from 'react';
import type { LucideIcon } from 'lucide-react';
import { formatNumber } from '../format';

interface StatCardProps {
  label: string;
  value: number | undefined;
  icon: LucideIcon;
  href: string;
  loading: boolean;
}

export const StatCard: React.FC<StatCardProps> = ({ label, value, icon: Icon, href, loading }) => (
  <a href={href} className="flex min-w-0 items-center gap-4 rounded-xl border border-slate-200 bg-white p-5 transition-colors hover:border-brand-400">
    <span className="grid h-11 w-11 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-700">
      <Icon className="h-5 w-5" aria-hidden="true" />
    </span>
    <span className="min-w-0">
      <span className="block text-sm text-slate-500">{label}</span>
      {loading ? (
        <span className="mt-1 block h-7 w-16 animate-pulse rounded bg-slate-100" />
      ) : (
        <span className="block text-2xl font-extrabold tabular-nums text-navy-900">
          {value === undefined ? '—' : formatNumber(value)}
        </span>
      )}
    </span>
  </a>
);
