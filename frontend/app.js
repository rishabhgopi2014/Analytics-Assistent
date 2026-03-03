/* ═══════════════════════════════════════════════════════════════ */
/*  Banking Analytics Assistant — Frontend Logic                  */
/* ═══════════════════════════════════════════════════════════════ */

const API = {
    login: '/api/login',
    logout: '/api/logout',
    health: '/api/health',
    dbStatus: '/api/db/status',
    query: '/api/query',
    execute: '/api/execute',
    audit: '/api/audit/logs',
    auditStats: '/api/audit/stats',
    schema: '/api/schema',
    samples: '/api/samples',
    personas: '/api/personas',
};

// ── State ───────────────────────────────────────────────────────

const state = {
    token: null,
    persona: null,
    displayName: null,
    canAccessPii: false,
    allowedOps: [],
    currentSQL: null,
    chartInstance: null,
    modalChartInstance: null,
    executionData: null, // Stores last [columns, rows]
    lastChartType: 'bar',
};

// Register Chart.js DataLabels Plugin
if (typeof ChartDataLabels !== 'undefined') {
    Chart.register(ChartDataLabels);
}


// ── DOM helpers ─────────────────────────────────────────────────

const $ = (id) => document.getElementById(id);
const show = (el) => { if (typeof el === 'string') el = $(el); if (el) el.style.display = ''; };
const hide = (el) => { if (typeof el === 'string') el = $(el); if (el) el.style.display = 'none'; };

function showToast(msg) {
    const t = $('toast');
    $('toastMessage').textContent = msg;
    t.classList.add('visible');
    setTimeout(() => t.classList.remove('visible'), 2600);
}


// ═══════════════════════════════════════════════════════════════
//  LOGIN
// ═══════════════════════════════════════════════════════════════

let selectedPersona = 'executive';

function selectLoginPersona(persona) {
    selectedPersona = persona;
    document.querySelectorAll('.login-persona-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.persona === persona);
    });
}

function togglePasswordVisibility() {
    const input = $('loginPassword');
    input.type = input.type === 'password' ? 'text' : 'password';
}

async function handleLogin() {
    const password = $('loginPassword').value.trim();
    if (!password) {
        showLoginError('Please enter your password.');
        return;
    }

    const btn = $('loginBtn');
    btn.disabled = true;
    btn.querySelector('span').textContent = 'Signing in...';
    hide('loginError');

    try {
        const res = await fetch(API.login, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ persona: selectedPersona, password }),
        });

        if (!res.ok) {
            const data = await res.json().catch(() => ({}));
            showLoginError(data.detail || 'Invalid credentials. Please try again.');
            return;
        }

        const data = await res.json();
        state.token = data.token;
        state.persona = data.persona;
        state.displayName = data.display_name;
        state.canAccessPii = data.can_access_pii;
        state.allowedOps = data.allowed_operations || [];

        // Store session
        sessionStorage.setItem('auth_token', data.token);
        sessionStorage.setItem('auth_persona', data.persona);
        sessionStorage.setItem('auth_display', data.display_name);
        sessionStorage.setItem('auth_pii', data.can_access_pii);
        sessionStorage.setItem('auth_ops', JSON.stringify(data.allowed_operations));

        enterDashboard();
    } catch (err) {
        showLoginError('Connection failed. Please ensure the server is running.');
    } finally {
        btn.disabled = false;
        btn.querySelector('span').textContent = 'Sign In';
    }
}

function showLoginError(msg) {
    $('loginErrorText').textContent = msg;
    show('loginError');
}

// Press Enter to login
document.addEventListener('DOMContentLoaded', () => {
    const pwInput = $('loginPassword');
    if (pwInput) {
        pwInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') handleLogin();
        });
    }
    // Check for existing session
    const savedToken = sessionStorage.getItem('auth_token');
    if (savedToken) {
        state.token = savedToken;
        state.persona = sessionStorage.getItem('auth_persona');
        state.displayName = sessionStorage.getItem('auth_display');
        state.canAccessPii = sessionStorage.getItem('auth_pii') === 'true';
        state.allowedOps = JSON.parse(sessionStorage.getItem('auth_ops') || '[]');
        enterDashboard();
    }
});


// ═══════════════════════════════════════════════════════════════
//  DASHBOARD ENTRY
// ═══════════════════════════════════════════════════════════════

