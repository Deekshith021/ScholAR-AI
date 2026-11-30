const API_BASE = '/api';

// ── Core helpers ──────────────────────────────────────────────────────────────

function getHeaders() {
  return {
    'Content-Type': 'application/json',
    'Authorization': 'Token ' + localStorage.getItem('token'),
  };
}

async function apiCall(endpoint, method, body, isFormData) {
  const headers = { 'Authorization': 'Token ' + localStorage.getItem('token') };
  if (!isFormData) headers['Content-Type'] = 'application/json';
  const opts = { method: method || 'GET', headers };
  if (body) opts.body = isFormData ? body : JSON.stringify(body);
  const resp = await fetch(API_BASE + endpoint, opts);
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || 'API error ' + resp.status);
  return data;
}

function showAlert(id, msg, type) {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = '<div class="alert alert-' + (type || 'info') + '">' + msg + '</div>';
  setTimeout(function() { if (el) el.innerHTML = ''; }, 6000);
}

function showLoading(id, msg) {
  const el = document.getElementById(id);
  if (el) {
    el.innerHTML =
      '<div class="loading">' +
        '<div class="spinner"></div>' +
        '<span>' + (msg || 'Loading...') + '</span>' +
      '</div>';
  }
}

// ── Authentication ────────────────────────────────────────────────────────────

