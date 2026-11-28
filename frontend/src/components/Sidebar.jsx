import React from 'react';
import { Check, Database } from 'lucide-react';
import { useData } from '../context/DataContext';
import Logo from './Logo';
import { navItems } from './navItems';
import { displayFileName } from '../utils/displayName';

const Sidebar = ({ currentPage, setCurrentPage }) => {
  const { metadata, analysisResults, cleaningHistory, mlResults, quality } = useData();

  const done = {
    import: !!metadata,
    eda: !!analysisResults,
    audit: !!analysisResults,
    cleaning: (cleaningHistory?.length || 0) > 0,
    ml: !!mlResults,
  };
  const progress = Math.round((Object.values(done).filter(Boolean).length / Object.keys(done).length) * 100);

  return (
    <aside className="w-72 shrink-0 min-h-screen sticky top-0 h-screen flex flex-col bg-sidebar text-slate-300 relative overflow-hidden">
      <div className="pointer-events-none absolute -top-24 -left-24 w-72 h-72 rounded-full bg-indigo-600/30 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 -right-24 w-72 h-72 rounded-full bg-fuchsia-600/20 blur-3xl" />

      <div className="relative px-6 pt-6 pb-5">
        <div className="flex items-center gap-3">
          <Logo className="w-11 h-11" />
          <div>
            <h1 className="font-display text-white font-bold text-xl leading-none tracking-tight">
              AutoData<span className="text-brand-gradient">Prep</span>
            </h1>
            <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500 mt-1.5">ML Data Studio</p>
          </div>
        </div>
      </div>

      <div className="relative px-6 pb-4">
        <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-500 mb-2">
          <span>Progression du pipeline</span>
          <span className="text-slate-300 font-semibold">{progress}%</span>
        </div>
        <div className="h-1.5 rounded-full bg-white/5 overflow-hidden">
          <div className="h-full brand-gradient rounded-full transition-all duration-700" style={{ width: `${progress}%` }} />
        </div>
      </div>

      <nav className="relative flex-1 px-4 py-2 overflow-y-auto">
        <ol className="relative">
          <span className="absolute left-[27px] top-5 bottom-5 w-px bg-gradient-to-b from-cyan-400/40 via-indigo-500/30 to-fuchsia-500/20" />
          {navItems.map((item, idx) => {
            const Icon = item.icon;
            const isActive = currentPage === item.id;
            const isDone = done[item.id];
            return (
              <li key={item.id} className="relative">
                <button
                  onClick={() => setCurrentPage(item.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`group w-full flex items-center gap-3 pl-2 pr-3 py-2.5 my-0.5 rounded-xl text-left transition-all ${
                    isActive ? 'bg-white/[0.07] text-white shadow-[inset_0_0_0_1px_rgba(255,255,255,0.08)]' : 'hover:bg-white/[0.04] hover:text-white'
                  }`}
                >
                  <span
                    className={`relative z-10 grid place-items-center w-9 h-9 rounded-xl border transition-all ${
                      isActive
                        ? 'brand-gradient border-transparent text-white shadow-[0_0_24px_-4px_rgba(99,102,241,0.9)]'
                        : isDone
                          ? 'bg-emerald-500/15 border-emerald-400/30 text-emerald-300'
                          : 'bg-sidebar border-white/10 text-slate-400 group-hover:text-white group-hover:border-white/20'
                    }`}
                  >
                    {isDone && !isActive ? <Check className="w-4 h-4" /> : <Icon className="w-[18px] h-[18px]" />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-2">
                      <span className="text-[10px] font-mono text-slate-500">{String(idx + 1).padStart(2, '0')}</span>
                      <span className="font-medium text-sm truncate">{item.label}</span>
                    </span>
                    <span className={`block text-[11px] truncate ${isActive ? 'text-indigo-200/80' : 'text-slate-500'}`}>{item.hint}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      <div className="relative p-4">
        <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-slate-500 mb-2">
            <Database className="w-3.5 h-3.5" /> Dataset actif
          </div>
          {metadata ? (
            <>
              <p className="text-sm font-semibold text-white truncate" title={displayFileName(metadata.file_name)}>{displayFileName(metadata.file_name)}</p>
              <p className="text-xs text-slate-400 mt-0.5 font-mono">
                {metadata.rows?.toLocaleString('fr-FR')} × {metadata.cols} · {metadata.memory_formatted}
              </p>
              {quality && (
                <div className="mt-3">
                  <div className="flex items-center justify-between text-[11px] mb-1">
                    <span className="uppercase tracking-wider text-slate-500">Qualité</span>
                    <span className="font-mono font-semibold text-white">{Math.round(quality.score)} · {quality.grade}</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                    <div className="h-full brand-gradient rounded-full" style={{ width: `${quality.score}%`, transition: 'width .8s ease' }} />
                  </div>
                </div>
              )}
            </>
          ) : (
            <p className="text-sm text-slate-400">Aucun fichier chargé</p>
          )}
        </div>
      </div>
    </aside>
  );
};

export default Sidebar;