function enterDashboard() {
    hide('loginPage');
    show('dashboardPage');

    // Update user badge
    const isAdmin = state.persona === 'db_admin';
    $('userAvatar').textContent = isAdmin ? 'A' : 'E';
    $('userName').textContent = state.displayName;
    $('userBadge').className = 'user-badge' + (isAdmin ? ' admin' : '');

    // Update persona indicator
    const pi = $('personaIndicator');
    if (isAdmin) {
        pi.className = 'persona-indicator admin';
        $('personaIndicatorText').textContent = 'DB Admin · Full CRUD';
    } else {
        pi.className = 'persona-indicator';
        $('personaIndicatorText').textContent = 'Executive · Read-Only';
    }

    // Render access rules
    renderAccessRules();

    // Load data
    loadSamples();
    checkHealthStatus();
    checkDbStatus();

    // Setup textarea counter
    const ta = $('queryInput');
    ta.addEventListener('input', () => {
        $('charCount').textContent = `${ta.value.length} / 2000`;
    });
}

function renderAccessRules() {
    const isAdmin = state.persona === 'db_admin';
    const card = $('accessRulesCard');
    const content = $('accessRulesContent');

    if (isAdmin) {
        card.style.borderColor = 'rgba(52,211,153,0.15)';
        card.style.background = 'rgba(52,211,153,0.04)';
        card.querySelector('.ar-header').style.color = 'var(--accent-emerald)';
        content.innerHTML = `
            <div class="ar-rule allowed"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> Full CRUD: SELECT, INSERT, UPDATE, DELETE</div>
            <div class="ar-rule allowed"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> DDL: CREATE, ALTER, DROP</div>
            <div class="ar-rule allowed"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> PII data access: Allowed</div>
            <div class="ar-rule allowed"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> Audit logs: Accessible</div>
        `;
    } else {
        content.innerHTML = `
            <div class="ar-rule allowed"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> SELECT queries only</div>
            <div class="ar-rule denied"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg> No INSERT, UPDATE, DELETE, DROP</div>
            <div class="ar-rule denied"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg> PII data: Masked</div>
            <div class="ar-rule denied"><svg class="ar-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg> Audit logs: Restricted</div>
        `;
    }
}


// ═══════════════════════════════════════════════════════════════
//  LOGOUT
// ═══════════════════════════════════════════════════════════════

async function handleLogout() {
    try {
        await authFetch(API.logout, { method: 'POST' });
    } catch { }
    sessionStorage.clear();
    state.token = null;
    state.persona = null;
    hide('dashboardPage');
    show('loginPage');
    $('loginPassword').value = '';
    hide('loginError');
}


// ═══════════════════════════════════════════════════════════════
//  AUTH FETCH WRAPPER
// ═══════════════════════════════════════════════════════════════

function authFetch(url, options = {}) {
    if (!options.headers) options.headers = {};
    if (state.token) {
        options.headers['Authorization'] = `Bearer ${state.token}`;
    }
    return fetch(url, options);
}


// ═══════════════════════════════════════════════════════════════
//  HEALTH & STATUS CHECKS
// ═══════════════════════════════════════════════════════════════

async function checkHealthStatus() {
    try {
        const res = await fetch(API.health);
        const data = await res.json();
        const badge = $('connectionStatus');
        badge.className = 'status-badge connected';
        badge.querySelector('.status-text').textContent = `${data.model} ready`;
    } catch {
        const badge = $('connectionStatus');
        badge.className = 'status-badge error';
        badge.querySelector('.status-text').textContent = 'Ollama offline';
    }
}

async function checkDbStatus() {
    const badge = $('dbStatus');
    try {
        const res = await authFetch(API.dbStatus);
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (data.connected) {
            badge.className = 'db-status-badge connected';
            $('dbStatusText').textContent = `DB: ${data.table_count || 0} tables`;
        } else {
            badge.className = 'db-status-badge offline';
            $('dbStatusText').textContent = 'DB: Offline';
        }
    } catch {
        badge.className = 'db-status-badge offline';
        $('dbStatusText').textContent = 'DB: Offline';
    }
}


// ═══════════════════════════════════════════════════════════════
//  SAMPLE QUERIES
// ═══════════════════════════════════════════════════════════════

