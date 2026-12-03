import React, { useState, useEffect, useMemo, useCallback } from 'react';
import Plot from 'react-plotly.js';
import { useData } from '../context/DataContext';
import { plotTheme } from '../utils/plotTheme';
import {
  BarChart3, Grid, LayoutDashboard, ArrowLeftRight, Search, Hash, Type, Calendar, FileText, Rows, Columns,
  AlertTriangle, Lightbulb, Copy, Percent, Database, RefreshCw, Loader2, Shuffle, TrendingUp, CheckCircle2,
} from 'lucide-react';

const KIND = {
  numeric: { label: 'Numérique', short: 'NUM', icon: Hash, cls: 'kind-num' },
  categorical: { label: 'Catégorielle', short: 'CAT', icon: Type, cls: 'kind-cat' },
  datetime: { label: 'Date', short: 'DATE', icon: Calendar, cls: 'kind-date' },
  text: { label: 'Texte libre', short: 'TXT', icon: FileText, cls: 'kind-text' },
};
const WEEKDAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];

const fmt = (v, digits = 3) => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  if (typeof v === 'number') return v.toLocaleString('fr-FR', { maximumFractionDigits: digits, useGrouping: Math.abs(v) >= 10000 });
  return String(v);
};

const strength = (r) => {
  const a = Math.abs(r ?? 0);
  if (a >= 0.7) return ['Forte', 'lvl-high'];
  if (a >= 0.4) return ['Modérée', 'lvl-mid'];
  if (a >= 0.2) return ['Faible', 'lvl-low'];
  return ['Négligeable', 'lvl-none'];
};

