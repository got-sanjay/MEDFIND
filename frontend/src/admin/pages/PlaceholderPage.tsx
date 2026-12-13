import React from 'react';
import { Card } from '../../components/ui/Card';
import { AdminSection, sectionHref } from '../navigation';

export const PlaceholderPage: React.FC<{ section: AdminSection }> = ({ section: { icon: Icon, label, planned } }) => (
  <Card className="py-16 text-center">
    <span className="mx-auto grid h-14 w-14 place-items-center rounded-xl bg-brand-50 text-brand-700">
      <Icon className="h-7 w-7" aria-hidden="true" />
    </span>
    <h2 className="mt-4 text-lg font-bold">{label} is not built yet</h2>
    <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">{planned}</p>
    <a href={sectionHref('overview')} className="mt-5 inline-block text-sm font-semibold text-brand-700 hover:underline">
      Back to overview
    </a>
  </Card>
);