async function loadSamples() {
    try {
        const res = await fetch(API.samples);
        const data = await res.json();
        const samples = data[state.persona] || data['executive'] || [];
        const grid = $('samplesGrid');
        grid.innerHTML = '';
        samples.forEach(q => {
            const chip = document.createElement('button');
            chip.className = 'sample-chip';
            chip.textContent = q;
            chip.onclick = () => {
                $('queryInput').value = q;
                $('charCount').textContent = `${q.length} / 2000`;
            };
            grid.appendChild(chip);
        });
    } catch { }
}


// ═══════════════════════════════════════════════════════════════
//  SQL GENERATION
// ═══════════════════════════════════════════════════════════════

async function submitQuery() {
    const prompt = $('queryInput').value.trim();
    if (!prompt) { showToast('Please enter a query.'); return; }
    if (prompt.length < 3) { showToast('Query too short.'); return; }

    // Show loading with dynamic text
    hide('outputEmpty'); hide('outputResult'); hide('outputError'); hide('outputControls');
    show('outputLoading');

    const loadingMessages = [
        "Generating SQL with Mistral AI...",
        "Validating against persona rules & governance...",
        "Optimizing query for PostgreSQL...",
        "This is a complex query, almost there...",
        "Still processing, thank you for your patience..."
    ];
    let msgIndex = 0;
    const loadingText = document.querySelector('.loading-text');
    const loadingInterval = setInterval(() => {
        msgIndex = (msgIndex + 1) % loadingMessages.length;
        if (loadingText) loadingText.textContent = loadingMessages[msgIndex];
    }, 10000);

    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 120000); // 2 min timeout

        const res = await authFetch(API.query, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt }),
            signal: controller.signal
        });

        clearTimeout(timeoutId);
        clearInterval(loadingInterval);
        if (loadingText) loadingText.textContent = loadingMessages[0];

        if (res.status === 401) {
            handleLogout();
            showToast('Session expired. Please sign in again.');
            return;
        }

        const data = await res.json();
        hide('outputLoading');

        if (data.status === 'denied') {
            displayDenied(data);
        } else if (data.error && !data.sql) {
            displayError(data);
        } else {
            displayResult(data);
        }
    } catch (err) {
        hide('outputLoading');
        displayError({ error: err.message || 'Network error. Please try again.' });
    }
}

function displayResult(data) {
    state.currentSQL = data.sql;
    show('outputResult'); show('outputControls');
    hide('outputEmpty'); hide('outputError'); hide('executionResults');

    // Status bar
    $('resultStatusValue').textContent = 'Success';
    $('resultStatusValue').className = 'status-value success';
    $('resultQueryType').textContent = data.query_type || '—';
    $('resultTables').textContent = (data.tables_accessed || []).join(', ') || '—';
    $('resultTime').textContent = data.execution_time_ms ? `${data.execution_time_ms}ms` : '—';

    // SQL code with syntax highlighting
    $('sqlCode').innerHTML = highlightSQL(data.sql);

    // Badges
    const badges = $('sqlBadges');
    badges.innerHTML = '';
    if (data.query_type) {
        const b = document.createElement('span');
        b.className = `sql-badge type-${data.query_type.toLowerCase()}`;
        b.textContent = data.query_type;
        badges.appendChild(b);
    }
    (data.tables_accessed || []).forEach(t => {
        const b = document.createElement('span');
        b.className = 'sql-badge table-badge';
        b.textContent = t;
        badges.appendChild(b);
    });

    // Chart recommendation UI
    const chartMapping = {
        line_chart: 'line', bar_chart: 'bar', pie_chart: 'pie',
        heatmap: 'polarArea', kpi_card: 'bar', table: 'bar'
    };
    state.lastChartType = chartMapping[data.chart_type] || 'bar';

    // Update recommendation badge and placeholder
    const recText = (data.chart_type || 'Table').replace('_', ' ');
    $('vizRecType').textContent = recText;
    if ($('vizRecTypePlaceholder')) $('vizRecTypePlaceholder').textContent = recText;

    // Pre-select the recommended button
    document.querySelectorAll('.chart-type-btn').forEach(btn => {
        btn.classList.toggle('recommended', btn.dataset.chart === state.lastChartType);
    });

    // Explanation
    if (data.explanation) {
        show('explanationSection');
        $('explanationText').textContent = data.explanation;
    } else {
        hide('explanationSection');
    }
}

