import {
  UploadCloud, BarChart3, ShieldCheck, Sparkles, Wand2,
  Cpu, Download, ArrowLeftRight
} from 'lucide-react';

export const navItems = [
  { id: 'import', label: 'Accueil & Import', hint: 'Charger un dataset', icon: UploadCloud },
  { id: 'eda', label: 'Analyse Exploratoire', hint: 'Distributions & corrélations', icon: BarChart3 },
  { id: 'audit', label: 'Audit de Qualité', hint: 'Anomalies & recommandations', icon: ShieldCheck },
  { id: 'cleaning', label: 'Nettoyage', hint: 'Imputation & doublons', icon: Sparkles },
  { id: 'transforms', label: 'Transformations', hint: 'Feature engineering', icon: Wand2 },
  { id: 'ml', label: 'Configuration ML', hint: 'Encodage, SMOTE, CV', icon: Cpu },
  { id: 'comparison', label: 'Comparaison Avant/Après', hint: 'Impact des traitements', icon: ArrowLeftRight },
  { id: 'export', label: 'Résultats & Export', hint: 'Splits, pipeline, rapports', icon: Download },
];
