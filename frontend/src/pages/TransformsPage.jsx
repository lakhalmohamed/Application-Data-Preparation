import React, { useState, useEffect, useMemo } from 'react';
import Plot from 'react-plotly.js';
import { useData } from '../context/DataContext';
import {
  Settings, Calendar, Calculator, FileText, Sparkles, Layers, Timer, Sigma, Wand2, Eye, Loader2,
  AlertTriangle, ArrowRight, Undo, GitBranch, Search, Columns, Plus,
} from 'lucide-react';
import { plotTheme } from '../utils/plotTheme';

const DATE_KEYWORDS = ['date', 'time', 'timestamp', 'annee', 'year', 'mois', 'month', 'jour', 'day', 'created', 'updated', 'birth', 'naissance', 'dt', 'debut', 'fin', 'period'];

const RECIPES = [
  { id: 'datetime', title: 'Décomposition temporelle', desc: 'Année, mois, jour, trimestre, week-end, ancienneté…', icon: Calendar, accepts: 'date' },
  { id: 'date_diff', title: 'Durée entre deux dates', desc: 'Délai en jours, heures ou minutes', icon: Timer, accepts: 'date' },
  { id: 'interaction', title: 'Interaction numérique', desc: 'Produit, ratio, somme ou différence de deux variables', icon: Calculator, accepts: 'num' },
  { id: 'math', title: 'Transformation mathématique', desc: 'log, racine, carré, z-score, min-max, rang', icon: Sigma, accepts: 'num' },
  { id: 'binning', title: 'Discrétisation', desc: 'Découper une variable continue en tranches', icon: Layers, accepts: 'num' },
  { id: 'text', title: 'Features textuelles', desc: 'Longueur, nombre de mots, TF-IDF ou sac de mots', icon: FileText, accepts: 'text' },
];

const DATE_PARTS = [
  ['extract_year', 'Année'], ['extract_month', 'Mois'], ['extract_day', 'Jour'], ['extract_dayofweek', 'Jour semaine'],
  ['extract_is_weekend', 'Week-end'], ['extract_quarter', 'Trimestre'], ['extract_hour', 'Heure'],
];

const OPERATIONS = [
  ['multiply', '×', 'Produit', 'prod'], ['ratio', '÷', 'Ratio', 'ratio'], ['sum', '+', 'Somme', 'sum'], ['diff', '−', 'Différence', 'diff'],
];

const MATH = [
  ['log1p', 'log(1 + x)', 'Réduit une asymétrie à droite'], ['sqrt', '√x', 'Asymétrie modérée'], ['square', 'x²', 'Accentue les grandes valeurs'],
  ['zscore', '(x − μ) / σ', 'Centre et réduit'], ['minmax', '(x − min) / étendue', 'Ramène entre 0 et 1'], ['rank', 'rang %', 'Robuste aux extrêmes'],
];

const fmt = (v) => {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'number') return v.toLocaleString('fr-FR', { maximumFractionDigits: 3, useGrouping: Math.abs(v) >= 10000 });
  return String(v);
};

const Seg = ({ options, value, onChange }) => (
  <div className="inline-flex flex-wrap gap-1 p-1 rounded-xl bg-gray-100 border border-gray-200">
    {options.map(([v, label]) => (
      <button key={v} type="button" onClick={() => onChange(v)}
        className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${value === v ? 'seg-active bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}>
        {label}
      </button>
    ))}
  </div>
);

const Field = ({ label, hint, children }) => (
  <div>
    <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1.5">{label}</label>
    {children}
    {hint && <p className="text-xs text-gray-500 mt-1">{hint}</p>}
  </div>
);

const ColumnSelect = ({ value, onChange, columns }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)} className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm">
    {columns.map((c) => <option key={c} value={c}>{c}</option>)}
  </select>
);

