/* ═══════════════════════════════════════════════════════════
   FluoroML — Application JavaScript
═══════════════════════════════════════════════════════════ */

'use strict';

// ─── State ───────────────────────────────────────────────
const state = {
  strains: [], analyses: [], bioproducts: [],
  datasets: [], models: [], algorithms: [],
  selectedAlgo: 'random_forest',
  scatterChart: null,
  batchResults: null,
  uploadedFile: null,
  batchFile: null,
};

const PAGE_TITLES = {
  dashboard: 'Tableau de bord',
  datasets: 'Jeux de données',
  config: 'Configuration',
  training: 'Entraînement du modèle',
  models: 'Modèles entraînés',
  prediction: 'Prédiction',
};

// ─── Navigation ──────────────────────────────────────────
function showPage(name) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  const page = document.getElementById(`page-${name}`);
  if (page) page.classList.add('active');
  const nav = document.querySelector(`.nav-item[data-page="${name}"]`);
  if (nav) nav.classList.add('active');
  document.getElementById('pageTitle').textContent = PAGE_TITLES[name] || name;
  if (name === 'dashboard') loadDashboard();
  if (name === 'datasets') loadDatasets();
  if (name === 'config')   loadConfig();
  if (name === 'training') loadTrainingPage();
  if (name === 'models')   loadModels();
  if (name === 'prediction') loadPredictionPage();
}

// ─── API helper ──────────────────────────────────────────
async function api(method, path, body) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

