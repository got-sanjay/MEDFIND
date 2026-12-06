import React from 'react';
import { ShieldCheck, Building2, CheckCircle2 } from 'lucide-react';

const TICKER_ITEMS = [
  { name: 'KMCH Network', role: 'Verified Medical Hub', icon: Building2 },
  { name: 'PSG Hospitals', role: 'Clinical Validation Center', icon: Building2 },
  { name: 'Sun Pharma', role: 'GMP Certified Manufacturer', icon: ShieldCheck },
  { name: 'Cipla', role: 'Quality Assured Drugs', icon: ShieldCheck },
  { name: "Dr. Reddy's", role: 'FDA Approved Lines', icon: ShieldCheck },
  { name: 'Dolo 650', role: 'Paracetamol IP Batch Active', icon: CheckCircle2 },
  { name: 'Augmentin 625', role: 'Scheduled Prescription Item', icon: CheckCircle2 },
  { name: 'Abbott Healthcare', role: 'Cold-Chain Certified', icon: ShieldCheck },
  { name: 'Apollo 24x7 Coimbatore', role: 'Express Dispensation Node', icon: Building2 },
  { name: 'G. Kuppuswamy Naidu Memorial', role: 'Hospital Network', icon: Building2 },
];

export const BrandMarquee: React.FC = () => {
  return (
    <div className="w-full bg-slate-900 border-y border-slate-800 text-slate-300 py-2.5 overflow-hidden select-none">
      <div className="flex items-center">
        <div className="shrink-0 px-4 flex items-center gap-2 border-r border-slate-700 bg-slate-900 z-10">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span className="text-[11px] font-mono tracking-widest text-emerald-400 font-bold uppercase whitespace-nowrap">
            NETWORK TELEMETRY
          </span>
        </div>

        <div className="overflow-hidden flex-1 relative">
          <div className="animate-marquee flex gap-8 whitespace-nowrap">
            {/* First sequence */}
            {TICKER_ITEMS.map((item, idx) => {
              const Icon = item.icon;
              return (
                <div key={`t1-${idx}`} className="inline-flex items-center gap-2.5 px-3 py-1 bg-slate-800/60 rounded-md border border-slate-700/60">
                  <Icon className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="text-xs font-semibold text-slate-100">{item.name}</span>
                  <span className="text-[10px] text-slate-400 font-mono">[{item.role}]</span>
                </div>
              );
            })}
            {/* Second sequence for seamless loop */}
            {TICKER_ITEMS.map((item, idx) => {
              const Icon = item.icon;
              return (
                <div key={`t2-${idx}`} className="inline-flex items-center gap-2.5 px-3 py-1 bg-slate-800/60 rounded-md border border-slate-700/60">
                  <Icon className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="text-xs font-semibold text-slate-100">{item.name}</span>
                  <span className="text-[10px] text-slate-400 font-mono">[{item.role}]</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};

