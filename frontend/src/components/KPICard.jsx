import React from 'react';

const tones = [
  'from-cyan-400 to-indigo-500',
  'from-indigo-500 to-violet-500',
  'from-violet-500 to-fuchsia-500',
  'from-fuchsia-500 to-rose-500',
  'from-amber-400 to-orange-500',
  'from-emerald-400 to-teal-500',
];

const hash = (s = '') => [...s].reduce((a, c) => a + c.charCodeAt(0), 0);

const KPICard = ({ title, value, icon: Icon }) => {
  const tone = tones[hash(title) % tones.length];
  return (
    <div className="bg-card group relative overflow-hidden rounded-lg border border-gray-200 p-5 shadow-sm hover:-translate-y-0.5">
      <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${tone} opacity-80`} />
      <div className={`absolute -right-8 -top-8 w-24 h-24 rounded-full bg-gradient-to-br ${tone} opacity-10 blur-xl group-hover:opacity-20 transition-opacity`} />
      <div className="relative flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-slate-500 text-[11px] font-semibold uppercase tracking-[0.14em]">{title}</p>
          <p className="font-display text-xl font-bold text-slate-900 mt-2 truncate" title={String(value)}>{value}</p>
        </div>
        {Icon && (
          <div className={`shrink-0 p-2.5 rounded-xl bg-gradient-to-br ${tone} text-white shadow-lg shadow-indigo-500/20`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  );
};

export default KPICard;