function displayDenied(data) {
    show('outputError');
    hide('outputEmpty'); hide('outputResult'); hide('outputControls');

    const errDiv = $('outputError');
    errDiv.className = 'output-error denied';
    $('errorTitle').textContent = '⛔ Access Denied';
    $('errorMessage').textContent = data.error;
}

function displayError(data) {
    show('outputError');
    hide('outputEmpty'); hide('outputResult'); hide('outputControls');

    const errDiv = $('outputError');
    errDiv.className = 'output-error';
    $('errorTitle').textContent = 'Error';
    $('errorMessage').textContent = data.error;
}


// ═══════════════════════════════════════════════════════════════
//  SQL EXECUTION
// ═══════════════════════════════════════════════════════════════

async function executeSQL() {
    if (!state.currentSQL) { showToast('No SQL to execute.'); return; }

    const execBtn = $('btnExecute');
    execBtn.disabled = true;
    execBtn.querySelector('svg').style.display = 'none';

    try {
        const res = await authFetch(API.execute, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql: state.currentSQL }),
        });

        if (res.status === 401) {
            handleLogout();
            return;
        }

        const data = await res.json();
        displayExecutionResults(data);
    } catch (err) {
        show('executionResults');
        show('execError');
        $('execErrorText').textContent = err.message;
    } finally {
        execBtn.disabled = false;
        execBtn.querySelector('svg').style.display = '';
    }
}

function displayExecutionResults(data) {
    show('executionResults');
    hide('governanceNotice'); hide('dmlMessage');
    hide('resultsTableWrapper'); hide('execError');

    if (data.error || data.success === false) {
        show('execError');
        $('execErrorText').textContent = data.error;
        return;
    }

    $('execRowCount').textContent = `${data.row_count ?? 0} rows`;
    $('execTime').textContent = data.execution_time_ms ? `${data.execution_time_ms}ms` : '';

    // Governance notice
    if (data.governance) {
        show('governanceNotice');
        let msg = data.governance.message || 'Data governance applied.';
        $('governanceMessage').textContent = msg;
    }

    // DML success
    if (data.message) {
        show('dmlMessage');
        $('dmlMessageText').textContent = data.message;
        return;
    }

    // Table results
    if (data.columns && data.rows && data.rows.length > 0) {
        show('resultsTableWrapper');
        renderTable(data.columns, data.rows);

        // Save for charting
        state.executionData = { columns: data.columns, rows: data.rows };
        hide('chartPlaceholder');
        show('chartContainer');
        renderChart();
    } else {
        hide('chartContainer');
        show('chartPlaceholder');
        state.executionData = null;
    }
}

// ── Charting Logic ──

