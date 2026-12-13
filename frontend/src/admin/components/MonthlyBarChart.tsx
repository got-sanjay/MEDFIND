import React from 'react';
import type { MonthlyCount } from '../../types/admin';
import { formatMonth, formatNumber } from '../format';

interface MonthlyBarChartProps {
  data: MonthlyCount[] | undefined;
  unit: string;
  barClass?: string;
}

export const MonthlyBarChart: React.FC<MonthlyBarChartProps> = ({ data, unit, barClass = 'bg-brand-600' }) => {
  if (!data) return <p className="grid h-48 place-items-center text-sm text-slate-500">No data to show.</p>;
  const max = Math.max(...data.map((item) => item.count));
  if (max === 0) {
    return <p className="grid h-48 place-items-center text-sm text-slate-500">No {unit} in the last {data.length} months.</p>;
  }

  return (
    <ul className="flex h-48 items-stretch gap-2 sm:gap-4" aria-label={`Monthly ${unit}`}>
      {data.map(({ month, count }) => (
        <li key={month} className="flex min-w-0 flex-1 flex-col items-center" aria-label={`${formatMonth(month)}: ${count} ${unit}`}>
          <div className="flex w-full flex-1 flex-col items-center justify-end border-b border-slate-200">
            <span className="mb-1 text-xs font-semibold tabular-nums text-slate-700">{formatNumber(count)}</span>
            {/* 85% leaves room for the value label above the tallest bar. */}
            <span className={`w-full max-w-12 rounded-t ${barClass}`} style={{ height: `${(count / max) * 85}%` }} />
          </div>
          <span className="mt-1.5 text-xs text-slate-500">{formatMonth(month)}</span>
        </li>
      ))}
    </ul>
  );
};