async function apiForm(path, formData) {
  const res = await fetch(path, { method: 'POST', body: formData });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

// ─── Toast ───────────────────────────────────────────────
function toast(msg, type = 'info') {
  const icons = { success:'✓', error:'✕', info:'ℹ' };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span>${icons[type]}</span> ${msg}`;
  document.getElementById('toast-container').appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

// ─── DASHBOARD ───────────────────────────────────────────
async function loadDashboard() {
  try {
    const stats = await api('GET', '/api/stats');
    document.getElementById('stat-strains').textContent     = stats.n_strains;
    document.getElementById('stat-analyses').textContent    = stats.n_analyses;
    document.getElementById('stat-bioproducts').textContent = stats.n_bioproducts;
    document.getElementById('stat-datasets').textContent    = stats.n_datasets;
    document.getElementById('stat-models').textContent      = stats.n_models;
    document.getElementById('stat-predictions').textContent = stats.n_predictions;

    const bmCard = document.getElementById('best-model-card');
    const hint   = document.getElementById('no-model-hint');
    if (stats.best_model) {
      bmCard.classList.remove('hidden');
      hint.classList.add('hidden');
      document.getElementById('bm-name').textContent = stats.best_model.name;
      document.getElementById('bm-algo').textContent = stats.best_model.algorithm;
      document.getElementById('bm-r2').textContent   = stats.best_model.r2_test?.toFixed(4) ?? '—';
    } else {
      bmCard.classList.add('hidden');
      hint.classList.remove('hidden');
    }
  } catch (e) { toast(e.message, 'error'); }
}

// ─── DATASETS ────────────────────────────────────────────
async function loadDatasets() {
  try {
    state.datasets = await api('GET', '/api/datasets');
    renderDatasets();
  } catch (e) { toast(e.message, 'error'); }
}

function renderDatasets() {
  const grid  = document.getElementById('datasets-grid');
  const empty = document.getElementById('datasets-empty');
  if (!state.datasets.length) {
    grid.innerHTML = '';
    empty.classList.remove('hidden');
    return;
  }
  empty.classList.add('hidden');
  grid.innerHTML = state.datasets.map(d => `
    <div class="data-card">
      <div class="data-card-title">${esc(d.name)}</div>
      <div class="data-card-meta">${d.created_at?.split('T')[0] ?? ''}</div>
      <div class="data-card-tags">
        ${d.strain_name   ? `<span class="tag tag-blue">${esc(d.strain_name)}</span>` : ''}
        ${d.analysis_name ? `<span class="tag tag-green">${esc(d.analysis_name)}${d.analysis_unit ? ' ('+d.analysis_unit+')' : ''}</span>` : ''}
        ${d.bioproduct_name ? `<span class="tag tag-purple">${esc(d.bioproduct_name)}</span>` : ''}
      </div>
      <div class="data-card-footer">
        <span class="data-card-stat">${d.n_samples} échantillons · ${d.n_features} colonnes</span>
        <div class="card-actions">
          <button class="btn btn-danger btn-sm" onclick="deleteDataset('${d.id}')">Supprimer</button>
        </div>
      </div>
    </div>
  `).join('');
}

async function deleteDataset(id) {
  if (!confirm('Supprimer ce jeu de données ?')) return;
  try {
    await api('DELETE', `/api/datasets/${id}`);
    toast('Jeu de données supprimé', 'success');
    loadDatasets();
  } catch (e) { toast(e.message, 'error'); }
}

// ─── UPLOAD MODAL ────────────────────────────────────────
async function openUploadModal() {
  await Promise.all([loadStrains(), loadAnalyses(), loadBioproducts()]);
  fillSelect('upload-strain',    state.strains,     'name', '— Aucune —');
  fillSelect('upload-analysis',  state.analyses,    'name', '— Aucune —');
  fillSelect('upload-bioproduct',state.bioproducts, 'name', '— Aucun —');
  document.getElementById('upload-name').value = '';
  document.getElementById('upload-file').value = '';
  document.getElementById('upload-file-name').classList.add('hidden');
  document.getElementById('upload-preview').classList.add('hidden');
  state.uploadedFile = null;
  openModal('modal-upload');
}

function handleUploadFileSelect(input) {
  const file = input.files[0];
  if (!file) return;
  state.uploadedFile = file;
  const nameEl = document.getElementById('upload-file-name');
  nameEl.textContent = file.name;
  nameEl.classList.remove('hidden');
  // Auto-fill name
  if (!document.getElementById('upload-name').value) {
    document.getElementById('upload-name').value = file.name.replace(/\.[^.]+$/, '');
  }
  // Parse preview
  parseFilePreview(file);
}

function parseFilePreview(file) {
  if (file.name.endsWith('.csv')) {
    Papa.parse(file, {
      header: true, skipEmptyLines: true, preview: 6,
      complete(results) { showUploadPreview(results.meta.fields, results.data); }
    });
  } else {
    toast('Prévisualisation Excel non disponible ici. Le fichier sera traité côté serveur.', 'info');
    document.getElementById('upload-preview').classList.remove('hidden');
  }
}

function showUploadPreview(cols, rows) {
  const sel = document.getElementById('upload-target');
  sel.innerHTML = cols.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
  // Default: last column
  sel.selectedIndex = cols.length - 1;

  const tbl = document.getElementById('preview-table');
  tbl.innerHTML = `
    <tr>${cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr>
    ${rows.slice(0,5).map(r => `<tr>${cols.map(c => `<td>${esc(String(r[c]??''))}</td>`).join('')}</tr>`).join('')}
  `;
  document.getElementById('upload-preview').classList.remove('hidden');
}

async function submitUpload() {
  const name = document.getElementById('upload-name').value.trim();
  const file = state.uploadedFile;
  if (!name) return toast('Veuillez saisir un nom', 'error');
  if (!file) return toast('Veuillez sélectionner un fichier', 'error');

  const fd = new FormData();
  fd.append('file', file);
  fd.append('name', name);
  fd.append('strain_id',    document.getElementById('upload-strain').value);
  fd.append('analysis_id',  document.getElementById('upload-analysis').value);
  fd.append('bioproduct_id',document.getElementById('upload-bioproduct').value);
  const tgt = document.getElementById('upload-target');
  if (tgt) fd.append('target_column', tgt.value);

  try {
    await apiForm('/api/datasets/upload', fd);
    toast('Jeu de données importé avec succès', 'success');
    closeModal('modal-upload');
    loadDatasets();
  } catch (e) { toast(e.message, 'error'); }
}

// ─── CONFIG ──────────────────────────────────────────────
async function loadConfig() {
  await Promise.all([loadStrains(), loadAnalyses(), loadBioproducts()]);
  renderStrains();
  renderAnalyses();
  renderBioproducts();
}

function switchConfigTab(tab) {
  document.querySelectorAll('.config-tab').forEach((t, i) => {
    const tabs = ['strains','analyses','bioproducts'];
    t.classList.toggle('active', tabs[i] === tab);
  });
  document.querySelectorAll('.config-panel').forEach(p => p.classList.remove('active'));
  document.getElementById(`config-${tab}`)?.classList.add('active');
}

// Strains
async function loadStrains() {
  state.strains = await api('GET', '/api/strains');
}
function renderStrains() {
  const catColors = { Bactérie:'tag-blue', Levure:'tag-purple', Champignon:'tag-orange', Algue:'tag-cyan' };
  document.getElementById('strains-list').innerHTML = state.strains.map(s => `
    <div class="config-item">
      <div class="config-item-left">
        <div class="config-item-name">${esc(s.name)} <span class="tag ${catColors[s.category]||'tag-gray'}">${esc(s.category||'')}</span></div>
        ${s.description ? `<div class="config-item-sub">${esc(s.description)}</div>` : ''}
      </div>
      <div class="config-item-actions">
        <button class="btn btn-ghost btn-sm" onclick='openStrainModal(${JSON.stringify(s)})'>Modifier</button>
        <button class="btn btn-danger btn-sm" onclick="deleteStrain('${s.id}')">✕</button>
      </div>
    </div>
  `).join('') || '<div class="empty-state">Aucune souche configurée.</div>';
}

function openStrainModal(s = null) {
  document.getElementById('strain-modal-title').textContent = s ? 'Modifier la souche' : 'Nouvelle souche';
  document.getElementById('strain-id').value   = s?.id   || '';
  document.getElementById('strain-name').value = s?.name || '';
  document.getElementById('strain-desc').value = s?.description || '';
  const cat = document.getElementById('strain-category');
  if (s?.category) cat.value = s.category;
  openModal('modal-strain');
}

async function saveStrain() {
  const id   = document.getElementById('strain-id').value;
  const name = document.getElementById('strain-name').value.trim();
  if (!name) return toast('Nom requis', 'error');
  const body = { name, description: document.getElementById('strain-desc').value, category: document.getElementById('strain-category').value };
  try {
    if (id) await api('PUT', `/api/strains/${id}`, body);
    else    await api('POST', '/api/strains', body);
    toast('Souche enregistrée', 'success');
    closeModal('modal-strain');
    await loadStrains();
    renderStrains();
  } catch (e) { toast(e.message, 'error'); }
}

async function deleteStrain(id) {
  if (!confirm('Supprimer cette souche ?')) return;
  try {
    await api('DELETE', `/api/strains/${id}`);
    toast('Souche supprimée', 'success');
    await loadStrains();
    renderStrains();
  } catch (e) { toast(e.message, 'error'); }
}

// Analyses
async function loadAnalyses() {
  state.analyses = await api('GET', '/api/analyses');
}
function renderAnalyses() {
  document.getElementById('analyses-list').innerHTML = state.analyses.map(a => `
    <div class="config-item">
      <div class="config-item-left">
        <div class="config-item-name">${esc(a.name)} ${a.unit ? `<span class="tag tag-green">${esc(a.unit)}</span>` : ''}</div>
        ${a.description ? `<div class="config-item-sub">${esc(a.description)}</div>` : ''}
      </div>
      <div class="config-item-actions">
        <button class="btn btn-ghost btn-sm" onclick='openAnalysisModal(${JSON.stringify(a)})'>Modifier</button>
        <button class="btn btn-danger btn-sm" onclick="deleteAnalysis('${a.id}')">✕</button>
      </div>
    </div>
  `).join('') || '<div class="empty-state">Aucune analyse configurée.</div>';
}

function openAnalysisModal(a = null) {
  document.getElementById('analysis-modal-title').textContent = a ? 'Modifier l\'analyse' : 'Nouvelle analyse';
  document.getElementById('analysis-id').value   = a?.id   || '';
  document.getElementById('analysis-name').value = a?.name || '';
  document.getElementById('analysis-unit').value = a?.unit || '';
  document.getElementById('analysis-min').value  = a?.min_value ?? '';
  document.getElementById('analysis-max').value  = a?.max_value ?? '';
  document.getElementById('analysis-desc').value = a?.description || '';
  openModal('modal-analysis');
}

async function saveAnalysis() {
  const id   = document.getElementById('analysis-id').value;
  const name = document.getElementById('analysis-name').value.trim();
  if (!name) return toast('Nom requis', 'error');
  const body = {
    name,
    unit: document.getElementById('analysis-unit').value,
    description: document.getElementById('analysis-desc').value,
    min_value: parseFloat(document.getElementById('analysis-min').value) || null,
    max_value: parseFloat(document.getElementById('analysis-max').value) || null,
  };
  try {
    if (id) await api('PUT', `/api/analyses/${id}`, body);
    else    await api('POST', '/api/analyses', body);
    toast('Analyse enregistrée', 'success');
    closeModal('modal-analysis');
    await loadAnalyses();
    renderAnalyses();
  } catch (e) { toast(e.message, 'error'); }
}

async function deleteAnalysis(id) {
  if (!confirm('Supprimer cette analyse ?')) return;
  try {
    await api('DELETE', `/api/analyses/${id}`);
    toast('Analyse supprimée', 'success');
    await loadAnalyses();
    renderAnalyses();
  } catch (e) { toast(e.message, 'error'); }
}

// Bioproducts
async function loadBioproducts() {
  state.bioproducts = await api('GET', '/api/bioproducts');
}
function renderBioproducts() {
  const catColors = { Alcool:'tag-blue', Antibiotique:'tag-orange', Enzyme:'tag-green', Protéine:'tag-purple', Biopolymère:'tag-cyan' };
  document.getElementById('bioproducts-list').innerHTML = state.bioproducts.map(b => `
    <div class="config-item">
      <div class="config-item-left">
        <div class="config-item-name">${esc(b.name)} <span class="tag ${catColors[b.category]||'tag-gray'}">${esc(b.category||'')}</span></div>
        ${b.description ? `<div class="config-item-sub">${esc(b.description)}</div>` : ''}
      </div>
      <div class="config-item-actions">
        <button class="btn btn-ghost btn-sm" onclick='openBioproductModal(${JSON.stringify(b)})'>Modifier</button>
        <button class="btn btn-danger btn-sm" onclick="deleteBioproduct('${b.id}')">✕</button>
      </div>
    </div>
  `).join('') || '<div class="empty-state">Aucun bioproduit configuré.</div>';
}

function openBioproductModal(b = null) {
  document.getElementById('bioproduct-modal-title').textContent = b ? 'Modifier le bioproduit' : 'Nouveau bioproduit';
  document.getElementById('bioproduct-id').value   = b?.id   || '';
  document.getElementById('bioproduct-name').value = b?.name || '';
  document.getElementById('bioproduct-desc').value = b?.description || '';
  const cat = document.getElementById('bioproduct-category');
  if (b?.category) cat.value = b.category;
  openModal('modal-bioproduct');
}

async function saveBioproduct() {
  const id   = document.getElementById('bioproduct-id').value;
  const name = document.getElementById('bioproduct-name').value.trim();
  if (!name) return toast('Nom requis', 'error');
  const body = { name, description: document.getElementById('bioproduct-desc').value, category: document.getElementById('bioproduct-category').value };
  try {
    if (id) await api('PUT', `/api/bioproducts/${id}`, body);
    else    await api('POST', '/api/bioproducts', body);
    toast('Bioproduit enregistré', 'success');
    closeModal('modal-bioproduct');
    await loadBioproducts();
    renderBioproducts();
  } catch (e) { toast(e.message, 'error'); }
}

async function deleteBioproduct(id) {
  if (!confirm('Supprimer ce bioproduit ?')) return;
  try {
    await api('DELETE', `/api/bioproducts/${id}`);
    toast('Bioproduit supprimé', 'success');
    await loadBioproducts();
    renderBioproducts();
  } catch (e) { toast(e.message, 'error'); }
}

// ─── TRAINING ─────────────────────────────────────────────
async function loadTrainingPage() {
  try {
    const [datasets, algorithms] = await Promise.all([
      api('GET', '/api/datasets'),
      api('GET', '/api/algorithms')
    ]);
    state.datasets   = datasets;
    state.algorithms = algorithms;

    // Fill dataset select
    const dsel = document.getElementById('train-dataset');
    dsel.innerHTML = '<option value="">— Sélectionner un dataset —</option>' +
      datasets.map(d => `<option value="${d.id}">${esc(d.name)} (${d.n_samples} échantillons)</option>`).join('');

    // Render algo grid
    const algoGrid = document.getElementById('algo-selector');
    algoGrid.innerHTML = algorithms.map(a => `
      <div class="algo-card ${state.selectedAlgo === a.key ? 'selected' : ''}"
           onclick="selectAlgo('${a.key}', this)">
        ${esc(a.label)}
      </div>
    `).join('');

    // Reset results
    document.getElementById('train-results').classList.add('hidden');
    document.getElementById('train-results-placeholder').classList.remove('hidden');
    document.getElementById('train-spinner').classList.add('hidden');
    document.getElementById('train-col-section').classList.add('hidden');
  } catch (e) { toast(e.message, 'error'); }
}

function selectAlgo(key, el) {
  state.selectedAlgo = key;
  document.querySelectorAll('.algo-card').forEach(c => c.classList.remove('selected'));
  el.classList.add('selected');
}

async function onDatasetSelected() {
  const id = document.getElementById('train-dataset').value;
  if (!id) {
    document.getElementById('train-col-section').classList.add('hidden');
    return;
  }
  try {
    const ds = await api('GET', `/api/datasets/${id}`);
    const cols = ds.columns || JSON.parse(ds.feature_columns || '[]');
    const targetCol = ds.target_column;

    // Feature checkboxes
    const container = document.getElementById('train-features-container');
    container.innerHTML = cols.map(c => `
      <label class="checkbox-item ${c !== targetCol ? 'selected' : ''}">
        <input type="checkbox" value="${esc(c)}" ${c !== targetCol ? 'checked' : ''}
               onchange="this.parentElement.classList.toggle('selected',this.checked)" />
        ${esc(c)}
      </label>
    `).join('');

    // Target select
    const tsel = document.getElementById('train-target');
    tsel.innerHTML = cols.map(c => `<option value="${esc(c)}" ${c===targetCol?'selected':''}>${esc(c)}</option>`).join('');

    document.getElementById('train-col-section').classList.remove('hidden');

    // Auto-fill model name
    const nameInput = document.getElementById('train-name');
    if (!nameInput.value) {
      const algoLabel = state.algorithms.find(a => a.key === state.selectedAlgo)?.label || state.selectedAlgo;
      nameInput.value = `${algoLabel} — ${ds.name}`;
    }
  } catch (e) { toast(e.message, 'error'); }
}

function updateTestLabel(val) {
  document.getElementById('test-size-label').textContent = `${val}%`;
}

async function startTraining() {
  const datasetId = document.getElementById('train-dataset').value;
  if (!datasetId) return toast('Veuillez sélectionner un jeu de données', 'error');

  const checkedBoxes = [...document.querySelectorAll('#train-features-container input:checked')];
  if (!checkedBoxes.length) return toast('Sélectionnez au moins une colonne caractéristique', 'error');

  const featureCols = checkedBoxes.map(cb => cb.value);
  const targetCol   = document.getElementById('train-target').value;
  if (featureCols.includes(targetCol)) return toast('La colonne cible ne peut pas être une caractéristique', 'error');

  const body = {
    dataset_id:       datasetId,
    algorithm:        state.selectedAlgo,
    feature_columns:  featureCols,
    target_column:    targetCol,
    name:             document.getElementById('train-name').value || 'Modèle sans nom',
    test_size:        parseInt(document.getElementById('test-size-slider').value) / 100,
  };

  document.getElementById('train-results-placeholder').classList.add('hidden');
  document.getElementById('train-results').classList.add('hidden');
  document.getElementById('train-spinner').classList.remove('hidden');
  document.getElementById('train-btn').disabled = true;

  try {
    const res = await api('POST', '/api/models/train', body);
    document.getElementById('train-spinner').classList.add('hidden');
    document.getElementById('train-results').classList.remove('hidden');
    document.getElementById('train-btn').disabled = false;

    document.getElementById('res-r2-test').textContent  = res.r2_test?.toFixed(4);
    document.getElementById('res-r2-train').textContent = res.r2_train?.toFixed(4);
    document.getElementById('res-rmse').textContent     = res.rmse_test?.toFixed(4);
    document.getElementById('res-mae').textContent      = res.mae_test?.toFixed(4);
    document.getElementById('res-cv').textContent       = `${res.cv_score_mean?.toFixed(3)} ±${res.cv_score_std?.toFixed(3)}`;

    renderScatterChart(res.scatter_data);
    setQualityBanner(res.r2_test);

    toast('Modèle entraîné avec succès !', 'success');
  } catch (e) {
    document.getElementById('train-spinner').classList.add('hidden');
    document.getElementById('train-results-placeholder').classList.remove('hidden');
    document.getElementById('train-btn').disabled = false;
    toast(e.message, 'error');
  }
}

function renderScatterChart(data) {
  const ctx = document.getElementById('scatter-chart').getContext('2d');
  if (state.scatterChart) state.scatterChart.destroy();

  const pts = data.y_true.map((y, i) => ({ x: y, y: data.y_pred[i] }));
  const allVals = [...data.y_true, ...data.y_pred];
  const mn = Math.min(...allVals), mx = Math.max(...allVals);

  state.scatterChart = new Chart(ctx, {
    type: 'scatter',
    data: {
      datasets: [
        {
          label: 'Prédictions vs réel',
          data: pts,
          backgroundColor: 'rgba(37,99,235,0.5)',
          pointRadius: 5,
          pointHoverRadius: 7,
        },
        {
          label: 'Ligne idéale (y=x)',
          data: [{ x: mn, y: mn }, { x: mx, y: mx }],
          type: 'line',
          borderColor: '#EF4444',
          borderWidth: 2,
          borderDash: [6, 4],
          pointRadius: 0,
          fill: false,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { font: { family: 'Inter', size: 12 } } },
        tooltip: { callbacks: {
          label: ctx => `Réel: ${ctx.parsed.x.toFixed(3)}, Prédit: ${ctx.parsed.y.toFixed(3)}`
        }}
      },
      scales: {
        x: { title: { display: true, text: 'Valeur réelle', font: { family: 'Inter', size: 12 } }, grid: { color: '#F3F4F6' } },
        y: { title: { display: true, text: 'Valeur prédite', font: { family: 'Inter', size: 12 } }, grid: { color: '#F3F4F6' } }
      }
    }
  });
}

function setQualityBanner(r2) {
  const banner = document.getElementById('train-quality-banner');
  if (r2 >= 0.9) {
    banner.className = 'quality-banner good';
    banner.textContent = `✓ Excellent modèle (R² = ${r2.toFixed(4)}) — Prêt pour la production`;
  } else if (r2 >= 0.7) {
    banner.className = 'quality-banner ok';
    banner.textContent = `⚠ Modèle acceptable (R² = ${r2.toFixed(4)}) — Envisagez plus de données ou un autre algorithme`;
  } else {
    banner.className = 'quality-banner poor';
    banner.textContent = `✕ Modèle faible (R² = ${r2.toFixed(4)}) — Ajoutez des données ou ajustez les paramètres`;
  }
}

// ─── MODELS LIST ─────────────────────────────────────────
async function loadModels() {
  try {
    state.models = await api('GET', '/api/models');
    renderModels();
  } catch (e) { toast(e.message, 'error'); }
}

function renderModels() {
  const grid  = document.getElementById('models-grid');
  const empty = document.getElementById('models-empty');
  if (!state.models.length) { grid.innerHTML = ''; empty.classList.remove('hidden'); return; }
  empty.classList.add('hidden');

  const algoLabels = {
    random_forest:'Random Forest', gradient_boosting:'Gradient Boosting',
    linear_regression:'Régression Linéaire', ridge:'Ridge', lasso:'Lasso',
    svr:'SVM (SVR)', mlp:'Réseau de neurones'
  };

  grid.innerHTML = state.models.map(m => {
    const r2 = m.r2_test;
    const r2Class = r2 >= 0.9 ? 'good' : r2 >= 0.7 ? 'ok' : 'poor';
    return `
    <div class="data-card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px">
        <div>
          <div class="data-card-title">${esc(m.name)}</div>
          <div class="data-card-meta">${m.created_at?.split('T')[0]??''} · ${esc(algoLabels[m.algorithm]||m.algorithm)}</div>
        </div>
        <div class="model-r2-badge ${r2Class}">R²=${r2?.toFixed(3)??'—'}</div>
      </div>
      <div class="data-card-tags">
        ${m.strain_name     ? `<span class="tag tag-blue">${esc(m.strain_name)}</span>` : ''}
        ${m.analysis_name   ? `<span class="tag tag-green">${esc(m.analysis_name)}${m.analysis_unit?' ('+m.analysis_unit+')':''}</span>` : ''}
        ${m.bioproduct_name ? `<span class="tag tag-purple">${esc(m.bioproduct_name)}</span>` : ''}
      </div>
      <div style="font-size:12px;color:var(--gray-500);display:flex;gap:14px;margin-bottom:14px">
        <span>RMSE: ${m.rmse_test?.toFixed(4)??'—'}</span>
        <span>MAE: ${m.mae_test?.toFixed(4)??'—'}</span>
        <span>CV: ${m.cv_score_mean?.toFixed(3)??'—'}</span>
      </div>
      <div class="data-card-footer">
        <span></span>
        <div class="card-actions">
          <button class="btn btn-outline btn-sm" onclick="usePredictionModel('${m.id}')">Utiliser</button>
          <button class="btn btn-danger btn-sm" onclick="deleteModel('${m.id}')">Supprimer</button>
        </div>
      </div>
    </div>`;
  }).join('');
}

async function deleteModel(id) {
  if (!confirm('Supprimer ce modèle entraîné ?')) return;
  try {
    await api('DELETE', `/api/models/${id}`);
    toast('Modèle supprimé', 'success');
    loadModels();
  } catch (e) { toast(e.message, 'error'); }
}

function usePredictionModel(id) {
  showPage('prediction');
  setTimeout(() => {
    const sel = document.getElementById('pred-model');
    if (sel) { sel.value = id; onPredModelSelected(); }
  }, 300);
}

// ─── PREDICTION ──────────────────────────────────────────
async function loadPredictionPage() {
  try {
    state.models = await api('GET', '/api/models');
    const sel = document.getElementById('pred-model');
    const cur = sel.value;
    sel.innerHTML = '<option value="">— Sélectionner un modèle —</option>' +
      state.models.map(m => `<option value="${m.id}">${esc(m.name)} (R²=${m.r2_test?.toFixed(3)??'?'})</option>`).join('');
    if (cur) sel.value = cur;
  } catch (e) { toast(e.message, 'error'); }
}

async function onPredModelSelected() {
  const id = document.getElementById('pred-model').value;
  const infoBox = document.getElementById('pred-model-info');
  const inputs  = document.getElementById('manual-inputs');

  if (!id) { infoBox.classList.add('hidden'); inputs.innerHTML=''; return; }

  try {
    const m = await api('GET', `/api/models/${id}`);
    const featureCols = JSON.parse(m.feature_columns || '[]');

    infoBox.innerHTML = `
      <strong>${esc(m.analysis_name||'—')}</strong> ${m.analysis_unit?`(${esc(m.analysis_unit)})`:''}
      ${m.strain_name ? ` · ${esc(m.strain_name)}` : ''}
      ${m.bioproduct_name ? ` · ${esc(m.bioproduct_name)}` : ''}<br/>
      Algorithme : ${esc(m.algorithm)} · R²(test) = ${m.r2_test?.toFixed(4)??'—'} · RMSE = ${m.rmse_test?.toFixed(4)??'—'}
    `;
    infoBox.classList.remove('hidden');

    inputs.innerHTML = featureCols.map(col => `
      <div class="manual-input-row">
        <span class="manual-input-label">${esc(col)}</span>
        <input type="number" step="any" class="manual-input-field" id="inp-${esc(col)}" placeholder="0.000" />
      </div>
    `).join('');

    // Hide previous result
    document.getElementById('pred-result').classList.add('hidden');
    document.getElementById('pred-result-placeholder').classList.remove('hidden');
  } catch (e) { toast(e.message, 'error'); }
}

function switchPredMode(mode) {
  document.querySelectorAll('.pred-tab').forEach((t, i) => {
    t.classList.toggle('active', ['manual','batch'][i] === mode);
  });
  document.getElementById('pred-manual').classList.toggle('hidden', mode !== 'manual');
  document.getElementById('pred-batch').classList.toggle('hidden', mode !== 'batch');
  document.getElementById('pred-batch-result').classList.add('hidden');
  document.getElementById('pred-result').classList.add('hidden');
  document.getElementById('pred-result-placeholder').classList.remove('hidden');
}

async function runManualPrediction() {
  const modelId = document.getElementById('pred-model').value;
  if (!modelId) return toast('Sélectionnez un modèle', 'error');

  const m = await api('GET', `/api/models/${modelId}`).catch(() => null);
  if (!m) return;
  const featureCols = JSON.parse(m.feature_columns || '[]');

  const inputValues = {};
  let valid = true;
  featureCols.forEach(col => {
    const val = document.getElementById(`inp-${col}`)?.value;
    if (val === '' || val === null) { toast(`Valeur manquante : ${col}`, 'error'); valid = false; }
    else inputValues[col] = parseFloat(val);
  });
  if (!valid) return;

  try {
    const res = await api('POST', '/api/predict', { model_id: modelId, input_values: inputValues });
    document.getElementById('pred-result-placeholder').classList.add('hidden');
    document.getElementById('pred-result').classList.remove('hidden');
    document.getElementById('pred-value').textContent = res.predicted_value?.toFixed(4) ?? '—';
    document.getElementById('pred-unit').textContent  = res.unit || '';
    document.getElementById('pred-ci').textContent    = `Intervalle de confiance ≈ [${res.confidence_low?.toFixed(3)}, ${res.confidence_high?.toFixed(3)}]`;
    toast('Prédiction réalisée', 'success');
  } catch (e) { toast(e.message, 'error'); }
}

function handleBatchFileSelect(input) {
  state.batchFile = input.files[0];
  const nameEl = document.getElementById('batch-file-name');
  if (state.batchFile) { nameEl.textContent = state.batchFile.name; nameEl.classList.remove('hidden'); }
}

async function runBatchPrediction() {
  const modelId = document.getElementById('pred-model').value;
  if (!modelId) return toast('Sélectionnez un modèle', 'error');
  if (!state.batchFile) return toast('Sélectionnez un fichier', 'error');

  const fd = new FormData();
  fd.append('file', state.batchFile);
  fd.append('model_id', modelId);

  try {
    const res = await apiForm('/api/predict/batch', fd);
    state.batchResults = res.predictions;
    document.getElementById('pred-result-placeholder').classList.add('hidden');
    document.getElementById('pred-batch-result').classList.remove('hidden');
    document.getElementById('batch-count').textContent = `${res.predictions.length} lignes`;

    const cols = Object.keys(res.predictions[0] || {});
    const tbl = document.getElementById('batch-table');
    tbl.innerHTML = `
      <tr>${cols.map(c => `<th${c==='prediction'?' class="pred-col"':''}>${esc(c)}</th>`).join('')}</tr>
      ${res.predictions.slice(0,50).map(row =>
        `<tr>${cols.map(c => `<td${c==='prediction'?' class="pred-col"':''}>${esc(String(row[c]??''))}</td>`).join('')}</tr>`
      ).join('')}
    `;
    if (res.predictions.length > 50) {
      tbl.innerHTML += `<tr><td colspan="${cols.length}" style="text-align:center;color:var(--gray-400);padding:12px">… et ${res.predictions.length-50} autres lignes (téléchargez le CSV)</td></tr>`;
    }
    toast('Prédictions en lot réalisées', 'success');
  } catch (e) { toast(e.message, 'error'); }
}

function downloadBatchResults() {
  if (!state.batchResults?.length) return;
  const cols = Object.keys(state.batchResults[0]);
  const csv  = [cols.join(','), ...state.batchResults.map(r => cols.map(c => JSON.stringify(r[c]??'')).join(','))].join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url  = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 'predictions_fluoroml.csv'; a.click();
  URL.revokeObjectURL(url);
}

// ─── Modal helpers ────────────────────────────────────────
function openModal(id)  { document.getElementById(id).classList.remove('hidden'); }
function closeModal(id) { document.getElementById(id).classList.add('hidden'); }

// Close modal on overlay click
document.querySelectorAll('.modal-overlay').forEach(overlay => {
  overlay.addEventListener('click', e => {
    if (e.target === overlay) overlay.classList.add('hidden');
  });
});

// ─── Utilities ────────────────────────────────────────────
function esc(str) {
  return String(str ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function fillSelect(id, items, labelKey, emptyLabel = '— Aucun —') {
  const sel = document.getElementById(id);
  sel.innerHTML = `<option value="">${emptyLabel}</option>` +
    items.map(it => `<option value="${it.id}">${esc(it[labelKey])}</option>`).join('');
}

// ─── Init ─────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  showPage('dashboard');
});