const Seg = ({ options, value, onChange }) => (
  <div className="inline-flex flex-wrap gap-1 p-1 rounded-xl bg-gray-100 border border-gray-200">
    {options.map(([v, label, Icon]) => (
      <button key={v} type="button" onClick={() => onChange(v)}
        className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-1.5 ${value === v ? 'seg-active bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}>
        {Icon && <Icon className="w-4 h-4" />}{label}
      </button>
    ))}
  </div>
);

const KindBadge = ({ kind }) => {
  const k = KIND[kind] || KIND.categorical;
  return <span className={`kind-badge ${k.cls} text-[10px] font-mono font-bold px-1.5 py-0.5 rounded`}>{k.short}</span>;
};

const Card = ({ title, icon: Icon, right, children, className = '' }) => (
  <div className={`bg-card rounded-lg border border-gray-200 p-5 ${className}`}>
    {(title || right) && (
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-2">
          {Icon && <Icon className="w-5 h-5 text-primary" />}
          <h2 className="text-lg font-semibold text-gray-900">{title}</h2>
        </div>
        {right}
      </div>
    )}
    {children}
  </div>
);

const Mini = ({ label, value, hint }) => (
  <div className="mini-stat rounded-xl border border-gray-200 px-3 py-2.5">
    <div className="text-[10px] uppercase tracking-wider text-gray-500">{label}</div>
    <div className="font-mono text-base font-semibold text-gray-900 mt-0.5 truncate" title={String(value)}>{value}</div>
    {hint && <div className="text-[11px] text-gray-500 truncate">{hint}</div>}
  </div>
);

const Chart = ({ data, layout, height = 340, onClick }) => (
  <Plot data={data} layout={{ ...layout, height, autosize: true }} onClick={onClick} style={{ width: '100%', height }} useResizeHandler config={{ displaylogo: false, responsive: true }} />
);

const Empty = ({ children }) => <div className="h-64 grid place-items-center text-sm text-gray-500 text-center px-6">{children}</div>;
const Spinner = () => <Empty><Loader2 className="w-6 h-6 animate-spin text-primary" /></Empty>;

const EDAPage = () => {
  const {
    analysisResults, metadata, cleaningHistory, runAnalysis, loading,
    fetchEdaOverview, exploreColumn, fetchCorrelationMatrix, fetchBivariate,
  } = useData();

  const [tab, setTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [selected, setSelected] = useState('');
  const [search, setSearch] = useState('');
  const [explore, setExplore] = useState(null);
  const [view, setView] = useState('');
  const [method, setMethod] = useState('pearson');
  const [matrix, setMatrix] = useState(null);
  const [pair, setPair] = useState({ x: '', y: '' });
  const [bivar, setBivar] = useState(null);
  const [bivarError, setBivarError] = useState(null);

  const columns = useMemo(() => metadata?.columns || [], [metadata]);
  const version = `${columns.join('|')}#${metadata?.rows ?? metadata?.shape?.[0] ?? ''}#${cleaningHistory?.length ?? 0}`;

  const loadOverview = useCallback(() => {
    if (!metadata) return;
    fetchEdaOverview().then(setOverview).catch(() => setOverview(null));
  }, [metadata, fetchEdaOverview]);

  useEffect(() => { loadOverview(); setMatrix(null); }, [version]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!columns.length) return;
    if (!columns.includes(selected)) setSelected(columns[0]);
    if (!overview) return;
    const nums = overview ? columns.filter((c) => overview.kinds?.[c] === 'numeric') : [];
    setPair((p) => {
      const x = columns.includes(p.x) ? p.x : (nums[0] || columns[0]);
      const y = columns.includes(p.y) && p.y !== x ? p.y : (nums.find((c) => c !== x) || columns.find((c) => c !== x) || '');
      return x === p.x && y === p.y ? p : { x, y };
    });
  }, [columns, overview]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!selected || !metadata) return;
    let alive = true;
    setExplore(null);
    exploreColumn(selected).then((d) => {
      if (!alive) return;
      setExplore(d);
      setView(d.kind === 'numeric' ? 'hist' : d.kind === 'datetime' ? 'timeline' : 'bar');
    }).catch(() => alive && setExplore({ error: true }));
    return () => { alive = false; };
  }, [selected, version]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (tab !== 'corr' || !metadata) return;
    let alive = true;
    setMatrix(null);
    fetchCorrelationMatrix(method).then((d) => alive && setMatrix(d)).catch(() => alive && setMatrix({ x: [], message: 'Erreur de calcul' }));
    return () => { alive = false; };
  }, [tab, method, version]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (tab !== 'relations' || !pair.x || !pair.y) return;
    let alive = true;
    setBivar(null); setBivarError(null);
    if (pair.x === pair.y) { setBivarError('Choisissez deux colonnes différentes.'); return undefined; }
    fetchBivariate(pair.x, pair.y).then((d) => alive && setBivar(d))
      .catch((e) => alive && setBivarError(e?.response?.data?.detail || 'Erreur de calcul'));
    return () => { alive = false; };
  }, [tab, pair.x, pair.y, version]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!metadata) {
    return (
      <div className="p-8">
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-8 text-center">
          <BarChart3 className="w-12 h-12 mx-auto mb-4 text-yellow-600" />
          <h3 className="text-lg font-semibold text-yellow-800 mb-2">Aucun dataset chargé</h3>
          <p className="text-yellow-700">Chargez un dataset depuis la page Import pour explorer vos données.</p>
        </div>
      </div>
    );
  }

  const pt = plotTheme();
  const kinds = overview?.kinds || {};
  const kindCounts = overview?.kind_counts || {};
  const totalCells = (overview?.rows || 0) * (overview?.cols || 0);
  const missingPct = totalCells ? (overview.missing_cells / totalCells) * 100 : 0;
  const profile = analysisResults?.profiles?.[selected];
  const goVariable = (c) => { setSelected(c); setTab('variable'); };
  const goPair = (x, y) => { setPair({ x, y }); setTab('relations'); };

  /* ----------------------------- Overview ----------------------------- */
  const renderOverview = () => {
    if (!overview) return <Spinner />;
    const missingCols = overview.missing.filter((m) => m.missing > 0).sort((a, b) => b.pct - a.pct);
    const kindEntries = Object.entries(kindCounts);
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          <Card title="Types de variables" icon={Database} className="lg:col-span-2">
            <Chart height={280} data={[{
              type: 'pie', hole: 0.62, sort: false,
              labels: kindEntries.map(([k]) => KIND[k]?.label || k), values: kindEntries.map(([, v]) => v),
              marker: { colors: [pt.colors[0], pt.colors[1], pt.colors[2], pt.neon ? '#34d399' : '#10b981'], line: { color: pt.neon ? '#0b1020' : '#fff', width: 2 } },
              textinfo: 'value', hovertemplate: '%{label}<br>%{value} colonnes<extra></extra>',
            }]} layout={pt.layout({
              margin: { t: 10, r: 10, b: 10, l: 10 }, showlegend: true, legend: { orientation: 'h', y: -0.05 },
              annotations: [{ text: `<b>${overview.cols}</b><br>colonnes`, showarrow: false, font: { size: 15, color: pt.neon ? '#e6f1ff' : '#0f172a' } }],
            })} />
          </Card>
          <Card title="Valeurs manquantes par variable" icon={Percent} className="lg:col-span-3"
            right={<span className="text-xs font-mono text-gray-500">{fmt(overview.missing_cells)} cellules · {fmt(missingPct, 2)} %</span>}>
            {missingCols.length ? (
              <Chart height={280} data={[{
                type: 'bar', orientation: 'h',
                y: missingCols.map((m) => m.column).reverse(), x: missingCols.map((m) => m.pct).reverse(),
                text: missingCols.map((m) => `${m.pct}%`).reverse(), textposition: 'outside', cliponaxis: false,
                marker: { color: missingCols.map((m) => (m.pct > 25 ? (pt.neon ? '#f472b6' : '#e11d48') : m.pct > 5 ? (pt.neon ? '#fbbf24' : '#f59e0b') : pt.colors[0])).reverse() },
                customdata: missingCols.map((m) => m.missing).reverse(),
                hovertemplate: '%{y}<br>%{customdata} manquantes (%{x}%)<extra></extra>',
              }]} layout={pt.layout({ margin: { t: 10, r: 50, b: 40, l: 10 }, xaxis: { title: '% manquant', range: [0, Math.min(100, Math.max(...missingCols.map((m) => m.pct)) * 1.25)] }, yaxis: { automargin: true } })} />
            ) : (
              <Empty><span className="flex items-center gap-2"><CheckCircle2 className="w-5 h-5 text-green-500" />Aucune valeur manquante : le dataset est complet.</span></Empty>
            )}
          </Card>
        </div>

        {missingCols.length > 0 && (
          <Card title="Carte des valeurs manquantes" icon={Grid}
            right={<span className="text-xs text-gray-500">Échantillon de {overview.missing_matrix.z[0]?.length || 0} lignes · une case colorée = valeur manquante</span>}>
            <Chart height={Math.max(180, overview.cols * 26 + 70)} data={[{
              type: 'heatmap', z: overview.missing_matrix.z, y: overview.missing_matrix.columns,
              colorscale: [[0, pt.neon ? 'rgba(34,211,238,0.06)' : '#eef2ff'], [1, pt.neon ? '#f472b6' : '#c026d3']],
              showscale: false, xgap: 0, ygap: 2, hovertemplate: '%{y} · ligne %{x}<extra></extra>',
            }]} layout={pt.layout({ margin: { t: 10, r: 10, b: 30, l: 10 }, yaxis: { automargin: true, autorange: 'reversed' }, xaxis: { showticklabels: false, title: 'Lignes' } })} />
          </Card>
        )}

        <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
          <Card title="Résumé des variables numériques" icon={Hash} className="xl:col-span-3">
            {overview.numeric_summary.length ? (
              <div className="overflow-x-auto -mx-1">
                <table className="eda-table w-full text-sm">
                  <thead><tr>{['Variable', 'Moyenne', 'Médiane', 'Écart-type', 'Min', 'Max', 'Asymétrie', 'Aberrants'].map((h) => <th key={h}>{h}</th>)}</tr></thead>
                  <tbody>
                    {overview.numeric_summary.map((r) => {
                      const sk = Math.abs(r.skew || 0);
                      return (
                        <tr key={r.column} onClick={() => goVariable(r.column)} className="cursor-pointer">
                          <td className="font-semibold text-gray-900">{r.column}</td>
                          <td>{fmt(r.mean)}</td><td>{fmt(r.median)}</td><td>{fmt(r.std)}</td><td>{fmt(r.min)}</td><td>{fmt(r.max)}</td>
                          <td><span className={`lvl-pill ${sk >= 1 ? 'lvl-high' : sk >= 0.5 ? 'lvl-mid' : 'lvl-none'}`}>{fmt(r.skew, 2)}</span></td>
                          <td><span className={`lvl-pill ${r.outliers ? 'lvl-mid' : 'lvl-none'}`}>{r.outliers}</span></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : <Empty>Aucune variable numérique.</Empty>}
          </Card>
          <Card title="Corrélations les plus fortes" icon={TrendingUp} className="xl:col-span-2">
            {overview.top_pairs.length ? (
              <div className="space-y-2">
                {overview.top_pairs.slice(0, 8).map((p) => {
                  const [lbl, cls] = strength(p.r);
                  return (
                    <button key={`${p.a}-${p.b}`} type="button" onClick={() => goPair(p.a, p.b)} className="pair-row w-full text-left rounded-xl border border-gray-200 px-3 py-2 transition-all">
                      <div className="flex items-center justify-between gap-2 text-sm">
                        <span className="font-mono text-gray-800 truncate">{p.a} <span className="text-gray-400">↔</span> {p.b}</span>
                        <span className={`lvl-pill ${cls}`}>{lbl}</span>
                      </div>
                      <div className="flex items-center gap-2 mt-1.5">
                        <div className="meter flex-1 h-1.5 rounded-full overflow-hidden"><div className={`meter-fill h-full rounded-full ${p.r < 0 ? 'meter-neg' : ''}`} style={{ width: `${Math.abs(p.r) * 100}%` }} /></div>
                        <span className="font-mono text-xs text-gray-600 w-14 text-right">{p.r > 0 ? '+' : ''}{p.r.toFixed(3)}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            ) : <Empty>Au moins deux variables numériques sont nécessaires.</Empty>}
          </Card>
        </div>
      </div>
    );
  };

  /* ----------------------------- Variable ----------------------------- */
  const variableChart = () => {
    const e = explore;
    if (!e) return <Spinner />;
    if (e.error) return <Empty>Impossible de profiler cette variable.</Empty>;
    if (e.kind === 'numeric' && e.histogram) {
      if (view === 'box') {
        return <Chart data={[{
          type: 'box', name: e.column, orientation: 'h', boxpoints: false,
          q1: [e.box.q1], median: [e.box.median], q3: [e.box.q3], lowerfence: [e.box.lowerfence], upperfence: [e.box.upperfence], mean: [e.stats.mean],
          y: [e.column], marker: { color: pt.colors[0] }, line: { color: pt.colors[0] }, fillcolor: pt.neon ? 'rgba(34,211,238,0.15)' : 'rgba(99,102,241,0.15)',
        }, {
          type: 'scatter', mode: 'markers', x: e.box.outlier_values, y: e.box.outlier_values.map(() => e.column), name: 'Aberrants',
          marker: { color: pt.neon ? '#f472b6' : '#e11d48', size: 7, opacity: 0.7, symbol: 'circle-open' }, hovertemplate: '%{x}<extra>aberrant</extra>',
        }]} layout={pt.layout({ showlegend: false, margin: { t: 20, r: 20, b: 50, l: 20 }, yaxis: { showticklabels: false }, xaxis: { title: e.column } })} />;
      }
      const mids = e.histogram.edges.slice(0, -1).map((v, i) => (v + e.histogram.edges[i + 1]) / 2);
      if (view === 'ecdf') {
        const total = e.histogram.counts.reduce((a, b) => a + b, 0) || 1;
        let acc = 0;
        const y = e.histogram.counts.map((c) => { acc += c; return (acc / total) * 100; });
        return <Chart data={[{ type: 'scatter', mode: 'lines', x: e.histogram.edges.slice(1), y, line: { color: pt.colors[1], width: 3, shape: 'hv' }, fill: 'tozeroy', fillcolor: pt.neon ? 'rgba(167,139,250,0.12)' : 'rgba(139,92,246,0.1)', hovertemplate: '≤ %{x:.3f}<br>%{y:.1f}% des lignes<extra></extra>' }]}
          layout={pt.layout({ xaxis: { title: e.column }, yaxis: { title: '% cumulé', range: [0, 101] }, margin: { t: 20, r: 20, b: 50, l: 60 } })} />;
      }
      const discrete = e.discrete && view === 'hist';
      return <Chart data={[discrete ? {
        type: 'bar', x: e.discrete.map((d) => String(d.value)), y: e.discrete.map((d) => d.count), marker: { color: pt.colors[0] }, hovertemplate: '%{x}<br>%{y} lignes<extra></extra>',
      } : {
        type: 'bar', x: mids, y: e.histogram.counts, marker: { color: pt.colors[0], line: { width: 0 } }, hovertemplate: '%{x:.3f}<br>%{y} lignes<extra></extra>',
      }]} layout={pt.layout({
        bargap: discrete ? 0.25 : 0.04, margin: { t: 20, r: 20, b: 50, l: 60 },
        xaxis: discrete ? { type: 'category', title: e.column } : { title: e.column }, yaxis: { title: 'Effectif' },
        shapes: discrete ? [] : [
          { type: 'line', x0: e.stats.mean, x1: e.stats.mean, yref: 'paper', y0: 0, y1: 1, line: { color: pt.colors[2], width: 2, dash: 'dash' } },
          { type: 'line', x0: e.stats.median, x1: e.stats.median, yref: 'paper', y0: 0, y1: 1, line: { color: pt.neon ? '#34d399' : '#10b981', width: 2, dash: 'dot' } },
        ],
        annotations: discrete ? [] : [
          { x: e.stats.mean, yref: 'paper', y: 1.04, text: 'moyenne', showarrow: false, font: { size: 10, color: pt.colors[2] } },
          { x: e.stats.median, yref: 'paper', y: 0.9, xanchor: 'left', text: 'médiane', showarrow: false, font: { size: 10, color: pt.neon ? '#34d399' : '#10b981' } },
        ],
      })} />;
    }
    if (e.kind === 'datetime' && e.timeline) {
      if (view === 'weekday') {
        return <Chart data={[{ type: 'bar', x: WEEKDAYS, y: e.weekday, marker: { color: WEEKDAYS.map((_, i) => (i >= 5 ? pt.colors[2] : pt.colors[0])) }, hovertemplate: '%{x}<br>%{y} lignes<extra></extra>' }]}
          layout={pt.layout({ yaxis: { title: 'Effectif' }, margin: { t: 20, r: 20, b: 40, l: 60 } })} />;
      }
      return <Chart data={[{ type: 'scatter', mode: 'lines+markers', x: e.timeline.x, y: e.timeline.y, line: { color: pt.colors[0], width: 2.5, shape: 'spline' }, marker: { size: 4 }, fill: 'tozeroy', fillcolor: pt.neon ? 'rgba(34,211,238,0.1)' : 'rgba(99,102,241,0.08)', hovertemplate: '%{x}<br>%{y} lignes<extra></extra>' }]}
        layout={pt.layout({ yaxis: { title: `Lignes par ${({ D: 'jour', W: 'semaine', M: 'mois' })[e.timeline.freq]}` }, margin: { t: 20, r: 20, b: 50, l: 60 } })} />;
    }
    if (e.top_values?.length) {
      const tv = e.top_values;
      if (view === 'donut') {
        return <Chart data={[{ type: 'pie', hole: 0.55, labels: tv.map((t) => t.value), values: tv.map((t) => t.count), sort: false, textinfo: 'percent', marker: { colors: tv.map((t, i) => (t.other ? (pt.neon ? '#334155' : '#cbd5e1') : [pt.colors[0], pt.colors[1], pt.colors[2], '#34d399', '#fbbf24', '#60a5fa'][i % 6])) }, hovertemplate: '%{label}<br>%{value} lignes (%{percent})<extra></extra>' }]}
          layout={pt.layout({ margin: { t: 10, r: 10, b: 10, l: 10 }, legend: { font: { size: 11 } } })} />;
      }
      return <Chart height={Math.max(300, tv.length * 24 + 60)} data={[{
        type: 'bar', orientation: 'h', y: tv.map((t) => t.value).reverse(), x: tv.map((t) => t.count).reverse(),
        text: tv.map((t) => `${((t.count / (e.rows - e.missing || 1)) * 100).toFixed(1)}%`).reverse(), textposition: 'outside', cliponaxis: false,
        marker: { color: tv.map((t) => (t.other ? (pt.neon ? '#334155' : '#cbd5e1') : pt.colors[1])).reverse() }, hovertemplate: '%{y}<br>%{x} lignes<extra></extra>',
      }]} layout={pt.layout({ margin: { t: 10, r: 60, b: 40, l: 10 }, yaxis: { automargin: true }, xaxis: { title: 'Effectif' } })} />;
    }
    return <Empty>Aucune valeur exploitable.</Empty>;
  };

  const viewOptions = () => {
    if (!explore || explore.error) return [];
    if (explore.kind === 'numeric') return [['hist', 'Distribution', BarChart3], ['box', 'Boîte', Columns], ['ecdf', 'Cumulée', TrendingUp]];
    if (explore.kind === 'datetime') return [['timeline', 'Chronologie', TrendingUp], ['weekday', 'Jour de semaine', Calendar]];
    return [['bar', 'Barres', BarChart3], ['donut', 'Anneau', Database]];
  };

  const variableStats = () => {
    const e = explore;
    if (!e || e.error) return [];
    const base = [
      ['Renseignées', fmt(e.rows - e.missing), `${fmt(100 - e.missing_pct, 2)} %`],
      ['Manquantes', fmt(e.missing), `${fmt(e.missing_pct, 2)} %`],
      ['Distinctes', fmt(e.unique), e.rows ? `${fmt((e.unique / e.rows) * 100, 1)} % des lignes` : null],
    ];
    const s = e.stats || {};
    if (e.kind === 'numeric') {
      return [...base,
        ['Moyenne', fmt(s.mean), `σ = ${fmt(s.std)}`], ['Médiane', fmt(s.median), `P5–P95 : ${fmt(s.p05)} – ${fmt(s.p95)}`],
        ['Étendue', `${fmt(s.min)} → ${fmt(s.max)}`], ['Asymétrie', fmt(s.skew, 2), e.shape], ['Aplatissement', fmt(s.kurtosis, 2), s.kurtosis > 3 ? 'Queues épaisses' : 'Queues normales'],
        ['Aberrants (IQR)', fmt(e.box?.outliers), e.box ? `hors [${fmt(e.box.iqr_bounds[0], 2)} ; ${fmt(e.box.iqr_bounds[1], 2)}]` : null],
        ['Zéros / négatifs', `${fmt(s.zeros)} / ${fmt(s.negatives)}`], ['Coef. variation', s.cv == null ? '—' : `${fmt(s.cv * 100, 1)} %`], ['Mémoire', `${fmt(e.memory_kb, 1)} Ko`]];
    }
    if (e.kind === 'datetime') {
      return [...base, ['Première date', (s.min || '').slice(0, 10)], ['Dernière date', (s.max || '').slice(0, 10)], ['Période couverte', `${fmt(s.span_days)} jours`], ['Mémoire', `${fmt(e.memory_kb, 1)} Ko`]];
    }
    return [...base, ['Modalité dominante', s.mode ?? '—', s.mode_pct != null ? `${fmt(s.mode_pct, 1)} % des lignes` : null], ['Entropie', `${fmt(s.entropy, 2)} bits`, 'Diversité des modalités'],
      ['Longueur moyenne', `${fmt(s.avg_len, 1)} car.`, `max ${fmt(s.max_len)}`], ['Modalités uniques', fmt(s.singletons), 'vues une seule fois'], ['Mémoire', `${fmt(e.memory_kb, 1)} Ko`]];
  };

  const renderVariable = () => {
    const visible = columns.filter((c) => c.toLowerCase().includes(search.toLowerCase()));
    const missingOf = Object.fromEntries((overview?.missing || []).map((m) => [m.column, m.pct]));
    const k = KIND[explore?.kind] || null;
    return (
      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6">
        <div className="bg-card rounded-lg border border-gray-200 p-3 lg:sticky lg:top-20 self-start">
          <div className="relative mb-2">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={`Rechercher parmi ${columns.length} variables…`} className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg text-sm" />
          </div>
          <div className="max-h-[60vh] overflow-auto space-y-1 pr-1">
            {visible.map((c) => (
              <button key={c} type="button" onClick={() => setSelected(c)} className={`eda-col w-full text-left rounded-lg px-2.5 py-2 transition-all ${selected === c ? 'eda-col-active' : ''}`}>
                <div className="flex items-center gap-2">
                  <KindBadge kind={kinds[c]} />
                  <span className="text-sm font-medium text-gray-800 truncate flex-1">{c}</span>
                  {missingOf[c] > 0 && <span className="text-[10px] font-mono text-amber-600">{missingOf[c]}%</span>}
                </div>
                <div className="meter h-1 rounded-full overflow-hidden mt-1.5"><div className="meter-fill h-full rounded-full" style={{ width: `${100 - (missingOf[c] || 0)}%` }} /></div>
              </button>
            ))}
            {!visible.length && <p className="text-sm text-gray-500 p-3">Aucune variable.</p>}
          </div>
        </div>

        <div className="space-y-6 min-w-0">
          <div className="bg-card rounded-lg border border-gray-200 p-5">
            <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
              <div className="flex items-center gap-3 min-w-0">
                {k && <span className={`var-icon ${k.cls} grid place-items-center w-11 h-11 rounded-xl`}><k.icon className="w-5 h-5" /></span>}
                <div className="min-w-0">
                  <h2 className="text-2xl font-bold text-gray-900 font-display truncate">{selected}</h2>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500 mt-0.5">
                    {k && <span>{k.label}</span>}
                    {explore?.dtype && <span className="font-mono">· {explore.dtype}</span>}
                    {profile && <span>· détecté : <b className="text-gray-700">{profile.detected_type}</b> ({Math.round((profile.confidence_score || 0) * 100)} %)</span>}
                  </div>
                </div>
              </div>
              <Seg value={view} onChange={setView} options={viewOptions()} />
            </div>
            {variableChart()}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3">
            {variableStats().map(([label, value, hint]) => <Mini key={label} label={label} value={value} hint={hint} />)}
          </div>

          {(profile?.issues?.length > 0 || profile?.recommendations?.length > 0) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <Card title="Problèmes détectés" icon={AlertTriangle}>
                {profile.issues?.length ? profile.issues.map((it, i) => (
                  <div key={i} className="issue-card rounded-xl border px-3 py-2 mb-2">
                    <div className="flex items-center gap-2"><span className={`lvl-pill ${it.severity === 'Critique' || it.severity === 'Élevée' ? 'lvl-high' : it.severity === 'Moyenne' ? 'lvl-mid' : 'lvl-low'}`}>{it.severity}</span><span className="text-sm font-semibold text-gray-900">{it.issue}</span></div>
                    <p className="text-xs text-gray-600 mt-1">{it.details}</p>
                  </div>
                )) : <p className="text-sm text-gray-500">Aucun problème.</p>}
              </Card>
              <Card title="Recommandations" icon={Lightbulb}>
                {profile.recommendations?.length ? profile.recommendations.map((r, i) => (
                  <div key={i} className="reco-card rounded-xl border px-3 py-2 mb-2">
                    <div className="flex items-center justify-between gap-2"><span className="text-sm font-semibold text-gray-900">{r.action}</span>{r.priority && <span className="text-[10px] uppercase tracking-wider text-gray-500">{r.priority}</span>}</div>
                    <p className="text-xs text-gray-600 mt-1">{r.justification}</p>
                  </div>
                )) : <p className="text-sm text-gray-500">Rien à signaler.</p>}
              </Card>
            </div>
          )}
          {!analysisResults && <p className="text-xs text-gray-500">Lancez l'analyse (page Import ou Audit) pour voir aussi les problèmes et recommandations de chaque variable.</p>}
        </div>
      </div>
    );
  };

  /* ----------------------------- Relations ----------------------------- */
  const renderRelations = () => {
    const b = bivar;
    let chart = null;
    let measures = [];
    if (b?.mode === 'scatter') {
      chart = <Chart height={420} data={[
        { type: 'scattergl', mode: 'markers', x: b.points.x, y: b.points.y, name: 'Observations', marker: { color: pt.colors[0], size: 6, opacity: 0.55 }, hovertemplate: `${b.x}: %{x}<br>${b.y}: %{y}<extra></extra>` },
        ...(b.trend ? [{ type: 'scatter', mode: 'lines', x: b.trend.x, y: b.trend.y, name: 'Tendance', line: { color: pt.colors[2], width: 3 } }] : []),
      ]} layout={pt.layout({ xaxis: { title: b.x }, yaxis: { title: b.y }, legend: { orientation: 'h', y: 1.08 }, margin: { t: 40, r: 20, b: 50, l: 60 } })} />;
      const m = b.measures || {};
      measures = [['Pearson r', m.pearson, true], ['Spearman ρ', m.spearman, true], ['R²', m.r2, false]];
    } else if (b?.mode === 'line') {
      const s = b.series;
      chart = <Chart height={420} data={[
        { type: 'scatter', mode: 'lines', x: s.x, y: s.max, line: { width: 0 }, hoverinfo: 'skip', showlegend: false },
        { type: 'scatter', mode: 'lines', x: s.x, y: s.min, fill: 'tonexty', fillcolor: pt.neon ? 'rgba(168,85,247,0.15)' : 'rgba(99,102,241,0.12)', line: { width: 0 }, name: 'Min – max', hoverinfo: 'skip' },
        { type: 'scatter', mode: 'lines+markers', x: s.x, y: s.mean, name: `Moyenne par ${b.period}`, customdata: s.count, line: { color: pt.colors[0], width: 3, shape: 'spline' }, marker: { size: 6, color: pt.colors[2] }, hovertemplate: `%{x|%d/%m/%Y}<br>${b.numeric} moyen : %{y:.2f}<br>%{customdata} lignes<extra></extra>` },
      ]} layout={pt.layout({ xaxis: { title: b.date }, yaxis: { title: b.numeric }, legend: { orientation: 'h', y: 1.08 }, margin: { t: 40, r: 20, b: 50, l: 60 } })} />;
      measures = [['Tendance (Spearman ρ)', b.measures?.spearman, true]];
    } else if (b?.mode === 'box') {
      chart = <Chart height={420} data={b.groups.map((g, i) => ({
        type: 'box', name: `${g.name} (${g.n})`, y: g.values, boxmean: true, marker: { color: [pt.colors[0], pt.colors[1], pt.colors[2], '#34d399', '#fbbf24', '#60a5fa'][i % 6], size: 3 }, boxpoints: 'outliers',
      }))} layout={pt.layout({ showlegend: false, yaxis: { title: b.numeric }, xaxis: { title: b.category }, margin: { t: 20, r: 20, b: 60, l: 60 } })} />;
      measures = [['η² (rapport de corrélation)', b.measures?.eta2, false]];
    } else if (b?.mode === 'heatmap') {
      chart = <Chart height={Math.max(320, b.table.y.length * 34 + 120)} data={[{
        type: 'heatmap', x: b.table.x, y: b.table.y, z: b.table.z, colorscale: [[0, pt.neon ? 'rgba(34,211,238,0.05)' : '#eef2ff'], [0.5, pt.colors[1]], [1, pt.colors[2]]],
        texttemplate: '%{z}', hovertemplate: `${b.x}: %{y}<br>${b.y}: %{x}<br>%{z} lignes<extra></extra>`, xgap: 2, ygap: 2,
      }]} layout={pt.layout({ xaxis: { title: b.y, automargin: true }, yaxis: { title: b.x, automargin: true }, margin: { t: 20, r: 20, b: 60, l: 20 } })} />;
      measures = [['V de Cramér', b.measures?.cramers_v, false]];
    }
    const pickable = columns;
    return (
      <div className="space-y-6">
        <div className="bg-card rounded-lg border border-gray-200 p-5">
          <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] gap-3 items-end">
            {['x', 'y'].map((axis, i) => (
              <React.Fragment key={axis}>
                {i === 1 && (
                  <button type="button" onClick={() => setPair({ x: pair.y, y: pair.x })} title="Inverser" className="swap-btn hidden md:grid place-items-center w-10 h-10 rounded-xl border border-gray-200 mb-0.5"><Shuffle className="w-4 h-4" /></button>
                )}
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1.5">Variable {axis.toUpperCase()}</label>
                  <select value={pair[axis]} onChange={(e) => setPair({ ...pair, [axis]: e.target.value })} className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm">
                    {pickable.map((c) => <option key={c} value={c}>{c} · {KIND[kinds[c]]?.short || ''}</option>)}
                  </select>
                </div>
              </React.Fragment>
            ))}
          </div>
          <p className="text-xs text-gray-500 mt-3">Numérique × numérique : nuage de points et tendance · date × numérique : évolution dans le temps · numérique × catégorie : boîtes par groupe · catégorie × catégorie : table de contingence.</p>
        </div>
        <div className="grid grid-cols-1 xl:grid-cols-[1fr_260px] gap-6">
          <Card title={b ? `${b.x} × ${b.y}` : 'Relation'} icon={ArrowLeftRight} right={b && <span className="text-xs font-mono text-gray-500">{fmt(b.n)} lignes complètes</span>}>
            {bivarError ? <Empty>{bivarError}</Empty> : (b ? chart : <Spinner />)}
          </Card>
          <div className="space-y-3">
            {measures.map(([label, v, signed]) => {
              const [lbl, cls] = strength(signed ? v : Math.sqrt(Math.abs(v ?? 0)));
              return (
                <div key={label} className="mini-stat rounded-xl border border-gray-200 px-4 py-3">
                  <div className="text-[10px] uppercase tracking-wider text-gray-500">{label}</div>
                  <div className="font-mono text-2xl font-bold text-gray-900 mt-1">{v == null ? '—' : `${signed && v > 0 ? '+' : ''}${fmt(v, 3)}`}</div>
                  <span className={`lvl-pill ${cls} mt-1 inline-block`}>Liaison {lbl.toLowerCase()}</span>
                </div>
              );
            })}
            {b?.mode === 'scatter' && b.trend && (
              <div className="formula-pill font-mono text-xs rounded-xl px-3 py-2.5">
                <span className="formula-fx mr-1">ƒ</span>{b.y} ≈ {fmt(b.trend.slope, 4)} × {b.x} {b.trend.intercept >= 0 ? '+' : '−'} {fmt(Math.abs(b.trend.intercept), 3)}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  };

  /* ----------------------------- Correlations ----------------------------- */
  const renderCorrelations = () => (
    <Card title="Matrice de corrélation" icon={Grid}
      right={<Seg value={method} onChange={setMethod} options={[['pearson', 'Pearson'], ['spearman', 'Spearman'], ['kendall', 'Kendall']]} />}>
      <p className="text-xs text-gray-500 mb-3 -mt-2">
        {method === 'pearson' ? 'Liaison linéaire entre variables.' : method === 'spearman' ? 'Liaison monotone, basée sur les rangs (robuste aux aberrants).' : 'Concordance des rangs, adaptée aux petits échantillons.'} Cliquez sur une case pour ouvrir la relation.
      </p>
      {!matrix ? <Spinner /> : matrix.x?.length ? (
        <Chart height={Math.min(760, Math.max(380, matrix.x.length * 48 + 140))} data={[{
          type: 'heatmap', z: matrix.z, x: matrix.x, y: matrix.x, zmin: -1, zmax: 1, colorscale: pt.heatmapScale, xgap: 2, ygap: 2,
          texttemplate: matrix.x.length <= 15 ? '%{z:.2f}' : '', hovertemplate: '%{y} ↔ %{x}<br>r = %{z:.3f}<extra></extra>',
          colorbar: { thickness: 12, outlinewidth: 0, tickfont: { size: 10 } },
        }]} layout={pt.layout({ xaxis: { automargin: true, tickangle: -35 }, yaxis: { automargin: true, autorange: 'reversed' }, margin: { t: 10, r: 10, b: 20, l: 20 } })}
        onClick={(ev) => { const pnt = ev?.points?.[0]; if (pnt && pnt.x !== pnt.y) goPair(pnt.y, pnt.x); }}
        />
      ) : <Empty>{matrix.message}</Empty>}
      {matrix?.x?.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-3">
          {matrix.x.flatMap((a, i) => matrix.x.slice(i + 1).map((b, j) => ({ a, b, r: matrix.z[i][i + 1 + j] })))
            .filter((p) => p.r != null).sort((p, q) => Math.abs(q.r) - Math.abs(p.r)).slice(0, 6)
            .map((p) => (
              <button key={`${p.a}-${p.b}`} type="button" onClick={() => goPair(p.a, p.b)} className="chip-toggle px-3 py-1.5 rounded-full text-xs font-mono border transition-all">
                {p.a} ↔ {p.b} <b className="ml-1">{p.r > 0 ? '+' : ''}{p.r.toFixed(2)}</b>
              </button>
            ))}
        </div>
      )}
    </Card>
  );

  const tiles = [
    ['Lignes', fmt(overview?.rows ?? metadata.rows), Rows, ''],
    ['Colonnes', fmt(overview?.cols ?? columns.length), Columns, ''],
    ['Numériques', fmt(kindCounts.numeric || 0), Hash, 'stat-num'],
    ['Catégorielles', fmt((kindCounts.categorical || 0) + (kindCounts.text || 0)), Type, 'stat-text'],
    ['Dates', fmt(kindCounts.datetime || 0), Calendar, 'stat-date'],
    ['Manquant', `${fmt(missingPct, 1)} %`, Percent, missingPct > 5 ? 'stat-warn' : 'stat-new'],
    ['Doublons', fmt(overview?.duplicates ?? 0), Copy, overview?.duplicates ? 'stat-warn' : 'stat-new'],
  ];

  return (
    <div className="p-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Analyse Exploratoire</h1>
          <p className="text-gray-600">Vue d'ensemble, profil de chaque variable, relations croisées et corrélations — calculés sur les données actuelles.</p>
        </div>
        <div className="flex items-center gap-2">
          {!analysisResults && (
            <button type="button" onClick={runAnalysis} disabled={loading} className="px-4 py-2 bg-primary text-white rounded-lg text-sm font-semibold flex items-center gap-2 disabled:opacity-50">
              <BarChart3 className="w-4 h-4" />Lancer l'analyse qualité
            </button>
          )}
          <button type="button" onClick={() => { loadOverview(); if (selected) exploreColumn(selected).then(setExplore).catch(() => {}); }} className="px-3 py-2 rounded-lg border border-gray-300 text-sm text-gray-700 flex items-center gap-2 hover:bg-gray-50">
            <RefreshCw className="w-4 h-4" />Actualiser
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3 mb-6">
        {tiles.map(([label, value, Icon, cls]) => (
          <div key={label} className={`stat-tile ${cls} bg-card rounded-lg border border-gray-200 px-4 py-3 flex items-center gap-3`}>
            <span className="stat-icon grid place-items-center w-9 h-9 rounded-xl"><Icon className="w-4 h-4" /></span>
            <div className="min-w-0">
              <div className="text-xl font-bold text-gray-900 font-display leading-none truncate">{value}</div>
              <div className="text-[11px] uppercase tracking-wider text-gray-500 mt-1">{label}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="mb-6">
        <Seg value={tab} onChange={setTab} options={[
          ['overview', "Vue d'ensemble", LayoutDashboard], ['variable', 'Variable', BarChart3], ['relations', 'Relations', ArrowLeftRight], ['corr', 'Corrélations', Grid],
        ]} />
      </div>

      {tab === 'overview' && renderOverview()}
      {tab === 'variable' && renderVariable()}
      {tab === 'relations' && renderRelations()}
      {tab === 'corr' && renderCorrelations()}
    </div>
  );
};

export default EDAPage;
