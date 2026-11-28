import React, { useState } from 'react';
import { ChevronRight, Loader2 } from 'lucide-react';
import { DataProvider, useData } from './context/DataContext';
import Sidebar from './components/Sidebar';
import { navItems } from './components/navItems';
import { displayFileName } from './utils/displayName';
import ImportPage from './pages/ImportPage';
import EDAPage from './pages/EDAPage';
import AuditPage from './pages/AuditPage';
import CleaningPage from './pages/CleaningPage';
import TransformsPage from './pages/TransformsPage';
import MLConfigPage from './pages/MLConfigPage';
import ExportPage from './pages/ExportPage';
import ComparisonPage from './pages/ComparisonPage';

const pages = {
  import: ImportPage,
  eda: EDAPage,
  audit: AuditPage,
  cleaning: CleaningPage,
  transforms: TransformsPage,
  ml: MLConfigPage,
  export: ExportPage,
  comparison: ComparisonPage,
};

const TopBar = ({ currentPage, setCurrentPage }) => {
  const { metadata, loading } = useData();
  const idx = navItems.findIndex((n) => n.id === currentPage);
  const item = navItems[idx];
  const next = navItems[idx + 1];

  return (
    <header className="glass sticky top-0 z-30 border-b border-slate-900/[0.06]">
      <div className="flex items-center gap-4 px-8 h-16">
        <div className="flex items-center gap-2 text-sm min-w-0">
          <span className="font-mono text-xs px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-600 border border-indigo-100">
            Étape {String(idx + 1).padStart(2, '0')}/{String(navItems.length).padStart(2, '0')}
          </span>
          <ChevronRight className="w-4 h-4 text-slate-300" />
          <span className="font-semibold text-slate-800 truncate">{item?.label}</span>
        </div>
        <div className="ml-auto flex items-center gap-3">
          {loading && (
            <span className="flex items-center gap-2 text-xs font-medium text-indigo-600">
              <Loader2 className="w-4 h-4 animate-spin" /> Traitement…
            </span>
          )}
          {metadata && (
            <span className="hidden md:flex items-center gap-2 text-xs text-slate-600 px-3 py-1.5 rounded-full bg-white border border-slate-200">
              <span className="w-2 h-2 rounded-full bg-emerald-500 shadow-[0_0_0_3px_rgba(16,185,129,0.18)]" />
              <span className="font-medium max-w-[16rem] truncate">{displayFileName(metadata.file_name)}</span>
            </span>
          )}
          {next && (
            <button
              onClick={() => setCurrentPage(next.id)}
              className="hidden lg:flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-indigo-600 px-3 py-1.5 rounded-full hover:bg-indigo-50 transition-colors"
            >
              Suivant : {next.label} <ChevronRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
      {loading && (
        <div className="absolute inset-x-0 bottom-0 h-0.5 overflow-hidden">
          <div className="h-full w-1/3 brand-gradient animate-progress" />
        </div>
      )}
    </header>
  );
};

function App() {
  const [currentPage, setCurrentPage] = useState('import');
  const Page = pages[currentPage] || ImportPage;

  return (
    <DataProvider>
      <div className="flex min-h-screen">
        <Sidebar currentPage={currentPage} setCurrentPage={setCurrentPage} />
        <main className="flex-1 min-w-0 overflow-auto">
          <TopBar currentPage={currentPage} setCurrentPage={setCurrentPage} />
          <div key={currentPage} className="animate-fade-up max-w-[1500px] mx-auto">
            <Page />
          </div>
        </main>
      </div>
    </DataProvider>
  );
}

export default App;