async function handleLogin(event) {
  event.preventDefault();
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;

  const btn = event.target.querySelector('button[type="submit"]');
  if (btn) { btn.disabled = true; btn.textContent = 'Signing in...'; }

  try {
    const resp = await fetch(API_BASE + '/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await resp.json();

    if (data.token) {
      localStorage.setItem('token', data.token);
      localStorage.setItem('user', JSON.stringify({
        username: data.username,
        role: data.role,
      }));
      window.location.href = '/dashboard/';
    } else {
      showAlert('auth-alert', data.error || 'Invalid credentials', 'error');
      if (btn) { btn.disabled = false; btn.textContent = 'Sign In'; }
    }
  } catch (e) {
    showAlert('auth-alert', 'Cannot connect to server. Is Django running on port 8000?', 'error');
    if (btn) { btn.disabled = false; btn.textContent = 'Sign In'; }
  }
}

// ── Patient ───────────────────────────────────────────────────────────────────

async function createPatient(event) {
  event.preventDefault();
  const form = event.target;

  const btn = form.querySelector('button[type="submit"]');
  if (btn) { btn.disabled = true; btn.textContent = 'Registering...'; }

  const data = {
    name:            form.name.value.trim(),
    age:             parseInt(form.age.value),
    gender:          form.gender.value,
    education_level: form.education_level.value,
    cognitive_score: parseFloat(form.cognitive_score.value),
    memory_score:    parseFloat(form.memory_score.value),
    genetic_marker:  form.genetic_marker.value,
  };

  try {
    const result = await apiCall('/patients/create', 'POST', data);
    showAlert('patient-alert',
      'Patient registered successfully: <strong>' + result.name + '</strong> (ID: ' + result.id + ')',
      'success'
    );
    form.reset();
    setTimeout(function() { window.location.href = '/dashboard/'; }, 1800);
  } catch (e) {
    showAlert('patient-alert', e.message, 'error');
    if (btn) { btn.disabled = false; btn.textContent = 'Register Patient'; }
  }
}

// ── Paste this REPLACEMENT for the loadPatients function in app.js ──
// Find the existing loadPatients function and replace entirely with this:

async function loadPatients() {
  const tbody = document.getElementById('patient-table-body');
  if (!tbody) return null;

  try {
    const patients = await apiCall('/patients/list');

    if (!patients || !patients.length) {
      tbody.innerHTML =
        '<tr><td colspan="8">' +
          '<div class="empty-state">' +
            '<div class="empty-icon">👥</div>' +
            '<div class="empty-title">No patients registered yet</div>' +
            '<div class="empty-sub">Add your first patient to get started.</div>' +
            '<a href="/patient/" class="btn btn-primary">Register First Patient</a>' +
          '</div>' +
        '</td></tr>';
      updateStats([]);
      const cnt = document.getElementById('table-count');
      if (cnt) cnt.textContent = '0 patients';
      return [];
    }

    const colorMap = { CN: 'var(--cn-color)', MCI: 'var(--mci-color)', AD: 'var(--ad-color)' };

    tbody.innerHTML = patients.map(function(p) {
      const genderText = p.gender === 'M' ? 'Male' : p.gender === 'F' ? 'Female' : 'Other';
      const markerShort = (p.genetic_marker || '').replace('APOE4_', '').replace('_', ' ');
      const markerColor = p.genetic_marker === 'APOE4_homozygous' ? 'var(--red)' :
                          p.genetic_marker === 'APOE4_heterozygous' ? 'var(--amber)' : 'var(--green)';
      const date = p.created_at ? new Date(p.created_at).toLocaleDateString('en-GB', {
        day: '2-digit', month: 'short', year: 'numeric'
      }) : '—';

      const mmse = parseFloat(p.cognitive_score);
      const mmseColor = mmse >= 24 ? 'var(--cn-color)' : mmse >= 18 ? 'var(--mci-color)' : 'var(--ad-color)';
      const mmseBg    = mmse >= 24 ? 'var(--green-dim)' : mmse >= 18 ? 'var(--amber-dim)' : 'var(--red-dim)';
      const mmseLabel = mmse >= 24 ? 'Normal' : mmse >= 18 ? 'MCI range' : 'AD range';

      const memPct = Math.round(parseFloat(p.memory_score));
      const memColor = memPct >= 70 ? 'var(--cn-color)' : memPct >= 45 ? 'var(--mci-color)' : 'var(--ad-color)';

      const initials = (p.name || 'P').split(' ').map(function(w) { return w[0]; }).join('').toUpperCase().slice(0,2);
      const avatarColors = ['#4f8ef7','#a78bfa','#2dd4bf','#fbbf24','#f87171','#34d399'];
      const avatarColor  = avatarColors[p.id % avatarColors.length];

      return '<tr data-id="' + p.id + '" data-genetic="' + (p.genetic_marker || '') + '">' +

        // Patient name + avatar
        '<td>' +
          '<div style="display:flex; align-items:center; gap:0.75rem;">' +
            '<div style="width:36px; height:36px; border-radius:10px; background:' + avatarColor + '22;' +
                 'border:1px solid ' + avatarColor + '44; display:flex; align-items:center; justify-content:center;' +
                 'font-size:0.72rem; font-weight:700; color:' + avatarColor + '; flex-shrink:0;">' +
              initials +
            '</div>' +
            '<div>' +
              '<div style="font-weight:600; color:var(--text-1);">' + p.name + '</div>' +
              '<div style="font-size:0.72rem; color:var(--text-3); font-family:var(--font-mono);">ID #' + p.id + '</div>' +
            '</div>' +
          '</div>' +
        '</td>' +

        // Age
        '<td style="font-weight:500; color:var(--text-1);">' + p.age +
          '<span style="font-size:0.75rem; color:var(--text-3);"> yrs</span>' +
        '</td>' +

        // Gender
        '<td style="color:var(--text-2); font-size:0.85rem;">' + genderText + '</td>' +

        // MMSE
        '<td>' +
          '<div style="display:flex; align-items:center; gap:0.6rem;">' +
            '<div style="font-weight:700; color:' + mmseColor + '; font-family:var(--font-mono);">' + p.cognitive_score + '</div>' +
            '<span style="font-size:0.7rem; padding:0.15rem 0.5rem; border-radius:999px;' +
                 'background:' + mmseBg + '; color:' + mmseColor + '; font-weight:600;">' + mmseLabel + '</span>' +
          '</div>' +
          '<div style="margin-top:0.3rem;">' +
            '<div class="progress-track" style="height:3px;">' +
              '<div class="progress-fill" style="width:' + ((p.cognitive_score/30)*100) + '%; background:' + mmseColor + ';"></div>' +
            '</div>' +
          '</div>' +
        '</td>' +

        // Memory
        '<td>' +
          '<div style="display:flex; align-items:center; gap:0.6rem;">' +
            '<div style="font-weight:700; color:' + memColor + '; font-family:var(--font-mono);">' + memPct + '</div>' +
            '<span style="font-size:0.7rem; color:var(--text-3);">/ 100</span>' +
          '</div>' +
          '<div style="margin-top:0.3rem;">' +
            '<div class="progress-track" style="height:3px;">' +
              '<div class="progress-fill" style="width:' + memPct + '%; background:' + memColor + ';"></div>' +
            '</div>' +
          '</div>' +
        '</td>' +

        // Genetic
        '<td>' +
          '<div style="display:flex; align-items:center; gap:0.4rem; font-size:0.78rem;">' +
            '<span style="width:7px; height:7px; border-radius:50%; background:' + markerColor + '; flex-shrink:0;"></span>' +
            '<span style="color:var(--text-2);">' + markerShort + '</span>' +
          '</div>' +
        '</td>' +

        // Date
        '<td style="font-size:0.8rem; color:var(--text-2);">' + date + '</td>' +

        // Actions
        '<td>' +
          '<div style="display:flex; gap:0.5rem;">' +
            '<button class="btn btn-primary btn-sm" onclick="openPrediction(' + p.id + ')">' +
              '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>' +
              'Analyse' +
            '</button>' +
            '<button class="btn btn-ghost btn-sm" onclick="openHistory(' + p.id + ')">' +
              '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="12 8 12 12 14 14"/><path d="M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5"/></svg>' +
              'History' +
            '</button>' +
          '</div>' +
        '</td>' +

      '</tr>';
    }).join('');

    // Update stats
    updateStats(patients);

    const cnt = document.getElementById('table-count');
    if (cnt) cnt.textContent = patients.length + ' patient' + (patients.length !== 1 ? 's' : '') + ' registered';

    return patients;

  } catch (e) {
    tbody.innerHTML =
      '<tr><td colspan="8">' +
        '<div class="alert alert-error" style="margin:1rem;">Error loading patients: ' + e.message + '</div>' +
      '</td></tr>';
    return null;
  }
}

function updateStats(patients) {
  const total = document.getElementById('stat-total');
  const cn    = document.getElementById('stat-cn');
  const mci   = document.getElementById('stat-mci');
  const ad    = document.getElementById('stat-ad');
  if (total) total.textContent = patients.length;
  // Stats from predictions would be fetched separately in production
  // For now show totals
  if (cn)  cn.textContent  = '—';
  if (mci) mci.textContent = '—';
  if (ad)  ad.textContent  = '—';
}

// ── MRI Upload & Prediction ───────────────────────────────────────────────────

function onFileSelected(input) {
  const file = input.files[0];
  const nameEl = document.getElementById('file-name');
  if (nameEl) {
    nameEl.textContent = file ? '📄 ' + file.name : '';
  }
}

function handleDrop(event) {
  event.preventDefault();
  const zone = document.getElementById('upload-zone');
  if (zone) zone.classList.remove('dragging');

  const file = event.dataTransfer.files[0];
  if (!file) return;

  if (!file.name.endsWith('.nii') && !file.name.endsWith('.nii.gz')) {
    showAlert('predict-alert', 'Only .nii and .nii.gz files are accepted', 'error');
    return;
  }

  const input = document.getElementById('mri-file');
  if (input) {
    try {
      const dt = new DataTransfer();
      dt.items.add(file);
      input.files = dt.files;
    } catch(e) {
      // DataTransfer not supported in all browsers
    }
  }
  const nameEl = document.getElementById('file-name');
  if (nameEl) nameEl.textContent = '📄 ' + file.name;
}

async function uploadAndPredict(patientId) {
  const fileInput = document.getElementById('mri-file');

  if (!fileInput || !fileInput.files[0]) {
    showAlert('predict-alert', 'Please select an MRI file first', 'error');
    return;
  }
  if (!patientId) {
    showAlert('predict-alert', 'No patient selected. Go back to dashboard.', 'error');
    return;
  }

  const btn = document.getElementById('run-btn');
  if (btn) btn.disabled = true;

  // Step 1 — Upload
  if (typeof activateStep === 'function') activateStep(1);
  showLoading('results-container', 'Uploading MRI scan...');

  const fd = new FormData();
  fd.append('patient_id', patientId);
  fd.append('mri_file', fileInput.files[0]);

  try {
    const uploadResp = await fetch('/api/mri/upload', {
      method: 'POST',
      headers: { 'Authorization': 'Token ' + localStorage.getItem('token') },
      body: fd,
    });
    const uploadData = await uploadResp.json();
    if (!uploadResp.ok) throw new Error(uploadData.error || 'Upload failed');

    // Step 2 — Segmentation
    if (typeof activateStep === 'function') activateStep(2);
    showLoading('results-container', 'Segmenting brain regions with 3D U-Net...');
    await delay(700);

    // Step 3 — ResNet
    if (typeof activateStep === 'function') activateStep(3);
    showLoading('results-container', 'Extracting deep features with 3D ResNet...');
    await delay(600);

    // Step 4 — Transformer
    if (typeof activateStep === 'function') activateStep(4);
    showLoading('results-container', 'Running Transformer encoder...');
    await delay(600);

    // Step 5 — Fusion
    if (typeof activateStep === 'function') activateStep(5);
    showLoading('results-container', 'Fusing MRI + clinical + genetic data...');

    // Step 6 — Predict (actual API call)
    const predData = await apiCall('/predict', 'POST', { scan_id: uploadData.scan_id });

    if (typeof activateStep === 'function') activateStep(6);
    await delay(400);
    if (typeof allStepsDone === 'function') allStepsDone();

    displayPrediction(predData);

  } catch (e) {
    document.getElementById('results-container').innerHTML =
      '<div class="alert alert-error">' +
        '<strong>Analysis failed:</strong> ' + e.message +
        '<br><small style="margin-top:0.5rem; display:block; color:var(--muted);">' +
          'Make sure the Django server is running and the MRI file is valid.' +
        '</small>' +
      '</div>';
  } finally {
    if (btn) btn.disabled = false;
  }
}

function delay(ms) {
  return new Promise(function(resolve) { setTimeout(resolve, ms); });
}

// ── Display Prediction Result ─────────────────────────────────────────────────

function displayPrediction(pred) {
  const cls = pred.predicted_class;
  const badgeMap  = { CN: 'badge-cn',   MCI: 'badge-mci',   AD: 'badge-ad'   };
  const colorMap  = { CN: '#16a34a',    MCI: '#d97706',      AD: '#dc2626'    };
  const labelMap  = { CN: 'Cognitively Normal', MCI: 'Mild Cognitive Impairment', AD: "Alzheimer's Disease" };

  function riskColor(r) {
    return r > 0.6 ? '#dc2626' : r > 0.35 ? '#d97706' : '#16a34a';
  }

  function probBar(label, value, color) {
    return '<div style="margin-bottom:0.75rem;">' +
      '<div style="display:flex; justify-content:space-between; margin-bottom:0.3rem;">' +
        '<span style="font-size:0.82rem; font-weight:500;">' + label + '</span>' +
        '<span style="font-size:0.82rem; font-weight:600; color:' + color + ';">' +
          (value * 100).toFixed(1) + '%' +
        '</span>' +
      '</div>' +
      '<div class="progress-bar">' +
        '<div class="progress-fill" style="width:' + (value * 100) + '%; background:' + color + ';"></div>' +
      '</div>' +
    '</div>';
  }

  const html =
    // ── Classification result ──
    '<div class="card">' +
      '<div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:1.25rem;">' +
        '<div class="card-title" style="margin-bottom:0;">Prediction Result</div>' +
        '<span style="font-size:0.78rem; color:var(--muted);">Prediction ID #' + pred.prediction_id + '</span>' +
      '</div>' +

      '<div style="display:flex; align-items:center; gap:1.5rem; padding:1.25rem;' +
           'background:var(--bg); border-radius:10px; margin-bottom:1.5rem; border:1px solid var(--border);">' +
        '<div style="text-align:center; min-width:120px;">' +
          '<span class="badge ' + badgeMap[cls] + '" style="font-size:1rem; padding:0.5rem 1.25rem;">' +
            cls +
          '</span>' +
          '<div style="margin-top:0.5rem; font-size:0.75rem; color:var(--muted); line-height:1.3;">' +
            labelMap[cls] +
          '</div>' +
        '</div>' +
        '<div style="flex:1; border-left:1px solid var(--border); padding-left:1.5rem;">' +
          '<div style="font-size:0.8rem; color:var(--muted); margin-bottom:0.25rem;">Model confidence</div>' +
          '<div style="font-size:2rem; font-weight:700; color:' + colorMap[cls] + ';">' +
            (pred.confidence_score * 100).toFixed(1) + '%' +
          '</div>' +
        '</div>' +
      '</div>' +

      // Probability bars
      '<div class="card-title">Class Probabilities</div>' +
      probBar('CN — Cognitively Normal',        pred.probabilities.CN,  '#16a34a') +
      probBar('MCI — Mild Cognitive Impairment', pred.probabilities.MCI, '#d97706') +
      probBar("AD — Alzheimer's Disease",        pred.probabilities.AD,  '#dc2626') +
    '</div>' +

    // ── Brain metrics ──
    '<div class="card">' +
      '<div class="card-title">Brain Segmentation Metrics</div>' +
      '<div class="grid-3">' +
        metricCard('Hippocampus', pred.brain_metrics.hippocampus_volume, 'vol.', '#2563eb') +
        metricCard('Ventricles',  pred.brain_metrics.ventricle_volume,   'vol.', '#7c3aed') +
        metricCard('Cortical',    pred.brain_metrics.cortical_thickness,  'thick.', '#0891b2') +
      '</div>' +
    '</div>' +

    // ── Progression risk ──
    '<div class="card">' +
      '<div class="card-title">Progression Risk Assessment</div>' +
      '<div class="grid-3">' +
        riskCard('1-Year Risk', pred.progression_risk['1_year'], riskColor(pred.progression_risk['1_year'])) +
        riskCard('3-Year Risk', pred.progression_risk['3_year'], riskColor(pred.progression_risk['3_year'])) +
        riskCard('5-Year Risk', pred.progression_risk['5_year'], riskColor(pred.progression_risk['5_year'])) +
      '</div>' +
    '</div>' +

    // ── Heatmap ──
    (pred.heatmap_url ?
      '<div class="card">' +
        '<div class="card-title">Grad-CAM Explainability Heatmap</div>' +
        '<p style="font-size:0.82rem; color:var(--muted); margin-bottom:0.75rem;">' +
          'Highlighted regions show brain areas most influential in the prediction.' +
        '</p>' +
        '<img src="' + pred.heatmap_url + '" ' +
          'style="max-width:300px; border-radius:8px; border:1px solid var(--border);" ' +
          'alt="Grad-CAM heatmap"/>' +
      '</div>'
    : '') +

    // ── ScholAR button ──
    '<div class="card" style="background:linear-gradient(135deg,#faf5ff,#eff6ff);' +
         'border-color:#e9d5ff; text-align:center; padding:2rem;">' +
      '<div style="font-size:2rem; margin-bottom:0.75rem;">🔬</div>' +
      '<h3 style="font-size:1rem; font-weight:600; margin-bottom:0.5rem;">Activate ScholAR Agent</h3>' +
      '<p style="font-size:0.84rem; color:var(--muted); margin-bottom:1.25rem;">' +
        'Validate this prediction against PubMed, arXiv and Semantic Scholar research papers.' +
      '</p>' +
      '<button class="btn btn-secondary" ' +
        'onclick="runScholAR(' + pred.prediction_id + ')" ' +
        'style="padding:0.75rem 2rem; font-size:0.95rem;">' +
        '🔬 Run ScholAR Validation' +
      '</button>' +
    '</div>';

  document.getElementById('results-container').innerHTML = html;
}

function metricCard(label, value, unit, color) {
  return '<div class="risk-card">' +
    '<div style="font-size:1.6rem; font-weight:700; color:' + color + ';">' +
      (value !== null && value !== undefined ? value.toFixed(2) : '—') +
    '</div>' +
    '<div style="font-size:0.75rem; color:var(--muted); margin-top:0.25rem;">' +
      label + ' ' + unit +
    '</div>' +
  '</div>';
}

function riskCard(label, value, color) {
  return '<div class="risk-card">' +
    '<div class="risk-pct" style="color:' + color + ';">' +
      (value !== null && value !== undefined ? (value * 100).toFixed(1) + '%' : '—') +
    '</div>' +
    '<div class="risk-label">' + label + '</div>' +
  '</div>';
}

// ── ScholAR Agent ─────────────────────────────────────────────────────────────

async function runScholAR(predictionId) {
  const container = document.getElementById('scholar-container');
  if (!container) return;

  // Activate step 7 in pipeline
  if (typeof activateStep === 'function') activateStep(7);

  container.innerHTML =
    '<div class="card">' +
      '<div style="text-align:center; padding:2rem;">' +
        '<div style="font-size:2.5rem; margin-bottom:1rem; animation: spin 2s linear infinite; display:inline-block;">🔬</div>' +
        '<h3 style="font-weight:600; margin-bottom:0.5rem;">ScholAR Agent Active</h3>' +
        '<div id="scholar-status" style="color:var(--muted); font-size:0.85rem;">Generating research queries...</div>' +
      '</div>' +
    '</div>';

  const statusEl = document.getElementById('scholar-status');
  const steps = [
    'Searching PubMed database...',
    'Searching arXiv preprints...',
    'Searching Semantic Scholar...',
    'Ranking papers by relevance...',
    'Extracting key findings...',
    'Mapping biomarker evidence...',
    'Generating intelligence report...',
  ];

  let i = 0;
  const interval = setInterval(function() {
    if (statusEl && i < steps.length) {
      statusEl.textContent = steps[i++];
    }
  }, 1200);

  try {
    const report = await apiCall('/scholar/analyze', 'POST', { prediction_id: predictionId });
    clearInterval(interval);
    if (typeof allStepsDone === 'function') allStepsDone();
    displayScholarReport(report);
  } catch (e) {
    clearInterval(interval);
    if (container) {
      container.innerHTML =
        '<div class="alert alert-error">' +
          '<strong>ScholAR error:</strong> ' + e.message +
        '</div>';
    }
  }
}

// ── Display ScholAR Report ────────────────────────────────────────────────────

function displayScholarReport(report) {
  const container = document.getElementById('scholar-container');
  if (!container) return;

  function sectionTitle(text) {
    return '<div class="card-title" style="margin-top:1rem;">' + text + '</div>';
  }

  function paperCard(p) {
    return '<div class="paper-card">' +
      '<h4>' + (p.paper_title || 'Unknown title') + '</h4>' +
      (p.year ? '<div style="font-size:0.75rem; color:var(--muted); margin-bottom:0.4rem;">' + p.source + ' · ' + p.year + '</div>' : '') +
      '<p><strong>Methodology:</strong> ' + (p.methodology || 'Not specified') + '</p>' +
      '<p><strong>Key findings:</strong> ' + (p.key_findings || '—') + '</p>' +
      '<p><strong>Relevance:</strong> ' + (p.relevance_to_prediction || '—') + '</p>' +
      (p.url ? '<a href="' + p.url + '" target="_blank" ' +
        'style="font-size:0.78rem; color:var(--primary); text-decoration:none;">View paper →</a>' : '') +
    '</div>';
  }

  function listItems(arr) {
    if (!arr || !arr.length) return '<p style="color:var(--muted); font-size:0.85rem;">None identified</p>';
    return '<ul style="padding-left:1.2rem; font-size:0.83rem; line-height:2; color:var(--muted);">' +
      arr.map(function(item) { return '<li>' + item + '</li>'; }).join('') +
    '</ul>';
  }

  const html =
    '<div class="card">' +

      // Header
      '<div style="display:flex; align-items:center; gap:0.75rem; margin-bottom:1.5rem; ' +
           'padding-bottom:1rem; border-bottom:1px solid var(--border);">' +
        '<span style="font-size:1.5rem;">🔬</span>' +
        '<div>' +
          '<div style="font-size:1.05rem; font-weight:700; color:var(--secondary);">ScholAR Intelligence Report</div>' +
          '<div style="font-size:0.78rem; color:var(--muted);">Autonomous research validation agent</div>' +
        '</div>' +
      '</div>' +

      // Validated prediction
      '<div style="background:#faf5ff; border:1px solid #e9d5ff; border-radius:10px; ' +
           'padding:1rem; margin-bottom:1.5rem;">' +
        '<div style="font-size:0.8rem; font-weight:600; color:var(--secondary); ' +
             'text-transform:uppercase; letter-spacing:0.05em; margin-bottom:0.4rem;">Validated Prediction</div>' +
        '<p style="font-size:0.88rem;">' + (report.validated_prediction || '—') + '</p>' +
      '</div>' +

      // Research queries
      sectionTitle('Research Queries Generated (' + (report.research_queries || []).length + ')') +
      '<div style="display:flex; flex-wrap:wrap; gap:0.4rem; margin-bottom:1rem;">' +
        (report.research_queries || []).map(function(q) {
          return '<span style="background:var(--bg); border:1px solid var(--border); ' +
            'border-radius:999px; padding:0.2rem 0.65rem; font-size:0.73rem; color:var(--muted);">' +
            q + '</span>';
        }).join('') +
      '</div>' +

      // Supporting evidence
      sectionTitle('Supporting Evidence — ' + (report.supporting_evidence || []).length + ' Papers') +
      (report.supporting_evidence || []).map(paperCard).join('') +

      // Knowledge alignment
      sectionTitle('Knowledge Alignment') +
      '<div style="overflow-x:auto;">' +
        '<table style="margin-bottom:1rem;">' +
          '<thead><tr>' +
            '<th>Biomarker</th><th>Model Observation</th><th>Research Support</th>' +
          '</tr></thead>' +
          '<tbody>' +
            (report.knowledge_alignment || []).map(function(k) {
              return '<tr>' +
                '<td><strong>' + (k.biomarker || '—') + '</strong></td>' +
                '<td style="font-size:0.82rem;">' + (k.model_observation || '—') + '</td>' +
                '<td style="font-size:0.82rem; color:var(--muted);">' + (k.research_support || '—') + '</td>' +
              '</tr>';
            }).join('') +
          '</tbody>' +
        '</table>' +
      '</div>' +

      // Trends, Gaps, Contradictions
      '<div class="grid-2" style="margin-bottom:1rem;">' +
        '<div>' +
          sectionTitle('Identified Trends') +
          listItems(report.identified_trends) +
        '</div>' +
        '<div>' +
          sectionTitle('Research Gaps') +
          listItems(report.research_gaps) +
        '</div>' +
      '</div>' +

      (report.contradictions && report.contradictions.length ?
        sectionTitle('Contradictions Detected') + listItems(report.contradictions)
      : '') +

      // Explainability
      (report.explainability_validation ?
        sectionTitle('Explainability Validation') +
        '<p style="font-size:0.85rem; color:var(--muted); margin-bottom:1rem;">' +
          report.explainability_validation +
        '</p>'
      : '') +

      // Risk assessment
      sectionTitle('Risk Assessment') +
      '<div class="grid-3" style="margin-bottom:1.5rem;">' +
        Object.entries(report.risk_assessment || {}).map(function(entry) {
          return '<div class="risk-card">' +
            '<div class="risk-pct" style="font-size:1.4rem;">' + entry[1] + '</div>' +
            '<div class="risk-label">' + entry[0].replace(/_/g, ' ') + '</div>' +
          '</div>';
        }).join('') +
      '</div>' +

      // Clinical interpretation
      '<div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; ' +
           'padding:1rem; margin-bottom:1rem;">' +
        '<div style="font-size:0.8rem; font-weight:600; color:#166534; ' +
             'text-transform:uppercase; letter-spacing:0.05em; margin-bottom:0.5rem;">Clinical Interpretation</div>' +
        '<p style="font-size:0.88rem;">' + (report.clinical_interpretation || '—') + '</p>' +
      '</div>' +

      // Final recommendation
      '<div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:10px; ' +
           'padding:1rem; margin-bottom:1rem;">' +
        '<div style="font-size:0.8rem; font-weight:600; color:#1e40af; ' +
             'text-transform:uppercase; letter-spacing:0.05em; margin-bottom:0.5rem;">Final Recommendation</div>' +
        '<p style="font-size:0.88rem;">' + (report.final_recommendation || '—') + '</p>' +
      '</div>' +

      // Confidence reasoning
      '<div style="background:var(--bg); border-radius:10px; padding:1rem; ' +
           'border:1px solid var(--border);">' +
        '<div style="font-size:0.78rem; font-weight:600; color:var(--muted); ' +
             'text-transform:uppercase; letter-spacing:0.05em; margin-bottom:0.4rem;">Confidence Reasoning</div>' +
        '<p style="font-size:0.82rem; color:var(--muted);">' + (report.confidence_reasoning || '—') + '</p>' +
      '</div>' +

    '</div>';

  container.innerHTML = html;
  container.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// Override openPrediction on dashboard to show options
function openPrediction(id) {
  window.location.href = '/results/?patient=' + id;
}
function openHistory(id) {
  window.location.href = '/history/?patient=' + id;
}