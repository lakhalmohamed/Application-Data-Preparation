import React, { useCallback, useEffect, useState } from 'react';
import { FlaskConical, RefreshCw, ExternalLink, Loader2 } from 'lucide-react';
import { useData } from '../../context/DataContext';

const fmt = (v) => (typeof v === 'number' ? v.toFixed(4) : '—');
const KEY_METRICS = ['cv_f1_macro_mean', 'cv_accuracy_mean', 'cv_roc_auc_mean', 'cv_r2_mean', 'cv_rmse_mean', 'best_f1_macro', 'best_accuracy', 'best_r2', 'best_rmse', 'lift_vs_baseline'];

const MLflowPanel = ({ enabled, onToggle, experiment, onExperiment, refreshKey }) => {
  const { fetchMlflowStatus, fetchMlflowRuns, startMlflowUi } = useData();
  const [status, setStatus] = useState(null);
  const [runs, setRuns] = useState([]);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const st = await fetchMlflowStatus();
      setStatus(st);
      if (st.available) setRuns((await fetchMlflowRuns(experiment || 'AutoDataPrep')).runs);
    } catch (e) { setStatus({ available: false, error: e.message }); }
  }, [fetchMlflowStatus, fetchMlflowRuns, experiment]);

  useEffect(() => { refresh(); }, [refresh, refreshKey]);

  const openUi = async () => {
    setBusy(true);
    try {
      const res = await startMlflowUi();
      for (let i = 0; i < 20 && !res.running; i += 1) {
        await new Promise((r) => setTimeout(r, 1000));
        const st = await fetchMlflowStatus();
        if (st.ui.running) { res.running = true; break; }
      }
      window.open(res.url, '_blank', 'noopener');
      refresh();
    } catch (e) { /* notified */ } finally { setBusy(false); }
  };

  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6 mt-6">
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl brand-gradient grid place-items-center text-white"><FlaskConical className="w-5 h-5" /></span>
          <div>
            <h2 className="text-xl font-semibold">Suivi MLflow</h2>
            <p className="text-sm text-gray-500">
              {status?.available ? <>MLflow {status.version} · <span className="font-mono text-xs">{status.tracking_uri}</span></> : "MLflow n'est pas installé sur le serveur (pip install mlflow)."}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={refresh} className="px-3 py-2 rounded-lg border border-gray-300 text-gray-600" title="Actualiser"><RefreshCw className="w-4 h-4" /></button>
          <button onClick={openUi} disabled={!status?.available || busy}
            className="px-4 py-2 bg-primary text-white rounded-lg flex items-center gap-2 font-semibold disabled:opacity-50">
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <ExternalLink className="w-4 h-4" />}
            {status?.ui?.running ? 'Ouvrir MLflow UI' : 'Lancer MLflow UI'}
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 mb-4 text-sm">
        <label className="flex items-center gap-2 font-medium text-gray-700 cursor-pointer">
          <input type="checkbox" checked={enabled} disabled={!status?.available} onChange={(e) => onToggle(e.target.checked)} />
          Enregistrer chaque pipeline et leaderboard dans MLflow
        </label>
        <label className="flex items-center gap-2 text-gray-600">Expérience
          <input value={experiment} onChange={(e) => onExperiment(e.target.value)} className="px-3 py-1.5 border border-gray-300 rounded-lg font-mono w-48" />
        </label>
      </div>

      {runs.length > 0 ? (
        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 table-head sticky top-0">
              <tr className="text-[11px] uppercase tracking-wider text-gray-500">
                <th className="px-3 py-2 text-left">Run</th>
                <th className="px-3 py-2 text-left">Date</th>
                <th className="px-3 py-2 text-left">Paramètres</th>
                <th className="px-3 py-2 text-left">Métriques clés</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {runs.map((r) => (
                <tr key={r.run_id}>
                  <td className="px-3 py-2">
                    <span className={`text-[10px] uppercase font-bold px-1.5 py-0.5 rounded mr-2 ${r.kind === 'leaderboard' ? 'bg-amber-100 text-amber-700' : 'bg-indigo-100 text-indigo-700'}`}>{r.kind}</span>
                    <span className="font-medium text-gray-900">{r.name}</span>
                    <span className="block text-[11px] font-mono text-gray-400">{r.run_id.slice(0, 10)} · {r.status}</span>
                  </td>
                  <td className="px-3 py-2 text-xs text-gray-500 whitespace-nowrap">{new Date(r.start_time).toLocaleString('fr-FR')}</td>
                  <td className="px-3 py-2 text-[11px] text-gray-600">
                    {['categorical_encoder', 'numeric_scaler', 'resampling', 'cv_model', 'cv_folds', 'cv_repeats', 'n_features_in'].filter((k) => r.params[k]).map((k) => (
                      <span key={k} className="inline-block mr-1 mb-1 px-1.5 py-0.5 rounded bg-gray-100 font-mono">{k.replace('categorical_', '').replace('numeric_', '')}={r.params[k]}</span>
                    ))}
                  </td>
                  <td className="px-3 py-2 text-[11px] font-mono text-gray-700">
                    {KEY_METRICS.filter((k) => r.metrics[k] !== undefined).slice(0, 3).map((k) => <div key={k}>{k} = {fmt(r.metrics[k])}</div>)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : status?.available && <p className="text-sm text-gray-500">Aucun run pour l'expérience « {experiment} ». Activez le suivi puis générez la pipeline.</p>}
    </div>
  );
};

export default MLflowPanel;
