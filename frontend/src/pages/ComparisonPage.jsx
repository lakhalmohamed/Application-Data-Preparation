import React, { useState, useEffect, useMemo } from 'react';
import Plot from 'react-plotly.js';
import { useData } from '../context/DataContext';
import {
  ArrowLeftRight, Database, CheckCircle, ArrowRight, Plus, Minus, PenLine, Rows, Columns,
  Droplets, Copy, Gauge, HardDrive, History, Search,
} from 'lucide-react';
import { plotTheme } from '../utils/plotTheme';

const fmt = (v, digits = 4) => {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'number') return Number.isInteger(v) ? v.toLocaleString('fr-FR') : v.toLocaleString('fr-FR', { maximumFractionDigits: digits });
  return String(v);
};

// Delta badge: `good` tells whether an increase is an improvement.
const Delta = ({ before, after, good = 'down', suffix = '' }) => {
  if (before === null || before === undefined || after === null || after === undefined) return null;
  const d = Math.round((after - before) * 100) / 100;
  if (d === 0) return <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-gray-100 text-gray-500">=</span>;
  const improved = good === 'neutral' ? null : (good === 'up' ? d > 0 : d < 0);
  const cls = improved === null ? 'bg-indigo-50 text-indigo-700' : improved ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-600';
  return <span className={`text-xs font-mono font-semibold px-2 py-0.5 rounded-full ${cls}`}>{d > 0 ? '+' : ''}{fmt(d, 2)}{suffix}</span>;
};

const MetricCard = ({ icon: Icon, label, before, after, good, suffix = '' }) => (
  <div className="bg-card rounded-lg border border-gray-200 p-4">
    <div className="flex items-center justify-between mb-3">
      <span className="text-[11px] uppercase tracking-wider font-semibold text-gray-500">{label}</span>
      <Icon className="w-4 h-4 text-primary" />
    </div>
    <div className="flex items-baseline gap-2 flex-wrap">
      <span className="text-sm font-mono text-gray-400 line-through decoration-gray-300">{fmt(before, 2)}{suffix}</span>
      <ArrowRight className="w-3.5 h-3.5 text-gray-400 self-center" />
      <span className="text-2xl font-bold text-gray-900">{fmt(after, 2)}{suffix}</span>
    </div>
    <div className="mt-2"><Delta before={before} after={after} good={good} suffix={suffix} /></div>
  </div>
);

const StatusBadge = ({ status, changed }) => {
  if (status === 'ajoutée') return <span className="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full bg-green-50 text-green-700"><Plus className="w-3 h-3" />Ajoutée</span>;
  if (status === 'supprimée') return <span className="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full bg-red-50 text-red-600"><Minus className="w-3 h-3" />Supprimée</span>;
  if (changed) return <span className="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700"><PenLine className="w-3 h-3" />Modifiée</span>;
  return <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-gray-100 text-gray-500">Inchangée</span>;
};

const BeforeAfter = ({ a, b }) => (
  a === b ? <span className="font-mono text-gray-600">{fmt(b)}</span> : (
    <span className="font-mono whitespace-nowrap">
      <span className="text-gray-400">{fmt(a)}</span>
      <ArrowRight className="inline w-3 h-3 mx-1 text-gray-400" />
      <span className="text-gray-900 font-semibold">{fmt(b)}</span>
    </span>
  )
);

