import React from 'react';
import { Gauge } from 'lucide-react';

const DIMENSIONS = {
  completeness: ['Complétude', 'Cellules renseignées'],
  uniqueness: ['Unicité', 'Absence de doublons'],
  validity: ['Validité', 'Valeurs extrêmes (3 × IQR)'],
  consistency: ['Cohérence', 'Espaces et casse du texte'],
  usefulness: ['Utilité', 'Colonnes constantes, vides ou identifiants'],
};

const gradeColor = (g) => ({ A: '#10b981', B: '#22d3ee', C: '#f59e0b', D: '#f97316', E: '#ef4444' }[g] || '#6366f1');

export const ScoreRing = ({ score = 0, grade = '—', size = 132 }) => {
  const r = size / 2 - 10;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score));
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="shrink-0">
      <defs>
        <linearGradient id="qs-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#22d3ee" />
          <stop offset="0.5" stopColor="#6366f1" />
          <stop offset="1" stopColor="#d946ef" />
        </linearGradient>
      </defs>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity="0.1" strokeWidth="10" />
      <circle
        cx={size / 2} cy={size / 2} r={r} fill="none" stroke="url(#qs-grad)" strokeWidth="10" strokeLinecap="round"
        strokeDasharray={c} strokeDashoffset={c * (1 - pct / 100)} transform={`rotate(-90 ${size / 2} ${size / 2})`}
        style={{ transition: 'stroke-dashoffset 1s cubic-bezier(.2,.8,.2,1)' }}
      />
      <text x="50%" y="47%" textAnchor="middle" dominantBaseline="middle" fill="currentColor" className="text-gray-900" style={{ font: `700 ${size / 4.2}px "Space Grotesk", Inter, sans-serif` }}>
        {Math.round(pct)}
      </text>
      <text x="50%" y="68%" textAnchor="middle" style={{ font: `700 ${size / 10}px "JetBrains Mono", monospace`, fill: gradeColor(grade) }}>
        GRADE {grade}
      </text>
    </svg>
  );
};

const QualityScore = ({ quality }) => {
  if (!quality) return null;
  return (
    <div className="bg-card rounded-lg border border-gray-200 p-6 h-full">
      <div className="flex items-center gap-3 mb-4">
        <Gauge className="w-5 h-5 text-primary" />
        <h2 className="text-lg font-semibold text-gray-900">Score de qualité des données</h2>
      </div>
      <div className="flex flex-col sm:flex-row items-center gap-6">
        <ScoreRing score={quality.score} grade={quality.grade} />
        <div className="flex-1 w-full space-y-3">
          {Object.entries(DIMENSIONS).map(([key, [label, hint]]) => {
            const v = quality.dimensions?.[key] ?? 0;
            return (
              <div key={key} title={hint}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-semibold text-gray-700">{label} <span className="font-normal text-gray-400">· {Math.round((quality.weights?.[key] || 0) * 100)} %</span></span>
                  <span className="font-mono text-gray-600">{v.toFixed(1)}</span>
                </div>
                <div className="h-2 rounded-full bg-gray-100 overflow-hidden">
                  <div className="h-full rounded-full brand-gradient" style={{ width: `${v}%`, transition: 'width .8s ease' }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {quality.penalties?.length > 0 && (
        <div className="mt-5">
          <p className="text-[11px] uppercase tracking-wider font-semibold text-gray-500 mb-2">Ce qui fait baisser le score</p>
          <ul className="space-y-1.5">
            {quality.penalties.slice(0, 5).map((p, i) => (
              <li key={i} className="flex items-center justify-between gap-3 text-sm">
                <span className="text-gray-700 truncate">{p.label}</span>
                <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-red-50 text-red-600 shrink-0">−{p.impact}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export default QualityScore;
