import React, { useState } from 'react';
import { Search } from 'lucide-react';
import type { AdminOverview } from '../../types/admin';
import { useDismissable } from '../hooks/useDismissable';
import { ADMIN_SECTIONS, sectionHref } from '../navigation';

/** Searches what is already loaded: section names and recent activity. */
export const SearchBox: React.FC<{ overview: AdminOverview | null }> = ({ overview }) => {
  const [query, setQuery] = useState('');
  const { open, setOpen, ref } = useDismissable();
  const term = query.trim().toLowerCase();

  const sections = ADMIN_SECTIONS.filter((section) => section.label.toLowerCase().includes(term)).map((section) => ({
    key: section.id,
    title: section.label,
    detail: 'Section',
    href: sectionHref(section.id),
  }));
  const activity = (overview?.recent_activity ?? [])
    .filter((item) => `${item.title} ${item.detail}`.toLowerCase().includes(term))
    .map((item) => ({ key: item.id, title: item.title, detail: item.detail, href: sectionHref('overview') }));
  const results = term ? [...sections, ...activity].slice(0, 7) : [];

  const go = (href: string) => {
    window.location.hash = href;
    setQuery('');
    setOpen(false);
  };

  return (
    <div className="relative" ref={ref}>
      <form
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          if (results[0]) go(results[0].href);
        }}
      >
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
        <input
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          placeholder="Search sections and activity"
          aria-label="Search sections and recent activity"
          className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-sm focus:border-brand-500 focus:bg-white focus:outline-2 focus:outline-brand-200"
        />
      </form>
      {open && term && (
        <ul className="absolute inset-x-0 top-full z-10 mt-1 overflow-hidden rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          {results.length === 0 && <li className="px-3 py-2 text-sm text-slate-500">No matches for “{query.trim()}”</li>}
          {results.map((result) => (
            <li key={result.key}>
              <button type="button" onClick={() => go(result.href)} className="block w-full px-3 py-2 text-left hover:bg-brand-50 focus-visible:bg-brand-50">
                <span className="block text-sm font-medium">{result.title}</span>
                <span className="block text-xs text-slate-500">{result.detail}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