const ComparisonPage = () => {
  const { metadata, compareBeforeAfter, cleaningHistory } = useData();
  const [overview, setOverview] = useState(null);
  const [columnData, setColumnData] = useState(null);
  const [selectedColumn, setSelectedColumn] = useState('');
  const [filter, setFilter] = useState('');
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (metadata) loadOverview();
  }, [metadata, cleaningHistory]);

  useEffect(() => {
    if (metadata && selectedColumn) loadColumn(selectedColumn);
    else setColumnData(null);
  }, [selectedColumn, cleaningHistory]);

  const loadOverview = async () => {
    try {
      setLoading(true);
      setOverview(await compareBeforeAfter(null));
    } catch (err) {
      console.error('Failed to fetch comparison:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadColumn = async (col) => {
    try {
      setLoading(true);
      setColumnData(await compareBeforeAfter(col));
    } catch (err) {
      console.error('Failed to fetch column comparison:', err);
    } finally {
      setLoading(false);
    }
  };

  const columns = useMemo(() => {
    if (!overview?.columns) return [];
    const q = filter.toLowerCase();
    return overview.columns.filter((c) => (!onlyChanged || c.changed) && c.column.toLowerCase().includes(q));
  }, [overview, filter, onlyChanged]);

  if (!metadata) {
    return (
      <div className="p-8">
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-8 text-center">
          <Database className="w-12 h-12 mx-auto mb-4 text-yellow-600" />
          <h3 className="text-lg font-semibold text-yellow-800 mb-2">Aucune donnée disponible</h3>
          <p className="text-yellow-700">Importez un dataset pour voir la comparaison avant/après.</p>
        </div>
      </div>
    );
  }

  const pt = plotTheme();
  const o = overview?.original;
  const c = overview?.current;
  const ch = overview?.changes;

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Comparaison Avant/Après</h1>
        <p className="text-gray-600">Mesurez l'impact de chaque opération de nettoyage et de transformation sur vos données</p>
      </div>

      {overview && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-4 mb-6">
            <MetricCard icon={Rows} label="Lignes" before={o.rows} after={c.rows} good="neutral" />
            <MetricCard icon={Columns} label="Colonnes" before={o.cols} after={c.cols} good="neutral" />
            <MetricCard icon={Droplets} label="Manquantes" before={o.total_missing} after={c.total_missing} good="down" />
            <MetricCard icon={Copy} label="Doublons" before={o.duplicate_rows} after={c.duplicate_rows} good="down" />
            <MetricCard icon={Gauge} label="Complétude" before={o.completeness_pct} after={c.completeness_pct} good="up" suffix="%" />
            <MetricCard icon={HardDrive} label="Mémoire" before={o.memory_kb} after={c.memory_kb} good="neutral" suffix=" Ko" />
            <MetricCard icon={History} label="Opérations" before={0} after={overview.operations_applied} good="neutral" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
            <div className="bg-card rounded-lg border border-gray-200 p-6 lg:col-span-2">
              <h2 className="text-lg font-semibold mb-1 flex items-center gap-2"><Gauge className="w-5 h-5 text-primary" />Qualité globale</h2>
              <p className="text-sm text-gray-500 mb-4">Valeurs manquantes et doublons, avant et après traitement</p>
              <Plot
                data={[
                  { type: 'bar', name: 'Avant', x: ['Manquantes', 'Doublons', 'Colonnes num.', 'Colonnes cat.'], y: [o.total_missing, o.duplicate_rows, o.numeric_cols, o.categorical_cols], marker: { color: pt.neon ? 'rgba(148,163,184,0.55)' : '#cbd5e1' } },
                  { type: 'bar', name: 'Après', x: ['Manquantes', 'Doublons', 'Colonnes num.', 'Colonnes cat.'], y: [c.total_missing, c.duplicate_rows, c.numeric_cols, c.categorical_cols], marker: { color: pt.colors[0] } },
                ]}
                layout={pt.layout({ barmode: 'group', height: 300, margin: { t: 10, r: 10, b: 40, l: 50 }, legend: { orientation: 'h', y: 1.15 } })}
                config={{ displayModeBar: false, responsive: true }}
                style={{ width: '100%' }}
              />
            </div>
            <div className="bg-card rounded-lg border border-gray-200 p-6">
              <h2 className="text-lg font-semibold mb-4 flex items-center gap-2"><Columns className="w-5 h-5 text-primary" />Structure</h2>
              {[
                ['Colonnes ajoutées', ch.added_columns, 'bg-green-50 text-green-700'],
                ['Colonnes supprimées', ch.removed_columns, 'bg-red-50 text-red-600'],
                ['Colonnes modifiées', ch.modified_columns, 'bg-indigo-50 text-indigo-700'],
              ].map(([label, list, cls]) => (
                <div key={label} className="mb-4">
                  <p className="text-xs uppercase tracking-wider font-semibold text-gray-500 mb-2">{label} · {list.length}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {list.length ? list.map((col) => (
                      <button key={col} onClick={() => !ch.removed_columns.includes(col) && setSelectedColumn(col)} className={`text-xs font-mono px-2 py-0.5 rounded ${cls}`}>{col}</button>
                    )) : <span className="text-sm text-gray-400">Aucune</span>}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-card rounded-lg border border-gray-200 overflow-hidden mb-6">
            <div className="px-6 py-4 border-b border-gray-200 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-lg font-semibold flex items-center gap-2"><ArrowLeftRight className="w-5 h-5 text-primary" />Détail par colonne</h2>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-2 text-sm text-gray-600">
                  <input type="checkbox" checked={onlyChanged} onChange={(e) => setOnlyChanged(e.target.checked)} />
                  Modifiées uniquement
                </label>
                <div className="relative">
                  <Search className="w-4 h-4 absolute left-2.5 top-2.5 text-gray-400" />
                  <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filtrer…" className="pl-8 pr-3 py-2 text-sm border border-gray-300 rounded-lg" />
                </div>
              </div>
            </div>
            <div className="overflow-auto max-h-[28rem]">
              <table className="w-full text-sm">
                <thead className="sticky top-0 z-10 bg-gray-50 table-head">
                  <tr className="text-[11px] uppercase tracking-wider text-gray-500">
                    {['Colonne', 'Statut', 'Type', 'Manquantes', 'Distinctes', 'Moyenne', ''].map((h) => <th key={h} className="px-4 py-3 text-left font-semibold border-b border-gray-200">{h}</th>)}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {columns.map((col) => (
                    <tr key={col.column} className="hover:bg-gray-50">
                      <td className="px-4 py-2.5 font-medium text-gray-900">{col.column}</td>
                      <td className="px-4 py-2.5"><StatusBadge status={col.status} changed={col.changed} /></td>
                      <td className="px-4 py-2.5 text-xs"><BeforeAfter a={col.dtype_before} b={col.dtype_after} /></td>
                      <td className="px-4 py-2.5"><BeforeAfter a={col.missing_before} b={col.missing_after} /></td>
                      <td className="px-4 py-2.5"><BeforeAfter a={col.unique_before} b={col.unique_after} /></td>
                      <td className="px-4 py-2.5"><BeforeAfter a={col.mean_before} b={col.mean_after} /></td>
                      <td className="px-4 py-2.5 text-right">
                        {col.status !== 'supprimée' && (
                          <button onClick={() => setSelectedColumn(col.column)} className="text-xs font-semibold text-primary hover:underline">Détails</button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {!columns.length && <tr><td colSpan={7} className="px-4 py-6 text-center text-gray-400">Aucune colonne ne correspond.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <div className="bg-card rounded-lg border border-gray-200 p-6 mb-6">
        <div className="flex flex-wrap items-end gap-4 mb-2">
          <div className="flex-1 min-w-[220px]">
            <label className="block text-sm font-medium text-gray-700 mb-2">Analyse détaillée d'une colonne</label>
            <select value={selectedColumn} onChange={(e) => setSelectedColumn(e.target.value)} className="w-full px-4 py-2 border border-gray-300 rounded-lg">
              <option value="">Choisir une colonne…</option>
              {metadata.columns.map((col) => <option key={col} value={col}>{col}</option>)}
            </select>
          </div>
          {loading && <span className="text-sm text-gray-500 pb-2">Calcul…</span>}
        </div>

        {columnData && columnData.column === selectedColumn && (
          <ColumnDetail data={columnData} pt={pt} />
        )}
      </div>

      {overview?.operations_applied > 0 && (
        <div className="bg-card rounded-lg border border-gray-200 p-6">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2"><History className="w-5 h-5 text-primary" />Chronologie des opérations ({overview.operations_applied})</h2>
          <ol className="relative border-l-2 border-gray-200 ml-2 space-y-4">
            {overview.operations.map((op, idx) => (
              <li key={idx} className="ml-5">
                <span className="absolute -left-[9px] mt-1 w-4 h-4 rounded-full brand-gradient ring-4 ring-white" />
                <div className="flex flex-wrap items-baseline gap-2">
                  <span className="text-xs font-mono text-gray-400">#{idx + 1}</span>
                  <span className="font-semibold text-gray-900">{op.operation}</span>
                  <span className="text-xs font-mono px-1.5 py-0.5 rounded bg-gray-100 text-gray-600">{op.column}</span>
                  {op.strategy && <span className="text-xs text-gray-500">{op.strategy}</span>}
                  <span className="text-xs text-gray-400 ml-auto">{op.timestamp}</span>
                </div>
                <p className="text-sm text-gray-600 mt-1">{op.details}</p>
              </li>
            ))}
          </ol>
        </div>
      )}

      {overview && overview.operations_applied === 0 && (
        <div className="p-4 rounded-lg border border-gray-200 bg-gray-50 text-sm text-gray-600 flex items-center gap-2">
          <CheckCircle className="w-4 h-4 text-primary" />
          Aucune opération appliquée pour l'instant : lancez un nettoyage ou une transformation pour voir leur impact ici.
        </div>
      )}
    </div>
  );
};

const STAT_ROWS = [
  ['dtype', 'Type'], ['count', 'Valeurs renseignées', 'up'], ['missing_count', 'Manquantes', 'down'], ['missing_pct', 'Manquantes (%)', 'down'],
  ['unique_count', 'Distinctes', 'neutral'], ['mean', 'Moyenne', 'neutral'], ['std', 'Écart-type', 'neutral'], ['min', 'Minimum', 'neutral'],
  ['q1', 'Q1 (25 %)', 'neutral'], ['median', 'Médiane', 'neutral'], ['q3', 'Q3 (75 %)', 'neutral'], ['max', 'Maximum', 'neutral'],
  ['skewness', 'Asymétrie', 'neutral'], ['outliers_iqr', 'Aberrants (IQR)', 'down'],
];

const ColumnDetail = ({ data, pt }) => {
  const o = data.original || {};
  const c = data.current || {};
  const rows = STAT_ROWS.filter(([k]) => c[k] !== undefined || o[k] !== undefined);
  const before = pt.neon ? 'rgba(148,163,184,0.55)' : '#94a3b8';

  let chart = null;
  if (data.histogram) {
    const e = data.histogram.edges;
    const centers = e.slice(0, -1).map((v, i) => (v + e[i + 1]) / 2);
    chart = (
      <Plot
        data={[
          ...(data.histogram.before ? [{ type: 'bar', name: 'Avant', x: centers, y: data.histogram.before, marker: { color: before }, opacity: 0.75 }] : []),
          { type: 'bar', name: 'Après', x: centers, y: data.histogram.after, marker: { color: pt.colors[0] }, opacity: 0.75 },
        ]}
        layout={pt.layout({ title: `Distribution de ${data.column}`, barmode: 'overlay', bargap: 0.04, height: 340, legend: { orientation: 'h', y: 1.12 } })}
        config={{ displayModeBar: false, responsive: true }}
        style={{ width: '100%' }}
      />
    );
  } else if (c.top_values) {
    const labels = Array.from(new Set([...(o.top_values || []).map((t) => t.value), ...c.top_values.map((t) => t.value)])).slice(0, 10);
    const count = (list, v) => (list || []).find((t) => t.value === v)?.count || 0;
    chart = (
      <Plot
        data={[
          ...(o.top_values ? [{ type: 'bar', name: 'Avant', x: labels, y: labels.map((v) => count(o.top_values, v)), marker: { color: before } }] : []),
          { type: 'bar', name: 'Après', x: labels, y: labels.map((v) => count(c.top_values, v)), marker: { color: pt.colors[1] } },
        ]}
        layout={pt.layout({ title: `Modalités les plus fréquentes de ${data.column}`, barmode: 'group', height: 340, legend: { orientation: 'h', y: 1.12 } })}
        config={{ displayModeBar: false, responsive: true }}
        style={{ width: '100%' }}
      />
    );
  }

  return (
    <div className="mt-4 grid grid-cols-1 xl:grid-cols-5 gap-6">
      <div className="xl:col-span-2">
        {data.is_new && (
          <p className="mb-3 text-sm px-3 py-2 rounded-lg bg-green-50 text-green-700">Colonne créée pendant la préparation : aucune valeur « avant ».</p>
        )}
        <div className="grid grid-cols-3 gap-3 mb-4">
          {[
            ['Lignes retirées', data.changes.rows_changed],
            ['Valeurs modifiées', data.changes.values_modified],
            ['Manquantes', data.changes.missing_change],
          ].map(([label, value]) => (
            <div key={label} className="p-3 rounded-lg bg-gray-50 border border-gray-200">
              <p className="text-[11px] uppercase tracking-wider text-gray-500 font-semibold">{label}</p>
              <p className="text-xl font-bold font-mono text-gray-900">{value === null || value === undefined ? '—' : `${value > 0 && label === 'Manquantes' ? '+' : ''}${fmt(value)}`}</p>
            </div>
          ))}
        </div>
        <div className="overflow-hidden rounded-lg border border-gray-200">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 table-head">
              <tr className="text-[11px] uppercase tracking-wider text-gray-500">
                <th className="px-3 py-2 text-left">Statistique</th><th className="px-3 py-2 text-right">Avant</th><th className="px-3 py-2 text-right">Après</th><th className="px-3 py-2 text-right">Δ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {rows.map(([k, label, good]) => (
                <tr key={k}>
                  <td className="px-3 py-2 text-gray-600">{label}</td>
                  <td className="px-3 py-2 text-right font-mono text-gray-500">{fmt(o[k])}</td>
                  <td className="px-3 py-2 text-right font-mono text-gray-900 font-semibold">{fmt(c[k])}</td>
                  <td className="px-3 py-2 text-right">{typeof c[k] === 'number' && typeof o[k] === 'number' ? <Delta before={o[k]} after={c[k]} good={good} /> : null}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="xl:col-span-3">{chart || <p className="text-sm text-gray-400">Pas de graphique disponible pour cette colonne.</p>}</div>
    </div>
  );
};

export default ComparisonPage;
