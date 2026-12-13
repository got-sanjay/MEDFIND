import React from 'react';

interface CardProps {
  title?: string;
  description?: string;
  className?: string;
  children: React.ReactNode;
}

export const Card: React.FC<CardProps> = ({ title, description, className = '', children }) => (
  <section className={`min-w-0 rounded-xl border border-slate-200 bg-white p-5 ${className}`}>
    {title && (
      <header className="mb-4">
        <h2 className="text-base font-bold text-slate-900">{title}</h2>
        {description && <p className="mt-0.5 text-sm text-slate-500">{description}</p>}
      </header>
    )}
    {children}
  </section>
);
