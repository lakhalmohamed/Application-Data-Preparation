import React, { useState, useEffect } from 'react';
import { ChevronLeft, ChevronRight, Table2 } from 'lucide-react';
import { useData } from '../context/DataContext';

const formatCell = (value) => {
  if (value === null || value === undefined) return null;
  if (typeof value === 'number' && !Number.isInteger(value)) {
    return value.toLocaleString('fr-FR', { maximumFractionDigits: 4 });
  }
  return String(value);
};

const DataTable = () => {
  const { getPreview, metadata } = useData();
  const [previewData, setPreviewData] = useState(null);
  const [currentPage, setCurrentPage] = useState(0);
  const pageSize = 50;

  useEffect(() => {
    if (metadata) {
      loadPreview(0);
    }
  }, [metadata]);

  const loadPreview = async (page) => {
    try {
      const data = await getPreview(page, pageSize);
      setPreviewData(data);
      setCurrentPage(page);
    } catch (err) {
      console.error('Error loading preview:', err);
    }
  };

  if (!previewData || !previewData.data) {
    return (
      <div className="bg-card rounded-lg border border-gray-200 p-8 text-center text-gray-500">
        Aucune donnée à afficher. Chargez un dataset d'abord.
      </div>
    );
  }

  const totalPages = previewData.total_pages;
  const startRow = currentPage * pageSize + 1;
  const endRow = Math.min((currentPage + 1) * pageSize, previewData.total_rows);
  const firstRow = previewData.data[0] || {};
  const isNumericCol = (col) => typeof firstRow[col] === 'number';

  return (
    <div className="bg-card rounded-lg border border-gray-200 overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Table2 className="w-5 h-5 text-primary" />
          <h3 className="font-semibold text-gray-900">Aperçu des données</h3>
          <span className="text-xs font-mono px-2 py-0.5 rounded-md bg-gray-100 text-gray-600">
            {previewData.columns.length} colonnes
          </span>
        </div>
        <span className="text-sm text-gray-600 font-mono">
          {startRow}–{endRow} / {previewData.total_rows}
        </span>
      </div>

      <div className="overflow-auto max-h-[30rem]">
        <table className="w-full">
          <thead className="sticky top-0 z-10 bg-gray-50 table-head">
            <tr>
              <th className="px-4 py-3 text-right text-[11px] font-semibold text-gray-400 border-b border-gray-200 w-12">#</th>
              {previewData.columns.map((col) => (
                <th
                  key={col}
                  className={`px-4 py-3 text-[11px] font-semibold text-gray-600 uppercase tracking-wider border-b border-gray-200 whitespace-nowrap ${
                    isNumericCol(col) ? 'text-right' : 'text-left'
                  }`}
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {previewData.data.map((row, idx) => (
              <tr key={idx} className="hover:bg-gray-50 transition-colors">
                <td className="px-4 py-2.5 text-right text-xs font-mono text-gray-400">{startRow + idx}</td>
                {previewData.columns.map((col) => {
                  const value = formatCell(row[col]);
                  return (
                    <td
                      key={col}
                      className={`px-4 py-2.5 text-sm whitespace-nowrap ${
                        isNumericCol(col) ? 'text-right font-mono text-gray-700' : 'text-gray-700'
                      }`}
                    >
                      {value === null ? (
                        <span className="na-pill text-[11px] font-mono px-1.5 py-0.5 rounded bg-red-50 text-red-600">NA</span>
                      ) : value}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="px-6 py-3 border-t border-gray-200 flex items-center justify-between gap-4">
        <button
          onClick={() => loadPreview(currentPage - 1)}
          disabled={currentPage === 0}
          className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <ChevronLeft className="w-4 h-4" /> Précédent
        </button>
        <div className="flex-1 max-w-xs flex items-center gap-3">
          <div className="flex-1 h-1 rounded-full bg-gray-100 overflow-hidden">
            <div className="h-full brand-gradient rounded-full transition-all" style={{ width: `${((currentPage + 1) / Math.max(totalPages, 1)) * 100}%` }} />
          </div>
          <span className="text-xs font-mono text-gray-600 whitespace-nowrap">
            {currentPage + 1}/{totalPages}
          </span>
        </div>
        <button
          onClick={() => loadPreview(currentPage + 1)}
          disabled={currentPage >= totalPages - 1}
          className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          Suivant <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};

export default DataTable;
