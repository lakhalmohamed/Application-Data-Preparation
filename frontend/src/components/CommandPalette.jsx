import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Search, CornerDownLeft, Sun, Zap, Play, Wand2, Trophy, ExternalLink, FileText, Download, Undo2, RotateCcw, FileCode,
} from 'lucide-react';
import { useData } from '../context/DataContext';
import { navItems } from './navItems';

const normalize = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

const CommandPalette = ({ open, onClose, setCurrentPage, theme, setTheme }) => {
  const data = useData();
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const inputRef = useRef(null);
  const listRef = useRef(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setActive(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  const commands = useMemo(() => {
    const has = !!data.metadata;
    const go = (id) => () => setCurrentPage(id);
    const list = [
      ...navItems.map((n, i) => ({ id: `nav:${n.id}`, group: 'Navigation', label: n.label, hint: n.hint, icon: n.icon, shortcut: `${i + 1}`, run: go(n.id) })),
      { id: 'theme', group: 'Apparence', label: theme === 'neon' ? 'Passer au thème Studio (clair)' : 'Passer au thème Neon (sombre)', icon: theme === 'neon' ? Sun : Zap, run: () => setTheme(theme === 'neon' ? 'studio' : 'neon') },
      { id: 'analyze', group: 'Actions', label: "Lancer l'analyse sémantique", icon: Play, enabled: has, run: async () => { await data.runAnalysis(); setCurrentPage('audit'); } },
      { id: 'autoprep', group: 'Actions', label: "Auto-Prep : appliquer toutes les recommandations", hint: 'Nettoyage automatique en un clic', icon: Wand2, enabled: has, run: async () => {
        if (!data.analysisResults) await data.runAnalysis();
        setCurrentPage('audit');
        await data.applyAutoPrep({});
      } },
      { id: 'leaderboard', group: 'Actions', label: 'Lancer le leaderboard de modèles', icon: Trophy, enabled: !!data.mlResults, hint: data.mlResults ? '' : 'Nécessite une pipeline ML', run: async () => { setCurrentPage('ml'); await data.runLeaderboard(); } },
      { id: 'undo', group: 'Actions', label: 'Annuler la dernière opération', icon: Undo2, enabled: has && data.cleaningHistory?.length > 0, run: () => data.undoLastOperation() },
      { id: 'reset', group: 'Actions', label: 'Réinitialiser le dataset (état original)', icon: RotateCcw, enabled: has, run: () => data.resetDataset() },
      { id: 'report-open', group: 'Exports', label: 'Ouvrir le rapport HTML interactif', icon: ExternalLink, enabled: has, run: () => data.previewHtmlReport('rapport_audit_preparation') },
      { id: 'report-word', group: 'Exports', label: 'Télécharger le rapport Word (.docx)', icon: FileText, enabled: has, run: () => data.generateReport('rapport_audit_preparation', 'word') },
      { id: 'export-csv', group: 'Exports', label: 'Exporter le dataset nettoyé (CSV)', icon: Download, enabled: has, run: () => data.exportCleanedDataset('dataset_prepare', 'csv') },
      { id: 'export-pipeline', group: 'Exports', label: 'Exporter la pipeline (.joblib)', icon: FileCode, enabled: !!data.mlResults, run: () => data.exportPipeline('pipeline_entrainee.joblib') },
    ];
    return list.map((c) => ({ enabled: true, ...c }));
  }, [data, theme, setCurrentPage, setTheme]);

  const filtered = useMemo(() => {
    const q = normalize(query.trim());
    if (!q) return commands;
    return commands
      .map((c) => {
        const hay = normalize(`${c.label} ${c.hint || ''} ${c.group}`);
        const idx = hay.indexOf(q);
        const words = q.split(/\s+/).every((w) => hay.includes(w));
        return { c, score: idx === 0 ? 0 : idx > 0 ? 1 : words ? 2 : -1 };
      })
      .filter((x) => x.score >= 0)
      .sort((a, b) => a.score - b.score)
      .map((x) => x.c);
  }, [commands, query]);

  useEffect(() => { setActive(0); }, [query]);
  useEffect(() => {
    listRef.current?.querySelector(`[data-idx="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [active]);

  if (!open) return null;

  const execute = async (cmd) => {
    if (!cmd || !cmd.enabled) return;
    onClose();
    try { await cmd.run(); } catch (err) { /* notifications handled in context */ }
  };

  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, filtered.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); execute(filtered[active]); }
    else if (e.key === 'Escape') { e.preventDefault(); onClose(); }
  };

  let lastGroup = null;
  return (
    <div className="fixed inset-0 z-[70] flex items-start justify-center pt-[12vh] px-4" onMouseDown={onClose}>
      <div className="absolute inset-0 bg-slate-950/50 backdrop-blur-sm" />
      <div
        className="cmdk relative w-full max-w-xl rounded-2xl border border-gray-200 bg-card shadow-2xl overflow-hidden animate-fade-up"
        onMouseDown={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Palette de commandes"
      >
        <div className="flex items-center gap-3 px-4 border-b border-gray-200">
          <Search className="w-5 h-5 text-gray-400" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Rechercher une page, une action, un export…"
            className="flex-1 h-14 bg-transparent outline-none text-base text-gray-900 placeholder:text-gray-400 border-0 focus:ring-0"
          />
          <kbd className="text-[10px] font-mono px-1.5 py-0.5 rounded border border-gray-200 text-gray-500">ESC</kbd>
        </div>
        <div ref={listRef} className="max-h-[55vh] overflow-auto py-2">
          {!filtered.length && <p className="px-4 py-8 text-center text-sm text-gray-400">Aucune commande pour « {query} »</p>}
          {filtered.map((c, i) => {
            const header = c.group !== lastGroup ? (lastGroup = c.group) : null;
            const Icon = c.icon;
            return (
              <React.Fragment key={c.id}>
                {header && <p className="px-4 pt-3 pb-1 text-[10px] uppercase tracking-[0.18em] font-semibold text-gray-400">{header}</p>}
                <button
                  data-idx={i}
                  onMouseMove={() => setActive(i)}
                  onClick={() => execute(c)}
                  disabled={!c.enabled}
                  className={`cmdk-item w-full flex items-center gap-3 px-4 py-2.5 text-left transition-colors disabled:opacity-40 ${i === active ? 'cmdk-active bg-gray-100' : ''}`}
                >
                  <span className={`grid place-items-center w-8 h-8 rounded-lg ${i === active ? 'brand-gradient text-white' : 'bg-gray-100 text-gray-500'}`}>
                    {Icon && <Icon className="w-4 h-4" />}
                  </span>
                  <span className="flex-1 min-w-0">
                    <span className="block text-sm font-medium text-gray-900 truncate">{c.label}</span>
                    {c.hint && <span className="block text-xs text-gray-500 truncate">{c.hint}</span>}
                  </span>
                  {c.shortcut && <kbd className="text-[10px] font-mono px-1.5 py-0.5 rounded border border-gray-200 text-gray-500">Alt+{c.shortcut}</kbd>}
                  {i === active && <CornerDownLeft className="w-4 h-4 text-gray-400" />}
                </button>
              </React.Fragment>
            );
          })}
        </div>
        <div className="flex items-center justify-between px-4 py-2 border-t border-gray-200 text-[11px] text-gray-500">
          <span><kbd className="font-mono">↑↓</kbd> naviguer · <kbd className="font-mono">↵</kbd> exécuter</span>
          <span className="font-mono">Ctrl/⌘ + K</span>
        </div>
      </div>
    </div>
  );
};

export default CommandPalette;
