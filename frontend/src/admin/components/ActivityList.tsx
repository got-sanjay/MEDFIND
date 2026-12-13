import React from 'react';
import { ClipboardCheck, ClipboardList, ShoppingBag, UserPlus } from 'lucide-react';
import type { ActivityItem } from '../../types/admin';
import { formatDateTime } from '../format';

const icons = {
  USER_REGISTERED: UserPlus,
  PRESCRIPTION_UPLOADED: ClipboardList,
  PRESCRIPTION_REVIEWED: ClipboardCheck,
  ORDER_PLACED: ShoppingBag,
};

export const ActivityList: React.FC<{ items: ActivityItem[] | undefined }> = ({ items }) => {
  if (!items?.length) {
    return <p className="py-6 text-center text-sm text-slate-500">{items ? 'No activity yet.' : 'No data to show.'}</p>;
  }

  return (
    <ul className="divide-y divide-slate-100">
      {items.map((item) => {
        const Icon = icons[item.type];
        return (
          <li key={item.id} className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-navy-800">
              <Icon className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold">{item.title}</span>
              <span className="block truncate text-xs text-slate-500">{item.detail}</span>
            </span>
            <time dateTime={item.occurred_at} className="shrink-0 text-xs text-slate-500">
              {formatDateTime(item.occurred_at)}
            </time>
          </li>
        );
      })}
    </ul>
  );
};
