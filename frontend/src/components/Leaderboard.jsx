import React from 'react';
import Plot from 'react-plotly.js';
import { Trophy, Loader2, Sparkles, Timer } from 'lucide-react';
import { useData } from '../context/DataContext';
import { plotTheme } from '../utils/plotTheme';

const METRIC_LABELS = { accuracy: 'Accuracy', balanced_accuracy: 'Bal. accuracy', f1_macro: 'F1 macro', roc_auc: 'ROC AUC', r2: 'R²', rmse: 'RMSE', mae: 'MAE' };
const MEDALS = ['#f5c542', '#c0c7d4', '#d08a4f'];

const Leaderboard = ({ onDone }) => {
  const { mlResults, leaderboard, runLeaderboard, loading } = useData();
  const [busy, setBusy] = React.useState(false);

  const run = async () => {
    setBusy(true);
    try { await runLeaderboard(); onDone?.(); } catch (err) { /* notified */ } finally { setBusy(false); }
  };

  const board = leaderboard?.leaderboard || [];
  const primary = leaderboard?.primary_metric;
  const metricKeys = board.length ? Object.keys(board.find((r) => !r.error)?.metrics || {}) : [];
  const values = board.filter((r) => !r.error).map((r) => r.metrics[primary]);
  const lo = Math.min(0, ...values);
  const hi = Math.max(...values, 1e-9);
  const pt = plotTheme();
  const fi = leaderboard?.feature_importance || [];

  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6 mt-6">
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div className="flex items-center gap-3">
          <Trophy className="w-6 h-6 text-primary" />
          <div>
            <h2 className="text-xl font-semibold">Leaderboard de modèles</h2>
            <p className="text-sm text-gray-500">6 modèles entraînés sur le train préparé et évalués sur le test intact, avec l'importance des variables du meilleur.</p>
          </div>
        </div>
        <button
          onClick={run}
          disabled={!mlResults || busy || loading}
          className="px-5 py-2.5 bg-primary text-white rounded-lg flex items-center gap-2 font-semibold disabled:opacity-50"
          title={!mlResults ? 'Générez d\'abord la pipeline' : ''}
        >
          {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
          {busy ? 'Entraînement…' : leaderboard ? 'Relancer' : 'Lancer le leaderboard'}
        </button>
      </div>

      {!mlResults && <p className="text-sm text-gray-500">Générez la pipeline ci-dessus pour comparer les modèles.</p>}

      {leaderboard && (
        <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
          <div className="xl:col-span-3 overflow-x-auto">
            <div className="flex flex-wrap gap-2 mb-3 text-xs">
              <span className="px-2 py-1 rounded-md bg-gray-100 text-gray-600 font-mono">train {leaderboard.n_train} · test {leaderboard.n_test}</span>
              <span className="px-2 py-1 rounded-md bg-gray-100 text-gray-600">classement : <b>{METRIC_LABELS[primary]}</b></span>
              {leaderboard.mlflow_run && (
                <span className={`px-2 py-1 rounded-md font-semibold ${leaderboard.mlflow_run.error ? 'bg-red-50 text-red-700' : 'bg-green-50 text-green-700'}`}>
                  {leaderboard.mlflow_run.error || `MLflow · ${leaderboard.mlflow_run.run_id.slice(0, 8)}`}
                </span>
              )}
              {leaderboard.lift_vs_baseline !== null && (
                <span className="px-2 py-1 rounded-md bg-green-50 text-green-700 font-semibold">+{leaderboard.lift_vs_baseline} vs baseline</span>
              )}
            </div>
            <table className="w-full text-sm">
              <thead className="bg-gray-50 table-head">
                <tr className="text-[11px] uppercase tracking-wider text-gray-500">
                  <th className="px-3 py-2 text-left">#</th>
                  <th className="px-3 py-2 text-left">Modèle</th>
                  <th className="px-3 py-2 text-left w-40">{METRIC_LABELS[primary]}</th>
                  {metricKeys.filter((k) => k !== primary).map((k) => <th key={k} className="px-3 py-2 text-right">{METRIC_LABELS[k] || k}</th>)}
                  <th className="px-3 py-2 text-right"><Timer className="w-3.5 h-3.5 inline" /></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {board.map((r) => {
                  const v = r.metrics[primary];
                  const best = r.model === leaderboard.best_model;
                  return (
                    <tr key={r.model} className={best ? 'bg-indigo-50/60' : r.baseline ? 'opacity-60' : ''}>
                      <td className="px-3 py-2.5">
                        {r.rank <= 3 && !r.error ? (
                          <span className="inline-grid place-items-center w-6 h-6 rounded-full text-[11px] font-bold text-gray-900" style={{ background: MEDALS[r.rank - 1] }}>{r.rank}</span>
                        ) : <span className="font-mono text-gray-400 pl-1.5">{r.rank}</span>}
                      </td>
                      <td className="px-3 py-2.5 font-medium text-gray-900 whitespace-nowrap">
                        {r.model}
                        {best && <span className="ml-2 text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-primary text-white">meilleur</span>}
                        {r.error && <span className="block text-xs text-red-600">{r.error}</span>}
                      </td>
                      <td className="px-3 py-2.5">
                        {v !== undefined && (
                          <div className="flex items-center gap-2">
                            <div className="flex-1 h-2 rounded-full bg-gray-100 overflow-hidden min-w-[60px]">
                              <div className="h-full brand-gradient rounded-full" style={{ width: `${Math.max(2, ((v - lo) / (hi - lo || 1)) * 100)}%` }} />
                            </div>
                            <span className="font-mono font-semibold text-gray-900">{v.toFixed(3)}</span>
                          </div>
                        )}
                      </td>
                      {metricKeys.filter((k) => k !== primary).map((k) => (
                        <td key={k} className="px-3 py-2.5 text-right font-mono text-gray-600">{r.metrics[k] !== undefined ? r.metrics[k].toFixed(3) : '—'}</td>
                      ))}
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-gray-500">{r.fit_seconds !== null ? `${r.fit_seconds}s` : '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="xl:col-span-2">
            {fi.length ? (
              <Plot
                data={[{
                  type: 'bar', orientation: 'h',
                  x: fi.map((f) => f.importance).reverse(), y: fi.map((f) => f.feature).reverse(),
                  error_x: { type: 'data', array: fi.map((f) => f.std).reverse(), color: pt.colors[2], thickness: 1 },
                  marker: { color: fi.map((_, i) => pt.colors[i % 2]).reverse() },
                }]}
                layout={pt.layout({ title: `Importance des variables · ${leaderboard.best_model}`, height: Math.max(300, fi.length * 26 + 90), margin: { t: 50, r: 20, b: 40, l: 140 }, yaxis: { automargin: true } })}
                config={{ displayModeBar: false, responsive: true }}
                style={{ width: '100%' }}
              />
            ) : <p className="text-sm text-gray-500">Importance des variables indisponible.</p>}
            <p className="text-xs text-gray-500 mt-2">{leaderboard.importance_method}.</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default Leaderboard;
