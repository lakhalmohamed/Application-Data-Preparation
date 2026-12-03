import React, { useEffect, useState } from 'react';
import { ListOrdered, Bot, Loader2, ArrowUp, ArrowDown, KeyRound, Sparkles, Eye, EyeOff } from 'lucide-react';
import { useData } from '../../context/DataContext';

const LLM_KEY = 'adp-llm-settings';
const PROVIDERS = [
  ['', 'Règles intégrées (sans LLM)'],
  ['openai', 'OpenAI'],
  ['groq', 'Groq'],
  ['mistral', 'Mistral'],
  ['openrouter', 'OpenRouter'],
  ['ollama', 'Ollama (local, gratuit)'],
  ['custom', 'Autre API compatible OpenAI'],
];

const loadSettings = () => {
  try { return JSON.parse(sessionStorage.getItem(LLM_KEY)) || {}; } catch { return {}; }
};

const OrdinalAdvisor = ({ targetCol, orders, onChange }) => {
  const { suggestOrdinalOrders, fetchLlmStatus } = useData();
  const [settings, setSettings] = useState(loadSettings);
  const [server, setServer] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showKey, setShowKey] = useState(false);

  useEffect(() => { fetchLlmStatus().then(setServer).catch(() => {}); }, [fetchLlmStatus]);
  useEffect(() => { sessionStorage.setItem(LLM_KEY, JSON.stringify(settings)); }, [settings]);

  const preset = server?.presets?.[settings.provider] || {};
  const set = (k, v) => setSettings((s) => ({ ...s, [k]: v }));
  const useLlm = Boolean(settings.provider) || server?.configured;

  const run = async () => {
    setBusy(true);
    try {
      const llm = settings.provider ? {
        provider: settings.provider === 'custom' ? null : settings.provider,
        base_url: settings.base_url || preset.base_url || null,
        model: settings.model || preset.model || null,
        api_key: settings.api_key || null,
      } : null;
      const res = await suggestOrdinalOrders({ target_col: targetCol, use_llm: useLlm, llm });
      setResult(res);
      const next = {};
      res.columns.forEach((c) => { if (c.ordinal) next[c.column] = c.order; });
      onChange(next);
    } catch (e) { /* notified */ } finally { setBusy(false); }
  };

  const move = (col, i, d) => {
    const o = [...orders[col]];
    [o[i], o[i + d]] = [o[i + d], o[i]];
    onChange({ ...orders, [col]: o });
  };
  const toggle = (c) => {
    const next = { ...orders };
    if (next[c.column]) delete next[c.column]; else next[c.column] = c.order;
    onChange(next);
  };

  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl brand-gradient grid place-items-center text-white"><ListOrdered className="w-5 h-5" /></span>
          <div>
            <h2 className="text-xl font-semibold">Encodage ordinal assisté par LLM</h2>
            <p className="text-sm text-gray-500">Détecte si l'ordre des catégories a un sens (faible &lt; moyen &lt; élevé) et propose cet ordre.</p>
          </div>
        </div>
        <button onClick={run} disabled={busy}
          className="px-5 py-2.5 bg-primary text-white rounded-lg flex items-center gap-2 font-semibold disabled:opacity-50">
          {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : useLlm ? <Bot className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
          {busy ? 'Analyse…' : 'Analyser les colonnes'}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-4 text-sm">
        <select value={settings.provider || ''} onChange={(e) => set('provider', e.target.value)} className="px-3 py-2 border border-gray-300 rounded-lg">
          {PROVIDERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        {settings.provider && (
          <>
            <input placeholder={preset.model || 'modèle'} value={settings.model || ''} onChange={(e) => set('model', e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-lg font-mono" />
            <input placeholder={preset.base_url || 'https://…/v1'} value={settings.base_url || ''} onChange={(e) => set('base_url', e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-lg font-mono" />
            {settings.provider !== 'ollama' ? (
              <div className="relative">
                <KeyRound className="w-4 h-4 absolute left-3 top-2.5 text-gray-400" />
                <input type={showKey ? 'text' : 'password'} placeholder="Clé API" value={settings.api_key || ''}
                  onChange={(e) => set('api_key', e.target.value)} 
                  className="w-full pl-9 pr-9 py-2 border border-gray-300 rounded-lg font-mono" autoComplete="off" />
                <button type="button" onClick={() => setShowKey((v) => !v)} title={showKey ? 'Masquer la clé' : 'Afficher la clé'}
                  className="absolute right-2 top-2 text-gray-400 hover:text-gray-600">
                  {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            ) : <span className="text-xs text-gray-500 self-center">Lancez <code>ollama serve</code> sur ce PC.</span>}
          </>
        )}
        {!settings.provider && (
          <span className="md:col-span-3 text-xs text-gray-500 self-center">
            {server?.configured ? `LLM du serveur : ${server.provider} · ${server.model}` : 'Choisissez un fournisseur LLM, ou utilisez le détecteur à règles (échelles FR/EN, tailles, tranches numériques…).'}
          </span>
        )}
      </div>
      {settings.provider && <p className="text-[11px] text-gray-400 -mt-2 mb-4">La clé reste dans cet onglet (sessionStorage) ; votre API AutoDataPrep la transmet au fournisseur choisi sans l'enregistrer.</p>}

      {result && (
        <>
          <div className="flex flex-wrap gap-2 mb-3 text-xs">
            <span className={`px-2 py-1 rounded-md font-semibold ${result.engine === 'llm' ? 'bg-violet-50 text-violet-700' : 'bg-gray-100 text-gray-600'}`}>
              moteur : {result.engine === 'llm' ? `LLM · ${result.llm.model}` : 'règles intégrées'}
            </span>
            <span className="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 font-semibold">{Object.keys(orders).length} colonne(s) en encodage ordinal</span>
            {result.llm.error && <span className="px-2 py-1 rounded-md bg-red-50 text-red-700">LLM indisponible, repli sur les règles : {result.llm.error}</span>}
          </div>
          {!result.columns.length && <p className="text-sm text-gray-500">Aucune colonne catégorielle (2 à 40 modalités) à analyser.</p>}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-3">
            {result.columns.map((c) => {
              const active = Boolean(orders[c.column]);
              const order = orders[c.column] || c.order;
              return (
                <div key={c.column} className={`rounded-lg border p-4 ${active ? 'border-indigo-300 bg-indigo-50/40' : 'border-gray-200'}`}>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <p className="font-semibold text-gray-900">{c.column} <span className="text-xs text-gray-400 font-mono">{c.n_categories} modalités</span></p>
                    <label className="flex items-center gap-2 text-xs font-semibold text-gray-600 cursor-pointer">
                      <input type="checkbox" checked={active} onChange={() => toggle(c)} /> Ordinal
                    </label>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 mb-2 text-[11px]">
                    <span className={`px-1.5 py-0.5 rounded font-bold uppercase ${c.ordinal ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>{c.ordinal ? 'ordre significatif' : 'nominale'}</span>
                    <span className={`px-1.5 py-0.5 rounded ${c.source === 'llm' ? 'bg-violet-100 text-violet-700' : 'bg-gray-100 text-gray-600'}`}>{c.source === 'llm' ? 'LLM' : 'règles'}</span>
                    <span className="flex items-center gap-1 text-gray-500">confiance
                      <span className="w-16 h-1.5 rounded-full bg-gray-100 overflow-hidden inline-block"><span className="block h-full brand-gradient" style={{ width: `${c.confidence * 100}%` }} /></span>
                      {Math.round(c.confidence * 100)} %
                    </span>
                    {!c.agrees_with_rules && <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-700">diffère des règles</span>}
                  </div>
                  <p className="text-xs text-gray-500 mb-3">{c.reason}</p>
                  {active && (
                    <ol className="flex flex-wrap items-center gap-1.5">
                      {order.map((v, i) => (
                        <li key={v} className="flex items-center gap-1 pl-2 pr-1 py-1 rounded-md bg-white border border-gray-200 text-xs font-medium text-gray-800">
                          <span className="font-mono text-indigo-500">{i}</span> {v}
                          <span className="text-gray-300">({c.counts[v] ?? 0})</span>
                          <button disabled={i === 0} onClick={() => move(c.column, i, -1)} className="disabled:opacity-20" title="Monter"><ArrowUp className="w-3 h-3" /></button>
                          <button disabled={i === order.length - 1} onClick={() => move(c.column, i, 1)} className="disabled:opacity-20" title="Descendre"><ArrowDown className="w-3 h-3" /></button>
                        </li>
                      ))}
                    </ol>
                  )}
                </div>
              );
            })}
          </div>
          <p className="text-xs text-gray-500 mt-3">Les colonnes cochées sont encodées 0, 1, 2… dans l'ordre affiché (valeur inconnue = −1) ; les autres gardent l'encodage catégoriel choisi.</p>
        </>
      )}
    </div>
  );
};

export default OrdinalAdvisor;