function renderChart(customType = null) {
    if (!state.executionData || !state.executionData.rows.length) return;

    const { columns, rows } = state.executionData;
    const ctx = $('vizChart').getContext('2d');

    // Destroy previous instance
    if (state.chartInstance) {
        state.chartInstance.destroy();
    }

    // Determine type: use custom, or recommended from generator, or default to bar
    const type = customType || state.lastChartType || 'bar';
    state.lastChartType = type;

    // Update buttons
    document.querySelectorAll('.chart-type-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.chart === type);
    });

    // Auto-map data: 
    // Usually columns[0] is label. Find all numeric columns for multiple datasets.
    let labels = rows.map(r => String(r[columns[0]] || ''));

    // Smart Labels: Convert month numbers to names if detected
    if (columns[0].toLowerCase().includes('month') && rows.some(r => typeof r[columns[0]] === 'number')) {
        const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        labels = rows.map(r => {
            const m = parseInt(r[columns[0]]);
            return (m >= 1 && m <= 12) ? monthNames[m - 1] : m;
        });
    }

    // Improved numeric detection: exclude administrative columns like 'year', 'id', 'month_num'
    const excludeList = ['year', 'id', 'month_num', 'customer_id', 'branch_id', 'account_id'];
    const numericCols = columns.filter((col, idx) => {
        if (idx === 0) return false;
        const isNumeric = rows.some(r => typeof r[col] === 'number' && r[col] !== null);
        const isAdministrative = excludeList.some(ex => col.toLowerCase().includes(ex));
        return isNumeric && !isAdministrative;
    });

    // If we excluded everything, fallback to the first numeric column found
    let valCols = numericCols;
    if (valCols.length === 0) {
        const firstNum = columns.find((c, i) => i > 0 && rows.some(r => typeof r[c] === 'number'));
        valCols = firstNum ? [firstNum] : (columns.length > 1 ? [columns[1]] : []);
    }

    // Pie/Donut/Polar: Only show ONE dataset (the most important one) to avoid mess
    const isSingleDatasetType = ['pie', 'doughnut', 'polarArea'].includes(type);
    if (isSingleDatasetType && valCols.length > 1) {
        valCols = [valCols[valCols.length - 1]]; // Usually the last column is the metric (SUM/AVG)
    }

    const datasets = valCols.map((col, idx) => {
        const isPie = ['pie', 'doughnut', 'polarArea'].includes(type);
        return {
            label: col.replace(/_/g, ' ').toUpperCase(),
            data: rows.map(r => r[col]),
            backgroundColor: isPie ? getChartColors(0, true) : getChartColors(idx, false),
            borderColor: type === 'line' ? getChartColors(idx, false) : 'rgba(255,255,255,0.2)',
            borderWidth: type === 'line' ? 3 : 1,
            tension: 0.4,
            fill: type === 'line' ? (idx === 0) : true,
            pointRadius: type === 'line' ? 4 : 0
        };
    });

    const options = {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 800, easing: 'easeOutQuart' },
        plugins: {
            legend: {
                display: true,
                position: 'bottom',
                labels: { color: '#8b8fa3', font: { family: 'Inter', size: 11, weight: '600' }, padding: 15 }
            },
            tooltip: {
                backgroundColor: '#181b2a',
                titleColor: '#f0f1f5',
                bodyColor: '#8b8fa3',
                borderColor: 'rgba(255,255,255,0.1)',
                borderWidth: 1,
                padding: 12,
                cornerRadius: 8,
                callbacks: {
                    label: function (context) {
                        let label = context.dataset.label || '';
                        if (label) label += ': ';
                        if (context.parsed.y !== undefined) label += context.parsed.y.toLocaleString();
                        else if (context.parsed !== undefined) label += context.parsed.toLocaleString();
                        return label;
                    }
                }
            }
        },
        scales: (type === 'pie' || type === 'doughnut' || type === 'polarArea' || type === 'radar') ? {} : {
            y: {
                beginAtZero: true,
                title: {
                    display: true,
                    text: valCols[0].replace(/_/g, ' ').toUpperCase(),
                    color: '#8b8fa3',
                    font: { size: 11, weight: '700', family: 'Inter' },
                    padding: { bottom: 10 }
                },
                grid: { color: 'rgba(255,255,255,0.05)', drawBorder: false },
                ticks: {
                    color: '#8b8fa3',
                    font: { size: 10 },
                    callback: function (value) {
                        if (Math.abs(value) >= 1000000) return (value / 1000000).toFixed(1) + 'M';
                        if (Math.abs(value) >= 1000) return (value / 1000).toFixed(1) + 'K';
                        return value;
                    }
                }
            },
            x: {
                title: {
                    display: true,
                    text: columns[0].replace(/_/g, ' ').toUpperCase(),
                    color: '#8b8fa3',
                    font: { size: 11, weight: '700', family: 'Inter' },
                    padding: { top: 10 }
                },
                grid: { display: false },
                ticks: { color: '#8b8fa3', font: { size: 10 } }
            }
        }
    };

    let finalChartType = type;
    if (type === 'horizontalBar') {
        finalChartType = 'bar';
        options.indexAxis = 'y';
    }

    // Performance & Clarity: Limit labels if too many
    if (labels.length > 15) {
        options.scales = options.scales || {};
        if (options.scales.x) options.scales.x.ticks = { ...options.scales.x.ticks, maxRotation: 45, minRotation: 45 };
    }

    state.chartInstance = new Chart(ctx, {
        type: finalChartType,
        data: { labels, datasets },
        options: options
    });

    // Update info
    $('chartInfoTitle').textContent = `${type.charAt(0).toUpperCase() + type.slice(1)} View`;
    $('chartInfoDesc').textContent = `Visualizing ${rows.length} records`;
}