const TransformsPage = () => {
  const {
    metadata, analysisResults, loading, cleaningHistory,
    applyTransform, previewTransform, fetchFeaturesLog, undoLastOperation,
  } = useData();

  const [recipe, setRecipe] = useState('datetime');
  const [showAllCols, setShowAllCols] = useState(false);
  const [dateCol, setDateCol] = useState('');
  const [dateParts, setDateParts] = useState({ extract_year: true, extract_month: true, extract_day: true, extract_dayofweek: true, extract_is_weekend: true, extract_quarter: true, extract_hour: false });
  const [referenceDate, setReferenceDate] = useState('');
  const [startCol, setStartCol] = useState('');
  const [endCol, setEndCol] = useState('');
  const [unit, setUnit] = useState('days');
  const [colA, setColA] = useState('');
  const [colB, setColB] = useState('');
  const [operation, setOperation] = useState('multiply');
  const [mathCol, setMathCol] = useState('');
  const [mathMethod, setMathMethod] = useState('log1p');
  const [binCol, setBinCol] = useState('');
  const [nBins, setNBins] = useState(5);
  const [binStrategy, setBinStrategy] = useState('quantile');
  const [textCol, setTextCol] = useState('');
  const [charLen, setCharLen] = useState(true);
  const [wordCount, setWordCount] = useState(true);
  const [vectorize, setVectorize] = useState('');
  const [maxFeatures, setMaxFeatures] = useState(20);
  const [outputName, setOutputName] = useState('');

  const [preview, setPreview] = useState(null);
  const [previewError, setPreviewError] = useState(null);
  const [previewing, setPreviewing] = useState(false);
  const [profileIdx, setProfileIdx] = useState(0);
  const [featuresLog, setFeaturesLog] = useState([]);
  const [colSearch, setColSearch] = useState('');

  const columns = metadata?.columns || [];

  const { dateColumns, numericColumns, textColumns } = useMemo(() => {
    const profiles = analysisResults?.profiles || {};
    const isNumericDtype = (col) => /int|float/.test((metadata?.dtypes?.[col] || '').toLowerCase());
    const dt = columns.filter((col) => {
      if (isNumericDtype(col)) return false;
      const prof = profiles[col];
      if (prof) {
        const t = `${prof.detected_type || ''} ${prof.pandas_dtype || ''}`.toLowerCase();
        if (t.includes('temporel') || t.includes('date') || t.includes('time')) return true;
      }
      return DATE_KEYWORDS.some((kw) => col.toLowerCase().includes(kw));
    });
    const num = columns.filter((col) => {
      if (dt.includes(col)) return false;
      if (isNumericDtype(col)) return true;
      const prof = profiles[col];
      if (prof) {
        const t = `${prof.detected_type || ''} ${prof.pandas_dtype || ''}`.toLowerCase();
        if (t.includes('numérique') || t.includes('numerique') || t.includes('int') || t.includes('float')) return true;
      }
      return isNumericDtype(col);
    });
    const txt = columns.filter((col) => !dt.includes(col) && !num.includes(col));
    return { dateColumns: dt, numericColumns: num, textColumns: txt };
  }, [columns, analysisResults, metadata]);

  const pick = (list) => (showAllCols || list.length === 0 ? columns : list);
  const dateOptions = pick(dateColumns);
  const numOptions = pick(numericColumns);
  const textOptions = pick(textColumns);

  // Keep every selection pointing to an existing, compatible column.
  useEffect(() => {
    const keep = (value, setter, list, fallback = 0) => {
      if (!list.length) return;
      if (!list.includes(value)) setter(list[Math.min(fallback, list.length - 1)]);
    };
    keep(dateCol, setDateCol, dateOptions);
    keep(startCol, setStartCol, dateOptions);
    keep(endCol, setEndCol, dateOptions, 1);
    keep(colA, setColA, numOptions);
    keep(colB, setColB, numOptions, 1);
    keep(mathCol, setMathCol, numOptions);
    keep(binCol, setBinCol, numOptions);
    keep(textCol, setTextCol, textOptions);
  }, [dateOptions, numOptions, textOptions]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { setOutputName(''); setProfileIdx(0); }, [recipe]);

  useEffect(() => {
    if (!metadata) return;
    fetchFeaturesLog().then(setFeaturesLog).catch(() => setFeaturesLog([]));
  }, [metadata, cleaningHistory, fetchFeaturesLog]);

  const request = useMemo(() => {
    const out = outputName.trim() || null;
    switch (recipe) {
      case 'datetime':
        return { valid: !!dateCol && (Object.values(dateParts).some(Boolean) || !!referenceDate), params: { column: dateCol, ...dateParts, reference_date: referenceDate || null } };
      case 'date_diff':
        return { valid: !!startCol && !!endCol && startCol !== endCol, params: { start_col: startCol, end_col: endCol, unit, output_name: out } };
      case 'interaction':
        return { valid: !!colA && !!colB, params: { col_a: colA, col_b: colB, operation, output_name: out } };
      case 'math':
        return { valid: !!mathCol, params: { column: mathCol, method: mathMethod, output_name: out } };
      case 'binning':
        return { valid: !!binCol, params: { column: binCol, n_bins: Number(nBins), strategy: binStrategy, output_name: out } };
      case 'text':
        return { valid: !!textCol && (charLen || wordCount || !!vectorize), params: { column: textCol, extract_char_length: charLen, extract_word_count: wordCount, vectorize_method: vectorize || null, max_features: Number(maxFeatures) } };
      default:
        return { valid: false, params: {} };
    }
  }, [recipe, dateCol, dateParts, referenceDate, startCol, endCol, unit, colA, colB, operation, mathCol, mathMethod, binCol, nBins, binStrategy, textCol, charLen, wordCount, vectorize, maxFeatures, outputName]);

  const requestKey = JSON.stringify([recipe, request, columns.length]);

  useEffect(() => {
    if (!metadata || !request.valid) { setPreview(null); setPreviewError(null); return undefined; }
    let cancelled = false;
    setPreviewing(true);
    const timer = setTimeout(async () => {
      try {
        const data = await previewTransform(recipe, request.params);
        if (!cancelled) { setPreview(data); setPreviewError(null); setProfileIdx(0); }
      } catch (err) {
        if (!cancelled) { setPreview(null); setPreviewError(err?.response?.data?.detail || 'Aperçu indisponible'); }
      } finally {
        if (!cancelled) setPreviewing(false);
      }
    }, 400);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [requestKey]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!metadata) {
    return (
      <div className="p-8">
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-8 text-center">
          <Settings className="w-12 h-12 mx-auto mb-4 text-yellow-600" />
          <h3 className="text-lg font-semibold text-yellow-800 mb-2">Aucun dataset chargé</h3>
          <p className="text-yellow-700">Chargez un dataset depuis la page Import pour accéder aux transformations.</p>
        </div>
      </div>
    );
  }

  const handleApply = async () => {
    if (!request.valid) return;
    try {
      await applyTransform(recipe, request.params);
      setOutputName('');
    } catch (err) { /* notified */ }
  };

  const active = RECIPES.find((r) => r.id === recipe);
  const compatCount = { date: dateColumns.length, num: numericColumns.length, text: textColumns.length };
  const firstNew = preview?.new_columns?.[0];

  const formula = (() => {
    switch (recipe) {
      case 'datetime': return `${dateCol} → ${Object.entries(dateParts).filter(([, v]) => v).length + (referenceDate ? 1 : 0)} variables temporelles`;
      case 'date_diff': return `${firstNew || 'durée'} = ${endCol} − ${startCol}  (${unit === 'days' ? 'jours' : unit === 'hours' ? 'heures' : 'minutes'})`;
      case 'interaction': return `${firstNew || 'nouvelle'} = ${colA} ${OPERATIONS.find((o) => o[0] === operation)?.[1]} ${colB}`;
      case 'math': return `${firstNew || 'nouvelle'} = ${(MATH.find((m) => m[0] === mathMethod)?.[1] || '').replace(/x/g, mathCol)}`;
      case 'binning': return `${firstNew || 'nouvelle'} = tranches(${binCol}, ${nBins}, ${binStrategy === 'quantile' ? 'quantiles' : 'uniforme'})`;
      case 'text': return `${textCol} → ${[charLen && 'longueur', wordCount && 'mots', vectorize && `${vectorize.toUpperCase()} (${maxFeatures})`].filter(Boolean).join(' + ') || '—'}`;
      default: return '';
    }
  })();

  const liveLog = featuresLog
    .map((f, i) => ({ ...f, i, alive: (f.created_columns || []).filter((c) => columns.includes(c)) }))
    .filter((f) => f.alive.length > 0)
    .reverse();
  const createdSet = new Set(liveLog.flatMap((f) => f.alive));

  const colKind = (c) => (createdSet.has(c) ? 'new' : dateColumns.includes(c) ? 'date' : numericColumns.includes(c) ? 'num' : 'text');
  const visibleCols = columns.filter((c) => c.toLowerCase().includes(colSearch.toLowerCase()));

  const pt = plotTheme();
  const profile = preview?.profiles?.[profileIdx];
  const chart = profile && (profile.discrete ? {
    data: [{
      type: 'bar',
      x: profile.discrete.map((d) => String(d.value)),
      y: profile.discrete.map((d) => d.count),
      marker: { color: pt.colors[0] },
      hovertemplate: '%{x}<br>%{y} lignes<extra></extra>',
    }],
    categorical: true,
  } : profile.kind === 'numeric' && profile.histogram ? {
    data: [{
      type: 'bar',
      x: profile.histogram.edges.slice(0, -1).map((e, i) => (e + profile.histogram.edges[i + 1]) / 2),
      y: profile.histogram.counts,
      marker: { color: pt.colors[0], line: { width: 0 } },
      hovertemplate: '%{x:.3f}<br>%{y} lignes<extra></extra>',
    }],
  } : profile.top_values ? {
    data: [{
      type: 'bar', orientation: 'h',
      y: profile.top_values.map((t) => t.value).reverse(),
      x: profile.top_values.map((t) => t.count).reverse(),
      marker: { color: pt.colors[1] },
      hovertemplate: '%{y}<br>%{x} lignes<extra></extra>',
    }],
  } : null);

  const autoName = (() => {
    if (recipe === 'interaction') return `${OPERATIONS.find((o) => o[0] === operation)?.[3]}_${colA}_${colB}`;
    if (recipe === 'math') return `${mathCol}_${mathMethod}`;
    if (recipe === 'binning') return `${binCol}_bin_${binStrategy}`;
    if (recipe === 'date_diff') return `duration_${startCol}_${endCol}_${unit}`;
    return '';
  })();

  return (
    <div className="p-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Transformations & Feature Engineering</h1>
          <p className="text-gray-600">Choisissez une recette, réglez-la et vérifiez l'aperçu en direct avant de l'appliquer.</p>
        </div>
        <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer select-none">
          <input type="checkbox" checked={showAllCols} onChange={(e) => setShowAllCols(e.target.checked)} className="rounded text-primary focus:ring-primary" />
          Proposer toutes les colonnes
        </label>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
        {[
          ['Colonnes', columns.length, Columns, ''],
          ['Features créées', createdSet.size, Sparkles, 'stat-new'],
          ['Dates', dateColumns.length, Calendar, 'stat-date'],
          ['Numériques', numericColumns.length, Calculator, 'stat-num'],
          ['Texte / catégories', textColumns.length, FileText, 'stat-text'],
        ].map(([label, value, Icon, cls]) => (
          <div key={label} className={`stat-tile ${cls} bg-card rounded-lg border border-gray-200 px-4 py-3 flex items-center gap-3`}>
            <span className="stat-icon grid place-items-center w-9 h-9 rounded-xl"><Icon className="w-4 h-4" /></span>
            <div>
              <div className="text-2xl font-bold text-gray-900 font-display leading-none">{value}</div>
              <div className="text-[11px] uppercase tracking-wider text-gray-500 mt-1">{label}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
            {RECIPES.map((r) => {
              const Icon = r.icon;
              const n = compatCount[r.accepts];
              return (
                <button key={r.id} type="button" onClick={() => setRecipe(r.id)}
                  className={`recipe-card text-left rounded-2xl border p-4 transition-all ${recipe === r.id ? 'recipe-active' : ''}`}>
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <span className="recipe-icon grid place-items-center w-10 h-10 rounded-xl"><Icon className="w-5 h-5" /></span>
                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full ${n ? 'compat-ok' : 'compat-none'}`}>{n} compatible{n > 1 ? 's' : ''}</span>
                  </div>
                  <div className="font-semibold text-gray-900 font-display">{r.title}</div>
                  <div className="text-xs text-gray-500 mt-1 leading-relaxed">{r.desc}</div>
                </button>
              );
            })}
          </div>

          <div className="bg-card rounded-lg border border-gray-200 p-6">
            <div className="flex flex-wrap items-center gap-3 mb-5">
              <Wand2 className="w-5 h-5 text-primary" />
              <h2 className="text-xl font-semibold text-gray-900">{active.title}</h2>
            </div>
            <div className="formula-pill font-mono text-sm rounded-xl px-4 py-3 mb-6 overflow-x-auto whitespace-nowrap">
              <span className="formula-fx mr-2">ƒ</span>{formula}
            </div>

            <div className="space-y-5">
              {recipe === 'datetime' && (
                <>
                  <Field label="Colonne de date" hint={dateColumns.length ? `Détectées : ${dateColumns.join(', ')}` : 'Aucune date détectée : toutes les colonnes sont proposées.'}>
                    <ColumnSelect value={dateCol} onChange={setDateCol} columns={dateOptions} />
                  </Field>
                  <Field label="Variables à dériver">
                    <div className="flex flex-wrap gap-2">
                      {DATE_PARTS.map(([k, label]) => (
                        <button key={k} type="button" onClick={() => setDateParts({ ...dateParts, [k]: !dateParts[k] })}
                          className={`chip-toggle px-3 py-1.5 rounded-full text-sm font-medium border transition-all ${dateParts[k] ? 'chip-on' : ''}`}>
                          {dateParts[k] ? '✓ ' : '+ '}{label}
                        </button>
                      ))}
                    </div>
                  </Field>
                  <Field label="Date de référence (optionnel)" hint="Ajoute l'ancienneté en jours par rapport à cette date.">
                    <input type="date" value={referenceDate} onChange={(e) => setReferenceDate(e.target.value)} className="w-full sm:w-64 px-3 py-2 border border-gray-300 rounded-lg text-sm" />
                  </Field>
                </>
              )}

              {recipe === 'date_diff' && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto_1fr] gap-3 items-end">
                    <Field label="Date de début"><ColumnSelect value={startCol} onChange={setStartCol} columns={dateOptions} /></Field>
                    <ArrowRight className="hidden sm:block w-5 h-5 text-gray-400 mb-2.5" />
                    <Field label="Date de fin"><ColumnSelect value={endCol} onChange={setEndCol} columns={dateOptions} /></Field>
                  </div>
                  {startCol === endCol && <p className="text-xs text-amber-700">Choisissez deux colonnes différentes.</p>}
                  <Field label="Unité"><Seg value={unit} onChange={setUnit} options={[['days', 'Jours'], ['hours', 'Heures'], ['minutes', 'Minutes']]} /></Field>
                </>
              )}

              {recipe === 'interaction' && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto_1fr] gap-3 items-end">
                    <Field label="Variable A"><ColumnSelect value={colA} onChange={setColA} columns={numOptions} /></Field>
                    <span className="op-badge hidden sm:grid place-items-center w-10 h-10 rounded-xl text-lg font-bold mb-0.5">{OPERATIONS.find((o) => o[0] === operation)?.[1]}</span>
                    <Field label="Variable B"><ColumnSelect value={colB} onChange={setColB} columns={numOptions} /></Field>
                  </div>
                  <Field label="Opération" hint={operation === 'ratio' ? 'Les divisions par zéro deviennent des valeurs manquantes.' : null}>
                    <Seg value={operation} onChange={setOperation} options={OPERATIONS.map(([v, sym, label]) => [v, `${sym}  ${label}`])} />
                  </Field>
                </>
              )}

              {recipe === 'math' && (
                <>
                  <Field label="Colonne numérique"><ColumnSelect value={mathCol} onChange={setMathCol} columns={numOptions} /></Field>
                  <Field label="Transformation">
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                      {MATH.map(([v, f, d]) => (
                        <button key={v} type="button" onClick={() => setMathMethod(v)}
                          className={`chip-toggle text-left rounded-xl border px-3 py-2.5 transition-all ${mathMethod === v ? 'chip-on' : ''}`}>
                          <div className="font-mono text-sm font-semibold">{f}</div>
                          <div className="text-[11px] opacity-75 mt-0.5">{d}</div>
                        </button>
                      ))}
                    </div>
                  </Field>
                </>
              )}

              {recipe === 'binning' && (
                <>
                  <Field label="Colonne numérique"><ColumnSelect value={binCol} onChange={setBinCol} columns={numOptions} /></Field>
                  <Field label={`Nombre de tranches : ${nBins}`}>
                    <input type="range" min="2" max="20" value={nBins} onChange={(e) => setNBins(Number(e.target.value))} className="w-full accent-indigo-600" />
                  </Field>
                  <Field label="Méthode" hint={binStrategy === 'quantile' ? 'Chaque tranche contient à peu près le même nombre de lignes.' : 'Chaque tranche a la même largeur.'}>
                    <Seg value={binStrategy} onChange={setBinStrategy} options={[['quantile', 'Quantiles'], ['uniform', 'Uniforme']]} />
                  </Field>
                </>
              )}

              {recipe === 'text' && (
                <>
                  <Field label="Colonne textuelle"><ColumnSelect value={textCol} onChange={setTextCol} columns={textOptions} /></Field>
                  <Field label="Indicateurs">
                    <div className="flex flex-wrap gap-2">
                      {[['Longueur (caractères)', charLen, setCharLen], ['Nombre de mots', wordCount, setWordCount]].map(([label, on, set]) => (
                        <button key={label} type="button" onClick={() => set(!on)} className={`chip-toggle px-3 py-1.5 rounded-full text-sm font-medium border transition-all ${on ? 'chip-on' : ''}`}>
                          {on ? '✓ ' : '+ '}{label}
                        </button>
                      ))}
                    </div>
                  </Field>
                  <Field label="Vectorisation" hint="TF-IDF et sac de mots utilisent la liste de mots vides anglaise.">
                    <Seg value={vectorize} onChange={setVectorize} options={[['', 'Aucune'], ['tfidf', 'TF-IDF'], ['bow', 'Sac de mots']]} />
                  </Field>
                  {vectorize && (
                    <Field label={`Nombre maximal de termes : ${maxFeatures}`}>
                      <input type="range" min="5" max="100" step="5" value={maxFeatures} onChange={(e) => setMaxFeatures(Number(e.target.value))} className="w-full accent-indigo-600" />
                    </Field>
                  )}
                </>
              )}

              {autoName && (
                <Field label="Nom de la nouvelle colonne (optionnel)">
                  <input type="text" value={outputName} onChange={(e) => setOutputName(e.target.value)} placeholder={autoName} className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono" />
                </Field>
              )}
            </div>

            <button onClick={handleApply} disabled={loading || !request.valid}
              className="mt-6 w-full px-6 py-3 bg-primary text-white rounded-lg font-semibold disabled:opacity-50 flex items-center justify-center gap-2">
              {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Sparkles className="w-5 h-5" />}
              {loading ? 'Application…' : preview ? `Appliquer · ${preview.total_new} nouvelle${preview.total_new > 1 ? 's' : ''} colonne${preview.total_new > 1 ? 's' : ''}` : 'Appliquer la transformation'}
            </button>
          </div>

          <div className="bg-card rounded-lg border border-gray-200 p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex items-center gap-3">
                <Eye className="w-5 h-5 text-primary" />
                <div>
                  <h2 className="text-xl font-semibold text-gray-900">Aperçu en direct</h2>
                  <p className="text-xs text-gray-500">Calculé sur une copie : rien n'est modifié avant « Appliquer ».</p>
                </div>
              </div>
              {preview && (
                <span className="text-xs font-mono px-2.5 py-1 rounded-md bg-gray-100 text-gray-600">
                  {metadata.total_columns ?? columns.length} → {preview.shape_after[1]} colonnes
                </span>
              )}
            </div>

            {previewing && !preview && <div className="flex items-center gap-2 text-sm text-gray-500 py-8 justify-center"><Loader2 className="w-4 h-4 animate-spin" />Calcul de l'aperçu…</div>}
            {previewError && (
              <div className="flex items-start gap-2 text-sm rounded-lg p-3 bg-red-50 text-red-700 border border-red-200">
                <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" /><span>{previewError}</span>
              </div>
            )}
            {!request.valid && !previewError && <p className="text-sm text-gray-500 py-6 text-center">Complétez la configuration pour voir l'aperçu.</p>}

            {preview && (
              <div className={`space-y-5 transition-opacity ${previewing ? 'opacity-60' : ''}`}>
                <div className="flex flex-wrap gap-1.5">
                  {preview.new_columns.slice(0, 24).map((c) => (
                    <span key={c} className="type-chip type-new inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-mono"><Plus className="w-3 h-3" />{c}</span>
                  ))}
                  {preview.total_new > 24 && <span className="text-xs text-gray-500 self-center">+{preview.total_new - 24} autres</span>}
                </div>
                {preview.overwrites.length > 0 && (
                  <div className="flex items-start gap-2 text-sm rounded-lg p-3 bg-amber-50 text-amber-800 border border-amber-200">
                    <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
                    <span>Colonne{preview.overwrites.length > 1 ? 's' : ''} existante{preview.overwrites.length > 1 ? 's' : ''} remplacée{preview.overwrites.length > 1 ? 's' : ''} : <b className="font-mono">{preview.overwrites.join(', ')}</b></span>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
                  <div className="md:col-span-2 space-y-2 max-h-72 overflow-y-auto pr-1">
                    {preview.profiles.map((p, i) => (
                      <button key={p.name} type="button" onClick={() => setProfileIdx(i)}
                        className={`chip-toggle w-full text-left rounded-xl border px-3 py-2.5 transition-all ${i === profileIdx ? 'chip-on' : ''}`}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-xs font-semibold truncate">{p.name}</span>
                          <span className="text-[10px] uppercase opacity-70">{p.kind === 'numeric' ? 'num' : 'cat'}</span>
                        </div>
                        <div className="grid grid-cols-3 gap-1 mt-1.5 text-[11px] opacity-80 font-mono">
                          {p.kind === 'numeric'
                            ? <><span>min {fmt(p.min)}</span><span>μ {fmt(p.mean)}</span><span>max {fmt(p.max)}</span></>
                            : <><span>{p.unique} modalités</span><span className="col-span-2 truncate">top : {p.top_values?.[0]?.value ?? '—'}</span></>}
                        </div>
                        <div className="text-[11px] mt-1 font-mono opacity-70">{p.missing_pct}% manquants · {p.unique} uniques</div>
                      </button>
                    ))}
                  </div>
                  <div className="md:col-span-3">
                    {chart ? (
                      <Plot
                        data={chart.data}
                        layout={pt.layout({
                          title: profile.name,
                          height: 288,
                          margin: { t: 40, r: 12, b: 40, l: profile.kind === 'numeric' ? 44 : 110 },
                          showlegend: false,
                          bargap: profile.histogram ? 0.04 : 0.25,
                          xaxis: chart.categorical ? { type: 'category' } : {},
                        })}
                        config={{ displayModeBar: false, responsive: true }}
                        style={{ width: '100%' }}
                        useResizeHandler
                      />
                    ) : <p className="text-sm text-gray-500 py-10 text-center">Pas de distribution à afficher.</p>}
                  </div>
                </div>

                <div className="overflow-x-auto rounded-xl border border-gray-200">
                  <table className="w-full text-xs">
                    <thead className="bg-gray-50 table-head">
                      <tr>
                        {preview.sample_columns.map((c) => {
                          const isNew = preview.new_columns.includes(c);
                          return (
                            <th key={c} className={`px-3 py-2 text-left font-mono font-semibold whitespace-nowrap ${isNew ? 'new-col-head' : 'text-gray-500'}`}>
                              {isNew && <Sparkles className="w-3 h-3 inline mr-1" />}{c}
                            </th>
                          );
                        })}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200">
                      {preview.sample.map((row, ri) => (
                        <tr key={ri}>
                          {row.map((v, ci) => {
                            const isNew = preview.new_columns.includes(preview.sample_columns[ci]);
                            return (
                              <td key={ci} className={`px-3 py-1.5 font-mono whitespace-nowrap ${isNew ? 'new-col-cell' : 'text-gray-600'}`}>
                                {v === null ? <span className="na-pill px-1.5 py-0.5 rounded bg-red-50 text-red-500 text-[10px]">NA</span> : fmt(v)}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-card rounded-lg border border-gray-200 p-6">
            <div className="flex items-center justify-between gap-2 mb-4">
              <h2 className="text-lg font-semibold flex items-center gap-2 text-gray-900">
                <GitBranch className="w-5 h-5 text-primary" />
                Lignée des features
              </h2>
              <button onClick={() => undoLastOperation().catch(() => {})} disabled={loading || cleaningHistory.length === 0}
                className="px-3 py-1.5 text-xs font-semibold rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 disabled:opacity-40 flex items-center gap-1.5"
                title="Annule la dernière opération (nettoyage ou transformation)">
                <Undo className="w-3.5 h-3.5" />Annuler
              </button>
            </div>
            {liveLog.length === 0 ? (
              <p className="text-gray-500 text-sm text-center py-6">Aucune feature créée pour le moment. Les colonnes que vous créez apparaîtront ici avec leur origine.</p>
            ) : (
              <ol className="lineage relative space-y-4 max-h-[28rem] overflow-y-auto pr-1">
                {liveLog.map((f) => (
                  <li key={f.i} className="relative pl-6">
                    <span className="lineage-dot absolute left-0 top-1.5 w-3 h-3 rounded-full" />
                    <div className="text-[11px] uppercase tracking-wider font-semibold text-gray-500">{f.type}</div>
                    <div className="text-xs font-mono text-gray-900 mt-0.5 break-all">{f.source_column}</div>
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {f.alive.slice(0, 10).map((c) => <span key={c} className="type-chip type-new px-1.5 py-0.5 rounded text-[11px] font-mono">{c}</span>)}
                      {f.alive.length > 10 && <span className="text-[11px] text-gray-500">+{f.alive.length - 10}</span>}
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>

          <div className="bg-card rounded-lg border border-gray-200 p-6">
            <h3 className="text-sm font-semibold text-gray-900 mb-3">Colonnes actuelles ({columns.length})</h3>
            <div className="relative mb-3">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input type="text" value={colSearch} onChange={(e) => setColSearch(e.target.value)} placeholder="Rechercher une colonne…" className="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg text-sm" />
            </div>
            <div className="flex flex-wrap gap-3 mb-3 text-[11px] text-gray-500">
              {[['date', 'Date'], ['num', 'Numérique'], ['text', 'Texte'], ['new', 'Créée']].map(([k, l]) => (
                <span key={k} className="flex items-center gap-1"><span className={`type-dot type-${k} w-2.5 h-2.5 rounded-full`} />{l}</span>
              ))}
            </div>
            <div className="max-h-64 overflow-y-auto flex flex-wrap gap-1.5">
              {visibleCols.map((c) => (
                <span key={c} className={`type-chip type-${colKind(c)} px-2 py-1 rounded-md text-xs font-mono`}>{c}</span>
              ))}
              {visibleCols.length === 0 && <span className="text-xs text-gray-500">Aucune colonne ne correspond.</span>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TransformsPage;
