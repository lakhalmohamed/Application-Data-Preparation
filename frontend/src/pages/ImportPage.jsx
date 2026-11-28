import React, { useState } from 'react';
import { useData } from '../context/DataContext';
import { UploadCloud, FileText, Database, AlertCircle, Target, ShieldCheck, Scale, Repeat, FileBarChart, Sparkles } from 'lucide-react';
import KPICard from '../components/KPICard';
import DataTable from '../components/DataTable';
import { displayFileName } from '../utils/displayName';

const ImportPage = () => {
  const { uploadDataset, metadata, loading, runAnalysis, selectTargetVariable, analysisResults } = useData();
  const [dragActive, setDragActive] = useState(false);
  const [file, setFile] = useState(null);
  const [csvParams, setCsvParams] = useState({
    delimiter: '',
    encoding: '',
    decimal: '',
  });
  const [targetColumn, setTargetColumn] = useState('');
  const [learningMode, setLearningMode] = useState('supervised');
  const [targetInfo, setTargetInfo] = useState(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    
    try {
      await uploadDataset(file, csvParams);
      setFile(null);
      setCsvParams({ delimiter: '', encoding: '', decimal: '' });
    } catch (err) {
      console.error('Upload failed:', err);
    }
  };

  const handleRunAnalysis = async () => {
    try {
      await runAnalysis();
    } catch (err) {
      console.error('Analysis failed:', err);
    }
  };

  const handleSelectTarget = async () => {
    try {
      const result = await selectTargetVariable(targetColumn, learningMode);
      setTargetInfo(result);
    } catch (err) {
      console.error('Target selection failed:', err);
    }
  };

  return (
    <div className="p-8">
      {!metadata ? (
        <section className="relative overflow-hidden rounded-[1.75rem] bg-ink text-white mb-8 px-10 py-12">
          <div className="absolute inset-0 dot-grid opacity-40" />
          <div className="absolute -top-32 -right-20 w-[28rem] h-[28rem] rounded-full bg-indigo-600/40 blur-3xl" />
          <div className="absolute -bottom-40 left-1/3 w-[26rem] h-[26rem] rounded-full bg-fuchsia-600/30 blur-3xl" />
          <div className="relative grid lg:grid-cols-[1.3fr_1fr] gap-10 items-center">
            <div>
              <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-cyan-300 bg-white/5 border border-white/10 rounded-full px-3 py-1.5">
                <Sparkles className="w-3.5 h-3.5" /> Studio de préparation ML
              </span>
              <h1 className="font-display text-4xl xl:text-5xl font-bold leading-[1.05] tracking-tight mt-5">
                Des données brutes à un dataset{' '}
                <span className="text-brand-gradient animate-gradient-x" style={{ backgroundSize: '200% 100%' }}>prêt pour le modèle</span>.
              </h1>
              <p className="text-slate-300 text-lg mt-4 max-w-xl">
                Audit, nettoyage, encodage, rééquilibrage SMOTE et validation croisée, sans aucune fuite de données entre train et test.
              </p>
              <div className="flex flex-wrap gap-2 mt-7">
                {[
                  { icon: ShieldCheck, label: 'Zéro fuite' },
                  { icon: Scale, label: 'SMOTE' },
                  { icon: Repeat, label: 'Validation croisée' },
                  { icon: FileBarChart, label: 'Rapports HTML · Word · Excel' },
                ].map(({ icon: I, label }) => (
                  <span key={label} className="inline-flex items-center gap-1.5 text-sm text-slate-200 bg-white/[0.06] border border-white/10 rounded-full px-3 py-1.5">
                    <I className="w-4 h-4 text-indigo-300" /> {label}
                  </span>
                ))}
              </div>
            </div>
            <div className="relative hidden lg:block h-64" aria-hidden="true">
              <div className="absolute inset-0 m-auto w-56 h-56 rounded-full border border-dashed border-white/15 animate-spin-slow" />
              <div className="absolute inset-0 m-auto w-36 h-36 rounded-full border border-white/10" />
              {[
                ['top-4 left-10', 'CSV', 'from-cyan-400 to-indigo-500', '0s'],
                ['top-16 right-6', 'X_train', 'from-indigo-500 to-violet-500', '1.2s'],
                ['bottom-6 left-4', 'SMOTE', 'from-violet-500 to-fuchsia-500', '2.4s'],
                ['bottom-12 right-14', 'CV k=5', 'from-fuchsia-500 to-rose-500', '3.6s'],
              ].map(([pos, label, tone, delay]) => (
                <span
                  key={label}
                  className={`absolute ${pos} font-mono text-xs px-3 py-1.5 rounded-lg bg-gradient-to-r ${tone} shadow-lg shadow-black/30 animate-float`}
                  style={{ animationDelay: delay }}
                >
                  {label}
                </span>
              ))}
              <div className="absolute inset-0 m-auto w-20 h-20 rounded-2xl brand-gradient grid place-items-center shadow-[0_0_60px_-10px_rgba(99,102,241,0.9)]">
                <Database className="w-9 h-9" />
              </div>
            </div>
          </div>
        </section>
      ) : (
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Importation & Gestion du Dataset</h1>
          <p className="text-gray-600">Dataset chargé : explorez l'aperçu puis lancez l'analyse.</p>
        </div>
      )}

      {/* Upload Section */}
      <div className="mb-8">
        <div
          className={`relative overflow-hidden border-2 border-dashed rounded-[1.4rem] ${metadata ? 'p-6' : 'p-12'} text-center transition-all glass ${
            dragActive
              ? 'border-indigo-500 bg-indigo-50/80 scale-[1.01] shadow-[0_20px_50px_-20px_rgba(99,102,241,0.6)]'
              : 'border-slate-300 hover:border-indigo-300'
          }`}
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
        >
          <div className={`mx-auto mb-5 w-20 h-20 rounded-2xl grid place-items-center brand-gradient text-white shadow-[0_18px_40px_-14px_rgba(99,102,241,0.8)] ${dragActive ? 'animate-bounce' : 'animate-float'} ${metadata ? 'hidden' : ''}`}>
            <UploadCloud className="w-10 h-10" />
          </div>
          <p className="font-display text-xl font-semibold text-slate-800 mb-2">
            Glissez-déposez votre fichier ici
          </p>
          <p className="text-gray-500 mb-4">ou</p>
          <label className="inline-flex items-center px-6 py-3 bg-primary text-white rounded-lg font-semibold cursor-pointer">
            <FileText className="w-5 h-5 mr-2" />
            Parcourir les fichiers
            <input
              type="file"
              className="hidden"
              onChange={handleChange}
              accept=".csv,.xlsx,.xls,.json,.parquet,.tsv,.txt"
            />
          </label>
          <p className="text-sm text-gray-500 mt-4">
            Formats supportés: CSV, Excel, JSON, Parquet, TSV
          </p>
        </div>

        {file && (
          <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg flex items-center justify-between">
            <div className="flex items-center gap-3">
              <FileText className="w-5 h-5 text-primary" />
              <span className="font-medium text-gray-700">{file.name}</span>
              <span className="text-sm text-gray-500">({(file.size / 1024).toFixed(2)} KB)</span>
            </div>
            <div className="flex items-center gap-4">
              <div className="flex gap-2">
                <select
                  value={csvParams.delimiter}
                  onChange={(e) => setCsvParams({ ...csvParams, delimiter: e.target.value })}
                  className="px-3 py-1 border rounded text-sm"
                >
                  <option value="">Séparateur auto</option>
                  <option value=",">Virgule (,)</option>
                  <option value=";">Point-virgule (;)</option>
                  <option value="\t">Tabulation</option>
                  <option value="|">Pipe (|)</option>
                </select>
                <select
                  value={csvParams.encoding}
                  onChange={(e) => setCsvParams({ ...csvParams, encoding: e.target.value })}
                  className="px-3 py-1 border rounded text-sm"
                >
                  <option value="">Encodage auto</option>
                  <option value="utf-8">UTF-8</option>
                  <option value="latin-1">Latin-1</option>
                  <option value="cp1252">CP1252</option>
                </select>
                <select
                  value={csvParams.decimal}
                  onChange={(e) => setCsvParams({ ...csvParams, decimal: e.target.value })}
                  className="px-3 py-1 border rounded text-sm"
                >
                  <option value="">Décimal auto</option>
                  <option value=".">Point (.)</option>
                  <option value=",">Virgule (,)</option>
                </select>
              </div>
              <button
                onClick={handleUpload}
                disabled={loading}
                className="px-4 py-2 bg-primary text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                {loading ? 'Chargement...' : 'Charger'}
              </button>
              <button
                onClick={() => setFile(null)}
                className="px-4 py-2 text-gray-600 hover:text-gray-800"
              >
                Annuler
              </button>
            </div>
          </div>
        )}
      </div>

      {/* KPI Cards */}
      {metadata && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6 gap-4 mb-8">
            <KPICard title="Fichier" value={displayFileName(metadata.file_name)} icon={FileText} />
            <KPICard title="Format" value={`${metadata.format} (${metadata.encoding})`} icon={Database} />
            <KPICard title="Dimensions" value={`${metadata.rows} × ${metadata.cols}`} />
            <KPICard title="Manquantes" value={`${metadata.total_missing} (${metadata.missing_pct}%)`} icon={AlertCircle} />
            <KPICard title="Doublons" value={`${metadata.duplicate_rows} (${metadata.duplicate_pct}%)`} icon={AlertCircle} />
            <KPICard title="Mémoire" value={metadata.memory_formatted} icon={Database} />
          </div>

          {/* Data Preview */}
          <div className="mb-8">
            <DataTable />
          </div>

          {/* Target Variable Selection */}
          {metadata && (
            <div className="mb-8 bg-card rounded-lg border border-gray-200 p-6">
              <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
                <Target className="w-5 h-5" />
                Configuration Machine Learning
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Mode d'apprentissage
                  </label>
                  <select
                    value={learningMode}
                    onChange={(e) => setLearningMode(e.target.value)}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                  >
                    <option value="supervised">Supervisé (avec cible)</option>
                    <option value="unsupervised">Non supervisé (sans cible)</option>
                  </select>
                </div>
                {learningMode === 'supervised' && (
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Variable cible
                    </label>
                    <select
                      value={targetColumn}
                      onChange={(e) => setTargetColumn(e.target.value)}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                    >
                      <option value="">Sélectionner une variable...</option>
                      {metadata.columns.map((col) => (
                        <option key={col} value={col}>
                          {col}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>
              {learningMode === 'supervised' && targetColumn && (
                <button
                  onClick={handleSelectTarget}
                  disabled={loading}
                  className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
                >
                  {loading ? 'Analyse en cours...' : 'Confirmer la sélection'}
                </button>
              )}
              {targetInfo && (
                <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
                  <p className="font-medium text-blue-900">{targetInfo.message}</p>
                  <p className="text-sm text-blue-700 mt-1">
                    Tâche détectée: <strong>{targetInfo.task_type}</strong>
                  </p>
                  {targetInfo.imbalance_info && targetInfo.imbalance_info.is_imbalanced && (
                    <p className="text-sm text-orange-700 mt-1">
                      ⚠️ {targetInfo.imbalance_info.warning}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Run Analysis Button */}
          <div className="flex justify-end">
            <button
              onClick={handleRunAnalysis}
              disabled={loading}
              className="px-8 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold disabled:opacity-50 flex items-center gap-2"
            >
              <Database className="w-5 h-5" />
              {loading ? 'Analyse en cours...' : 'Lancer l\'Analyse Intelligente Complète'}
            </button>
          </div>
        </>
      )}
    </div>
  );
};

export default ImportPage;