function switchChart(type) {
    if (!state.executionData) {
        showToast('Execute a query first to visualize data.');
        return;
    }
    renderChart(type);
}

function getChartColors(index, multi = false) {
    const palette = [
        '#818cf8', '#34d399', '#fbbf24', '#22d3ee', '#a78bfa', '#fb7185', '#60a5fa', '#f43f5e', '#8b5cf6'
    ];
    if (multi) return palette;
    return palette[index % palette.length];
}

// ── Expanded Chart Modal Logic ──

function expandChart() {
    if (!state.executionData) {
        showToast('Execute a query first to visualize.');
        return;
    }

    show('chartModal');

    // Small delay to ensure modal is visible and canvas has dimensions
    setTimeout(() => {
        const { columns, rows } = state.executionData;
        const type = state.lastChartType || 'bar';

        $('modalChartTitle').textContent = `${type.charAt(0).toUpperCase() + type.slice(1)} Analysis`;
        $('modalChartDesc').textContent = `Full view of ${rows.length} records`;

        const ctx = $('expandedChart').getContext('2d');
        if (state.modalChartInstance) state.modalChartInstance.destroy();

        // Labels mapping
        let labels = rows.map(r => String(r[columns[0]] || ''));
        if (columns[0].toLowerCase().includes('month') && rows.some(r => typeof r[columns[0]] === 'number')) {
            const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
            labels = rows.map(r => {
                const m = parseInt(r[columns[0]]);
                return (m >= 1 && m <= 12) ? monthNames[m - 1] : m;
            });
        }

        // Use the same refined exclusion logic as renderChart
        const excludeList = ['year', 'id', 'month_num', 'customer_id', 'branch_id', 'account_id'];
        const numericCols = columns.filter((col, idx) => {
            if (idx === 0) return false;
            const isNumeric = rows.some(r => typeof r[col] === 'number' && r[col] !== null);
            const isAdministrative = excludeList.some(ex => col.toLowerCase().includes(ex));
            return isNumeric && !isAdministrative;
        });

        let finalValCols = numericCols.length > 0 ? numericCols : (columns.length > 1 ? [columns[1]] : []);
        const isSingleDatasetType = ['pie', 'doughnut', 'polarArea'].includes(type);
        if (isSingleDatasetType && finalValCols.length > 1) {
            finalValCols = [finalValCols[finalValCols.length - 1]];
        }

        const datasets = finalValCols.map((col, idx) => {
            const isPie = ['pie', 'doughnut', 'polarArea'].includes(type);
            return {
                label: col.replace(/_/g, ' ').toUpperCase(),
                data: rows.map(r => r[col]),
                backgroundColor: isPie ? getChartColors(0, true) : getChartColors(idx, false),
                borderColor: type === 'line' ? getChartColors(idx, false) : 'rgba(255,255,255,0.2)',
                borderWidth: type === 'line' ? 4 : 1,
                tension: 0.4,
                pointRadius: type === 'line' ? 6 : 0,
                pointHoverRadius: 8,
                fill: type === 'line' ? (idx === 0) : true,
                backgroundColor: type === 'line' ?
                    (idx === 0 ? 'rgba(129, 140, 248, 0.15)' : 'transparent') :
                    getChartColors(idx, isPie)
            };
        });

        let chartType = type;
        let extraOptions = {};
        if (type === 'horizontalBar') {
            chartType = 'bar';
            extraOptions.indexAxis = 'y';
        }

        state.modalChartInstance = new Chart(ctx, {
            type: chartType,
            data: { labels, datasets },
            options: {
                ...extraOptions,
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#f0f1f5', font: { size: 12, weight: '600' } } },
                    title: { display: false },
                    datalabels: {
                        color: '#f0f1f5',
                        anchor: 'end',
                        align: 'top',
                        offset: 4,
                        font: { weight: 'bold', size: 11 },
                        formatter: (value) => {
                            if (value >= 1000000) return (value / 1000000).toFixed(1) + 'M';
                            if (value >= 1000) return (value / 1000).toFixed(1) + 'K';
                            return value.toLocaleString();
                        },
                        display: (context) => context.dataset.data[context.dataIndex] > 0 // hide if zero
                    }
                },
                scales: (isSingleDatasetType || type === 'radar') ? {} : {
                    y: {
                        beginAtZero: true,
                        title: { display: true, text: finalValCols[0].replace(/_/g, ' ').toUpperCase(), color: '#f0f1f5', font: { size: 12, weight: '700' } },
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: {
                            color: '#8b8fa3',
                            callback: function (value) {
                                if (Math.abs(value) >= 1000000) return (value / 1000000).toFixed(1) + 'M';
                                if (Math.abs(value) >= 1000) return (value / 1000).toFixed(1) + 'K';
                                return value;
                            }
                        }
                    },
                    x: {
                        title: { display: true, text: columns[0].replace(/_/g, ' ').toUpperCase(), color: '#f0f1f5', font: { size: 12, weight: '700' } },
                        grid: { display: false },
                        ticks: { color: '#8b8fa3' }
                    }
                }
            }
        });
    }, 50);
}

