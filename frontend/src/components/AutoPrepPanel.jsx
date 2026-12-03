import React, { useEffect, useState } from 'react';
import { Wand2, Loader2, CheckCircle2, ArrowRight, ShieldCheck } from 'lucide-react';
import { useData } from '../context/DataContext';

const OP_STYLE = {
  drop_duplicates: 'bg-red-50 text-red-600',
  drop_column: 'bg-red-50 text-red-600',
  text: 'bg-indigo-50 text-indigo-700',
  group_rare: 'bg-indigo-50 text-indigo-700',
  clip_outliers: 'bg-yellow-50 text-yellow-700',
  impute: 'bg-green-50 text-green-700',
};
const OP_LABEL = { drop_duplicates: 'Doublons', drop_column: 'Colonne', text: 'Texte', group_rare: 'Modalités', clip_outliers: 'Aberrants', impute: 'Imputation' };

const AutoPrepPanel = () => {
  const { analysisResults, cleaningHistory, planAutoPrep, applyAutoPrep, loading } = useData();
  const [options, setOptions] = useState({ include_outliers: true, include_drop_columns: true });
  const [plan, setPlan] = useState(null);
  const [selected, setSelected] = useState(new Set());
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!analysisResults) return;
    let cancelled = false;
    planAutoPrep(options).then((data) => {
      if (cancelled) return;
      setPlan(data);
      setSelected(new Set(data.steps.map((s) => s.id)));
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [analysisResults, cleaningHistory, options]);

  const toggle = (id) => setSelected((prev) => {
    const next = new Set(prev);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });

  const apply = async () => {
    setBusy(true);
    try {
      setResult(await applyAutoPrep({ ...options, step_ids: Array.from(selected) }));
    } catch (err) {
      // notification already shown
    } finally {
      setBusy(false);
    }
  };

  const steps = plan?.steps || [];

  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6 h-full flex flex-col">
      <div className="flex items-start justify-between gap-4 mb-1">
        <div className="flex items-center gap-3">
          <Wand2 className="w-5 h-5 text-primary" />
          <h2 className="text-lg font-semibold text-gray-900">Auto-Prep en un clic</h2>
        </div>
        <span className="text-xs font-mono px-2 py-0.5 rounded-md bg-gray-100 text-gray-600">{selected.size}/{steps.length} étapes</span>
      </div>
      <p className="text-sm text-gray-500 mb-4">Applique automatiquement les recommandations de l'audit, dans le bon ordre, avec traçabilité complète (annulable).</p>

      <div className="flex flex-wrap gap-4 mb-3 text-sm text-gray-600">
        <label className="flex items-center gap-2"><input type="checkbox" checked={options.include_outliers} onChange={(e) => setOptions((o) => ({ ...o, include_outliers: e.target.checked }))} />Traiter les aberrants</label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={options.include_drop_columns} onChange={(e) => setOptions((o) => ({ ...o, include_drop_columns: e.target.checked }))} />Supprimer les colonnes inutiles</label>
      </div>
      {plan?.protected_columns?.length > 0 && (
        <p className="flex items-center gap-1.5 text-xs text-gray-500 mb-3"><ShieldCheck className="w-3.5 h-3.5 text-primary" />Cible protégée : <span className="font-mono">{plan.protected_columns.join(', ')}</span></p>
      )}

      <div className="flex-1 overflow-auto max-h-72 rounded-lg border border-gray-200 divide-y divide-gray-200 mb-4">
        {!plan && <div className="p-6 text-center text-sm text-gray-400"><Loader2 className="w-4 h-4 animate-spin inline mr-2" />Préparation du plan…</div>}
        {plan && !steps.length && (
          <div className="p-6 text-center text-sm text-gray-500"><CheckCircle2 className="w-6 h-6 mx-auto mb-2 text-green-500" />Rien à corriger : le dataset est déjà propre.</div>
        )}
        {steps.map((s, i) => (
          <label key={s.id} className="flex items-start gap-3 px-4 py-2.5 hover:bg-gray-50 cursor-pointer">
            <input type="checkbox" className="mt-1" checked={selected.has(s.id)} onChange={() => toggle(s.id)} />
            <span className="text-xs font-mono text-gray-400 mt-0.5 w-5">{String(i + 1).padStart(2, '0')}</span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className={`text-[10px] uppercase tracking-wider font-bold px-1.5 py-0.5 rounded ${OP_STYLE[s.op]}`}>{OP_LABEL[s.op]}</span>
                <span className="text-sm font-medium text-gray-900">{s.label}</span>
              </div>
              {s.reason && <p className="text-xs text-gray-500 mt-0.5 truncate" title={s.reason}>{s.reason}</p>}
            </div>
          </label>
        ))}
      </div>

      {result && (
        <div className="mb-4 p-3 rounded-lg bg-green-50 border border-green-200 text-sm text-green-800 flex flex-wrap items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          {result.applied.length} opération(s) appliquée(s) · qualité
          <span className="font-mono">{result.quality_before.score}</span><ArrowRight className="w-3.5 h-3.5" /><span className="font-mono font-bold">{result.quality_after.score}</span>
          · {result.shape_before[0]}×{result.shape_before[1]} <ArrowRight className="w-3.5 h-3.5" /> {result.shape_after[0]}×{result.shape_after[1]}
        </div>
      )}

      <button
        onClick={apply}
        disabled={busy || loading || !selected.size}
        className="w-full px-4 py-3 bg-primary text-white rounded-lg flex items-center justify-center gap-2 font-semibold disabled:opacity-50"
      >
        {busy ? <Loader2 className="w-5 h-5 animate-spin" /> : <Wand2 className="w-5 h-5" />}
        {busy ? 'Application…' : `Lancer l'Auto-Prep (${selected.size} étape${selected.size > 1 ? 's' : ''})`}
      </button>
    </div>
  );
};

export default AutoPrepPanel;
