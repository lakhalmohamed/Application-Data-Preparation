// Plotly styling that follows the active theme (<html data-theme="neon|studio">).
export const plotTheme = () => {
  const neon = document.documentElement.dataset.theme === 'neon';
  const text = neon ? '#9fb0cf' : '#475569';
  const title = neon ? '#e6f1ff' : '#0f172a';
  const grid = neon ? 'rgba(125, 211, 252, 0.12)' : 'rgba(15, 23, 42, 0.08)';
  const axis = { gridcolor: grid, zerolinecolor: grid, linecolor: grid };

  const layout = ({ title: titleText, xaxis = {}, yaxis = {}, ...rest } = {}) => ({
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: 'Inter, ui-sans-serif, sans-serif', color: text, size: 12 },
    title: titleText ? { text: titleText, font: { family: 'Space Grotesk, Inter, sans-serif', size: 16, color: title } } : undefined,
    margin: { t: 56, r: 24, b: 56, l: 64 },
    bargap: 0.12,
    hoverlabel: {
      bgcolor: neon ? '#0b1020' : '#ffffff',
      bordercolor: neon ? '#22d3ee' : '#6366f1',
      font: { family: 'JetBrains Mono, monospace', color: title },
    },
    xaxis: { ...axis, ...xaxis },
    yaxis: { ...axis, ...yaxis },
    ...rest,
  });

  return {
    neon,
    colors: neon ? ['#22d3ee', '#a78bfa', '#f0abfc'] : ['#6366f1', '#8b5cf6', '#c026d3'],
    heatmapScale: neon
      ? [[0, '#22d3ee'], [0.5, '#0b1020'], [1, '#f0abfc']]
      : [[0, '#4f46e5'], [0.5, '#f8fafc'], [1, '#c026d3']],
    layout,
  };
};
