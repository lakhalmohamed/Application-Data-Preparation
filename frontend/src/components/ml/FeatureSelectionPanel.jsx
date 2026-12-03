import React, { useState } from 'react';
import { Filter, Loader2, Sparkles, Check } from 'lucide-react';
import { useData } from '../../context/DataContext';

const METHODS = [
  ['mutual_info', 'Information mutuelle'],
  ['f_test', 'ANOVA / F-test'],
  ['random_forest', 'Random Forest'],
];
const SHORT = { mutual_info: 'MI', f_test: 'F', random_forest: 'RF' };

const FeatureSelectionPanel = ({ targetCol, testSize, splitStrategy, selected, onChange }) => {
  const { rankFeatures, metadata } = useData();
  const [methods, setMethods] = useState(METHODS.map(([m]) => m));
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [topK, setTopK] = useState(10);

  const all = (metadata?.columns || []).filter((c) => c !== targetCol);
  const current = selected || all;
  const rows = result?.target_col === targetCol ? result.features : [];

  const run = async () => {
    setBusy(true);
    try {
      const res = await rankFeatures({ target_col: targetCol, methods, test_size: testSize, split_strategy: splitStrategy });
      setResult(res);
      setTopK(Math.min(10, res.features.length));
    } catch (e) { /* notified */ } finally { setBusy(false); }
  };

  const toggle = (f) => {
    const next = current.includes(f) ? current.filter((c) => c !== f) : [...current, f];
    onChange(next.length === all.length ? null : next);
  };

  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl brand-gradient grid place-items-center text-white"><Filter className="w-5 h-5" /></span>
          <div>
            <h2 className="text-xl font-semibold">Sélection de variables</h2>
            <p className="text-sm text-gray-500">Scores calculés sur le split d'entraînement uniquement (aucune fuite du test).</p>
          </div>
        </div>
        <button onClick={run} disabled={busy || !targetCol || !methods.length}
          className="px-5 py-2.5 bg-primary text-white rounded-lg flex items-center gap-2 font-semibold disabled:opacity-50">
          {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
          {busy ? 'Calcul…' : rows.length ? 'Recalculer' : 'Classer les variables'}
        </button>
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        {METHODS.map(([m, label]) => {
          const on = methods.includes(m);
          return (
            <button key={m} onClick={() => setMethods(on ? methods.filter((x) => x !== m) : [...methods, m])}
              className={`px-3 py-1.5 rounded-full text-xs font-semibold border flex items-center gap-1.5 ${on ? 'bg-indigo-50 border-indigo-300 text-indigo-700' : 'border-gray-300 text-gray-500'}`}>
              {on && <Check className="w-3 h-3" />}{label}
            </button>
          );
        })}
        <span className="ml-auto text-xs text-gray-500 self-center">
          {selected ? `${selected.length}/${all.length} variables gardées` : `Toutes les variables (${all.length})`}
        </span>
      </div>

      {rows.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-2 mb-3 text-sm">
            <button onClick={() => onChange(result.recommended)} className="px-3 py-1.5 rounded-lg bg-green-50 text-green-700 font-semibold border border-green-200">
              Garder les recommandées ({result.recommended.length})
            </button>
            <div className="flex items-center gap-1">
              <button onClick={() => onChange(rows.slice(0, topK).map((r) => r.feature))} className="px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 font-semibold border border-indigo-200">
                Garder le top
              </button>
              <input type="number" min={1} max={rows.length} value={topK}
                onChange={(e) => setTopK(Math.max(1, Math.min(rows.length, parseInt(e.target.value || '1', 10))))}
                className="w-16 px-2 py-1.5 border border-gray-300 rounded-lg font-mono" />
            </div>
            <button onClick={() => onChange(null)} className="px-3 py-1.5 rounded-lg border border-gray-300 text-gray-600">Tout garder</button>
            <span className="ml-auto text-xs text-gray-500 font-mono">{result.task_type} · {result.n_rows_used} lignes ({result.computed_on})</span>
          </div>
          <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 table-head sticky top-0">
                <tr className="text-[11px] uppercase tracking-wider text-gray-500">
                  <th className="px-3 py-2 text-left w-8"></th>
                  <th className="px-3 py-2 text-left">#</th>
                  <th className="px-3 py-2 text-left">Variable</th>
                  <th className="px-3 py-2 text-left w-48">Score combiné</th>
                  {result.methods.map((m) => <th key={m} className="px-3 py-2 text-right" title={result.method_labels[m]}>{SHORT[m]}</th>)}
                  <th className="px-3 py-2 text-left">Signaux</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {rows.map((r) => {
                  const kept = current.includes(r.feature);
                  return (
                    <tr key={r.feature} className={kept ? '' : 'opacity-50'}>
                      <td className="px-3 py-2"><input type="checkbox" checked={kept} onChange={() => toggle(r.feature)} /></td>
                      <td className="px-3 py-2 font-mono text-gray-400">{r.rank}</td>
                      <td className="px-3 py-2 font-medium text-gray-900 whitespace-nowrap">
                        {r.feature}
                        {r.recommended && <span className="ml-2 text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-green-100 text-green-700">reco</span>}
                        <span className="block text-[11px] text-gray-400 font-mono">{r.dtype}</span>
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-2">
                          <div className="flex-1 h-2 rounded-full bg-gray-100 overflow-hidden min-w-[60px]">
                            <div className="h-full brand-gradient rounded-full" style={{ width: `${Math.max(2, r.score * 100)}%` }} />
                          </div>
                          <span className="font-mono font-semibold text-gray-900">{r.score.toFixed(2)}</span>
                        </div>
                      </td>
                      {result.methods.map((m) => (
                        <td key={m} className="px-3 py-2 text-right font-mono text-xs text-gray-600" title={`${result.method_labels[m]} : ${r.scores[m]}`}>
                          {r.normalized[m].toFixed(2)}
                        </td>
                      ))}
                      <td className="px-3 py-2">
                        <div className="flex flex-wrap gap-1">
                          {r.flags.map((f) => <span key={f} className="text-[10px] px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200 whitespace-nowrap">{f}</span>)}
                          {r.p_value !== undefined && r.p_value > 0.05 && <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-100 text-gray-500">p = {r.p_value.toFixed(2)}</span>}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-gray-500 mt-2">Score combiné = moyenne des scores normalisés (0–1). Recommandées : variables couvrant 95 % du score total, hors constantes et redondantes (|r| ≥ 0,95).</p>
        </>
      )}
    </div>
  );
};

export default FeatureSelectionPanel;