function closeChartModal() {
    hide('chartModal');
    if (state.modalChartInstance) {
        state.modalChartInstance.destroy();
        state.modalChartInstance = null;
    }
}

function downloadChart() {
    const canvas = state.modalChartInstance ? $('expandedChart') : $('vizChart');
    const link = document.createElement('a');
    link.download = `banking_analytics_${state.lastChartType}_${Date.now()}.png`;
    link.href = canvas.toDataURL('image/png', 1.0);
    link.click();
}

function renderTable(columns, rows) {
    const head = $('resultsHead');
    const body = $('resultsBody');
    head.innerHTML = '';
    body.innerHTML = '';

    // Header
    const tr = document.createElement('tr');
    columns.forEach(col => {
        const th = document.createElement('th');
        th.textContent = col;
        tr.appendChild(th);
    });
    head.appendChild(tr);

    // Rows
    rows.forEach(row => {
        const rtr = document.createElement('tr');
        columns.forEach(col => {
            const td = document.createElement('td');
            const val = row[col];
            if (val === null || val === undefined) {
                td.textContent = 'NULL';
                td.className = 'null-val';
            } else if (typeof val === 'string' && val.includes('****')) {
                td.textContent = val;
                td.className = 'masked-val';
            } else if (typeof val === 'number') {
                td.textContent = val.toLocaleString();
                td.className = 'num-val';
            } else {
                td.textContent = String(val);
            }
            rtr.appendChild(td);
        });
        body.appendChild(rtr);
    });
}


// ═══════════════════════════════════════════════════════════════
//  COPY SQL
// ═══════════════════════════════════════════════════════════════

async function copySQL() {
    if (!state.currentSQL) return;
    try {
        await navigator.clipboard.writeText(state.currentSQL);
        showToast('SQL copied to clipboard');
    } catch {
        showToast('Copy failed');
    }
}


// ═══════════════════════════════════════════════════════════════
//  SQL SYNTAX HIGHLIGHTING
// ═══════════════════════════════════════════════════════════════

function highlightSQL(sql) {
    if (!sql) return '';
    let s = escapeHtml(sql);

    // Keywords
    const keywords = [
        'SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER',
        'ON', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL', 'AS', 'ORDER', 'BY',
        'GROUP', 'HAVING', 'LIMIT', 'OFFSET', 'INSERT', 'INTO', 'VALUES',
        'UPDATE', 'SET', 'DELETE', 'CREATE', 'TABLE', 'INDEX', 'ALTER',
        'DROP', 'TRUNCATE', 'DISTINCT', 'BETWEEN', 'LIKE', 'EXISTS',
        'UNION', 'ALL', 'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'ASC', 'DESC',
        'WITH', 'RECURSIVE', 'OVER', 'PARTITION', 'ROW_NUMBER', 'RANK',
        'DEFAULT', 'PRIMARY', 'KEY', 'FOREIGN', 'REFERENCES', 'CASCADE',
    ];
    keywords.forEach(kw => {
        const re = new RegExp(`\\b(${kw})\\b`, 'gi');
        s = s.replace(re, '<span class="sql-keyword">$1</span>');
    });

    // Functions
    const funcs = ['COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'COALESCE', 'CAST', 'EXTRACT',
        'DATE_TRUNC', 'NOW', 'LOWER', 'UPPER', 'TRIM', 'LENGTH', 'SUBSTRING',
        'TO_CHAR', 'TO_DATE', 'ROUND', 'ABS', 'CONCAT'];
    funcs.forEach(fn => {
        const re = new RegExp(`\\b(${fn})\\s*\\(`, 'gi');
        s = s.replace(re, '<span class="sql-function">$1</span>(');
    });

    // Strings
    s = s.replace(/'([^']*)'/g, '<span class="sql-string">\'$1\'</span>');

    // Numbers
    s = s.replace(/\b(\d+\.?\d*)\b/g, '<span class="sql-number">$1</span>');

    return s;
}

function escapeHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}


// ═══════════════════════════════════════════════════════════════
//  AUDIT PANEL
// ═══════════════════════════════════════════════════════════════

function toggleAuditPanel() {
    const panel = $('auditPanel');
    const overlay = $('overlay');
    if (panel.classList.contains('open')) {
        closeAllPanels();
    } else {
        closeAllPanels();
        panel.classList.add('open');
        overlay.classList.add('active');
        loadAuditData();
    }
}

async function loadAuditData() {
    try {
        // Stats
        const statsRes = await authFetch(API.auditStats);
        if (statsRes.ok) {
            const stats = await statsRes.json();
            $('auditStats').innerHTML = `
                <div class="audit-stat-card"><div class="stat-val" style="color:var(--accent-indigo)">${stats.total || 0}</div><div class="stat-label">Total</div></div>
                <div class="audit-stat-card"><div class="stat-val" style="color:var(--accent-emerald)">${stats.by_status?.Success || 0}</div><div class="stat-label">Success</div></div>
                <div class="audit-stat-card"><div class="stat-val" style="color:var(--accent-rose)">${stats.by_status?.Denied || 0}</div><div class="stat-label">Denied</div></div>
            `;
        }

        // Logs
        const logsRes = await authFetch(API.audit);
        if (logsRes.ok) {
            const data = await logsRes.json();
            const list = $('auditList');
            list.innerHTML = '';
            (data.logs || []).forEach(log => {
                const div = document.createElement('div');
                div.className = 'audit-entry';
                div.innerHTML = `
                    <div class="ae-persona">${log.user_persona || '—'}</div>
                    <div class="ae-prompt">${escapeHtml(log.user_prompt || '—')}</div>
                    <span class="ae-status s-${(log.status || '').toLowerCase()}">${log.status || '—'}</span>
                `;
                list.appendChild(div);
            });
            if (!data.logs?.length) {
                list.innerHTML = '<p style="text-align:center;color:var(--text-muted);padding:40px 0;">No audit entries yet.</p>';
            }
        }
    } catch { }
}


// ═══════════════════════════════════════════════════════════════
//  SCHEMA PANEL
// ═══════════════════════════════════════════════════════════════

function toggleSchemaPanel() {
    const panel = $('schemaPanel');
    const overlay = $('overlay');
    if (panel.classList.contains('open')) {
        closeAllPanels();
    } else {
        closeAllPanels();
        panel.classList.add('open');
        overlay.classList.add('active');
        loadSchemaData();
    }
}

async function loadSchemaData() {
    try {
        const res = await authFetch(API.schema);
        if (!res.ok) return;
        const data = await res.json();
        const content = $('schemaContent');
        content.innerHTML = '';

        (data.tables || []).forEach(t => {
            const card = document.createElement('div');
            card.className = 'schema-table-card';
            card.innerHTML = `<div class="st-name">${t.name}</div><div class="st-desc">${t.description}</div>`;
            content.appendChild(card);
        });

        // PII columns
        if (data.pii_columns) {
            Object.entries(data.pii_columns).forEach(([table, cols]) => {
                const div = document.createElement('div');
                div.className = 'pii-columns-badge';
                div.innerHTML = `
                    <div class="pii-title">🔒 PII Columns in "${table}"</div>
                    <div class="pii-cols">${cols.join(', ')}</div>
                `;
                content.appendChild(div);
            });
        }
    } catch { }
}


// ═══════════════════════════════════════════════════════════════
//  PANEL UTILS
// ═══════════════════════════════════════════════════════════════

function closeAllPanels() {
    document.querySelectorAll('.slide-panel').forEach(p => p.classList.remove('open'));
    $('overlay').classList.remove('active');
}
