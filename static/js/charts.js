/**
 * FermentGES — helpers Plotly partagés
 */

window.FermentGES = window.FermentGES || {};

/**
 * Configuration Plotly par défaut pour tous les graphiques de l'app.
 */
FermentGES.defaultLayout = {
  margin: { t: 20, b: 50, l: 60, r: 20 },
  font: { family: "'Segoe UI', system-ui, sans-serif", size: 12 },
  plot_bgcolor: 'white',
  paper_bgcolor: 'white',
  colorway: ['#10b981', '#f59e0b', '#ef4444', '#06b6d4', '#8b5cf6', '#f97316'],
};

FermentGES.defaultConfig = {
  responsive: true,
  displayModeBar: true,
  displaylogo: false,
  modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'],
  toImageButtonOptions: { format: 'svg', filename: 'fermentges_chart' },
};

/**
 * Crée une trace Scatter/line simple.
 */
FermentGES.line = function (x, y, name, color, fill) {
  return {
    type: 'scatter',
    mode: 'lines+markers',
    x,
    y,
    name,
    line: { color, width: 2 },
    marker: { color, size: 5 },
    fill: fill || 'none',
    fillcolor: color + '22',
    connectgaps: true,
  };
};

/**
 * Crée une trace Bar simple.
 */
FermentGES.bar = function (x, y, name, color) {
  return {
    type: 'bar',
    x,
    y,
    name,
    marker: { color },
    text: y.map(v => (v !== null && v !== undefined ? v.toFixed(2) : '')),
    textposition: 'outside',
  };
};
