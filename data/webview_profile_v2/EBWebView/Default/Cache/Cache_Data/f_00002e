/**
 * Browser-Use Section — Self-Healing Config Dashboard
 * Affiche le statut SDK, l'historique des healings et permet de déclencher un heal manuel.
 */

class BrowserUseSection {
    constructor(container) {
        this.container = container;
        this.refreshInterval = null;
        this._initialized = false;
        this._siteFilter = '';
        this._listeners = [];
    }

    // -------------------------------------------------------------------------
    // Lifecycle
    // -------------------------------------------------------------------------

    async init() {
        this.render();
        this.setupEventListeners();
        await this.loadData();
        this.setupAutoRefresh();
        this._initialized = true;
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
        for (const { el, type, fn } of this._listeners) {
            el.removeEventListener(type, fn);
        }
        this._listeners = [];
    }

    _on(el, type, fn) {
        if (!el) return;
        el.addEventListener(type, fn);
        this._listeners.push({ el, type, fn });
    }

    // -------------------------------------------------------------------------
    // Skeleton render
    // -------------------------------------------------------------------------

    render() {
        this.container.innerHTML = `
            <style>
                .bu-compact-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    margin-bottom: 1rem;
                    border-bottom: 1px solid var(--border-color, #eaeaea);
                    padding-bottom: 0.5rem;
                }
                .bu-status-inline {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 1rem;
                    align-items: center;
                    background: var(--bg-secondary, #1e1e2e);
                    padding: 0.75rem 1rem;
                    border-radius: 6px;
                    border: 1px solid var(--border-color, #333);
                    font-size: 0.9rem;
                    color: var(--text-primary, #e2e8f0);
                }
                .bu-status-item {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                }
                .bu-status-item:not(:last-child) {
                    border-right: 1px solid var(--border-color, #ccc);
                    padding-right: 1rem;
                }
                .bu-form-compact {
                    display: grid;
                    grid-template-columns: 2fr 2fr 2fr 1.5fr auto;
                    gap: 0.75rem;
                    align-items: end;
                }
                .bu-form-compact .form-group {
                    margin-bottom: 0;
                }
                .bu-form-compact label {
                    font-size: 0.8rem;
                    margin-bottom: 0.25rem;
                }
                .bu-form-compact input {
                    font-size: 0.85rem;
                    padding: 0.4rem 0.5rem;
                }
                .bu-form-compact .btn-primary {
                    padding: 0.4rem 1rem;
                    height: 32px;
                    white-space: nowrap;
                }
                @media (max-width: 900px) {
                    .bu-form-compact {
                        grid-template-columns: 1fr;
                    }
                    .bu-status-item:not(:last-child) {
                        border-right: none;
                        padding-right: 0;
                    }
                    .bu-two-cols {
                        grid-template-columns: 1fr !important;
                    }
                }
            </style>
            <div class="browser-use-section">

                <!-- Header & Status Inline -->
                <div class="section-card" id="bu-status-card" style="margin-bottom: 1rem; padding-bottom: 1rem;">
                    <div class="bu-compact-header">
                        <h3 style="margin:0;">🧬 Browser-Use — Self-Healing</h3>
                        <button class="btn-secondary btn-sm" id="bu-refresh-btn" title="Rafraîchir" style="padding: 0.25rem 0.75rem; font-size: 0.85rem;">
                            🔄 Rafraîchir
                        </button>
                    </div>
                    <div id="bu-status-body" class="bu-status-inline">
                        <div class="loading-placeholder">Chargement du statut…</div>
                    </div>
                </div>

                <!-- Manual Heal Form -->
                <div class="section-card" style="margin-bottom: 1rem;">
                    <div class="section-header" style="margin-bottom: 0.75rem;">
                        <h4 style="margin:0; font-size:1rem;">🛠️ Heal Manuel</h4>
                    </div>
                    <form id="bu-heal-form" class="bu-form-compact" autocomplete="off">
                        <div class="form-group">
                            <label for="bu-url">URL du site</label>
                            <input type="url" id="bu-url" name="url" class="form-control"
                                   placeholder="https://example.com/checkout" required>
                        </div>
                        <div class="form-group">
                            <label for="bu-selector">Sélecteur CSS cible</label>
                            <input type="text" id="bu-selector" name="selector" class="form-control"
                                   placeholder="#email, .btn-submit" required>
                        </div>
                        <div class="form-group">
                            <label for="bu-description">Action</label>
                            <input type="text" id="bu-description" name="description" class="form-control"
                                   placeholder="Remplir email">
                        </div>
                        <div class="form-group">
                            <label for="bu-site">ID Site</label>
                            <input type="text" id="bu-site" name="site" class="form-control"
                                   placeholder="otto-models">
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn-primary" id="bu-heal-submit">
                                ⚡ Heal
                            </button>
                        </div>
                    </form>
                    <div id="bu-heal-result" style="display:none; margin-top:0.75rem;"></div>
                </div>

                <div class="bu-two-cols" style="display: grid; grid-template-columns: 2fr 1fr; gap: 1rem;">
                    <!-- History Table -->
                    <div class="section-card" style="margin-bottom: 0;">
                        <div class="section-header" style="margin-bottom: 0.5rem; padding-bottom: 0.5rem; border-bottom: 1px solid var(--border-color, #eaeaea);">
                            <h4 style="margin:0; font-size:1rem;">📋 Historique</h4>
                            <div class="header-actions">
                                <input type="text" id="bu-site-filter" class="form-control form-control-sm"
                                       placeholder="Filtrer..." style="width:120px; font-size: 0.8rem; padding: 0.2rem 0.5rem; height: 28px;">
                            </div>
                        </div>
                        <div id="bu-history-body" style="font-size: 0.85rem;">
                            <div class="loading-placeholder">Chargement…</div>
                        </div>
                    </div>

                    <!-- Per-site Report -->
                    <div class="section-card" style="margin-bottom: 0;">
                        <div class="section-header" style="margin-bottom: 0.5rem; padding-bottom: 0.5rem; border-bottom: 1px solid var(--border-color, #eaeaea);">
                            <h4 style="margin:0; font-size:1rem;">📊 Par Site</h4>
                        </div>
                        <div id="bu-bysite-body" style="font-size: 0.85rem;">
                            <div class="loading-placeholder">Chargement…</div>
                        </div>
                    </div>
                </div>

            </div>
        `;
    }

    // -------------------------------------------------------------------------
    // Data loading
    // -------------------------------------------------------------------------

    async loadData() {
        await Promise.all([
            this.loadStatus(),
            this.loadHistory()
        ]);
    }

    async loadStatus() {
        try {
            const data = await window.dashboardAPI.get('/api/browser-use/status');
            this.renderStatus(data);
        } catch (err) {
            const el = document.getElementById('bu-status-body');
            if (el) el.innerHTML = `<div class="alert alert-danger">Erreur chargement statut: ${this.escapeHtml(String(err))}</div>`;
        }
    }

    async loadHistory() {
        try {
            const params = this._siteFilter ? `?site=${encodeURIComponent(this._siteFilter)}` : '';
            const data = await window.dashboardAPI.get(`/api/browser-use/history${params}`);
            const healings = Array.isArray(data) ? data : (data.healings || []);
            this.renderHistory(healings);
            this.renderBySite(healings);
        } catch (err) {
            const el = document.getElementById('bu-history-body');
            if (el) el.innerHTML = `<div class="alert alert-danger">Erreur chargement historique: ${this.escapeHtml(String(err))}</div>`;
        }
    }

    // -------------------------------------------------------------------------
    // Render: Status card
    // -------------------------------------------------------------------------

    renderStatus(data) {
        const el = document.getElementById('bu-status-body');
        if (!el) return;

        const available = data.available;
        const llmReady = data.llm_configured !== false;

        let badgeClass, badgeLabel;
        let installCmd = null;

        if (!available) {
            badgeClass = 'badge badge-danger';
            if (data.browser_use_sdk === false && (!data.langchain_sdks || !Object.values(data.langchain_sdks).some(v => v))) {
                badgeLabel = 'SDKs manquants';
                installCmd = 'pip install browser-use langchain-anthropic';
            } else if (data.browser_use_sdk === false) {
                badgeLabel = 'SDK browser-use manquant';
                installCmd = 'pip install browser-use';
            } else if (!data.langchain_sdks || !Object.values(data.langchain_sdks).some(v => v)) {
                badgeLabel = 'Provider LangChain manquant';
                installCmd = 'pip install langchain-anthropic';
            } else {
                badgeLabel = 'AI Assistant indisponible';
            }
        } else if (!llmReady) {
            badgeClass = 'badge badge-warning';
            badgeLabel = 'LLM non configuré';
        } else {
            badgeClass = 'badge badge-success';
            badgeLabel = 'Disponible';
        }

        const provider = data.provider || '—';
        const cacheCount = data.cache_count ?? data.healings_cached ?? '—';
        const historyTotal = data.history_total ?? data.total_healings ?? '—';

        let html = `
            <div class="bu-status-item">
                <span style="font-size:1.1rem;" title="Statut">🧬</span>
                <span class="${badgeClass}" style="font-size: 0.8rem;">${badgeLabel}</span>
            </div>`;

        if (installCmd) {
            html += `
            <div class="bu-status-item">
                <span style="font-size:1.1rem; color:var(--text-muted);" title="Action requise">🛠️</span>
                <code style="font-size: 0.8rem; background: var(--bg-surface-hover, #eee); padding: 0.2rem 0.4rem; border-radius: 4px;">${installCmd}</code>
            </div>`;
        } else {
            html += `
            <div class="bu-status-item">
                <span style="font-size:1.1rem; color:var(--text-muted);" title="Provider actif">🤖</span>
                <strong>${this.escapeHtml(String(provider))}</strong>
            </div>
            <div class="bu-status-item">
                <span style="font-size:1.1rem; color:var(--text-muted);" title="Healings en cache">💾</span>
                <span><strong>${this.escapeHtml(String(cacheCount))}</strong> <span style="color:var(--text-muted);">en cache</span></span>
            </div>
            <div class="bu-status-item">
                <span style="font-size:1.1rem; color:var(--text-muted);" title="Historique total">📜</span>
                <span><strong>${this.escapeHtml(String(historyTotal))}</strong> <span style="color:var(--text-muted);">healings au total</span></span>
            </div>`;
        }

        el.innerHTML = html;
    }

    // -------------------------------------------------------------------------
    // Render: History table
    // -------------------------------------------------------------------------

    renderHistory(healings) {
        const el = document.getElementById('bu-history-body');
        if (!el) return;

        const filter = this._siteFilter.trim().toLowerCase();
        const filtered = filter
            ? healings.filter(h => (h.site || '').toLowerCase().includes(filter))
            : healings;

        // Newest first, max 100
        const rows = filtered.slice().reverse().slice(0, 100);

        if (rows.length === 0) {
            el.innerHTML = '<div class="empty-state">Aucun healing enregistré.</div>';
            return;
        }

        el.innerHTML = `
            <div class="table-wrapper">
                <table class="table">
                    <thead>
                        <tr>
                            <th>Timestamp</th>
                            <th>Site</th>
                            <th>Étape</th>
                            <th>Ancien sélecteur</th>
                            <th>Nouveau sélecteur</th>
                            <th>Résultat</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rows.map(h => `
                            <tr>
                                <td class="text-mono text-small">${this.escapeHtml(this.formatTs(h.timestamp))}</td>
                                <td>${this.escapeHtml(h.site || '—')}</td>
                                <td>${this.escapeHtml(h.step || h.description || '—')}</td>
                                <td class="text-mono text-small text-muted">${this.escapeHtml(h.old_selector || h.selector || '—')}</td>
                                <td class="text-mono text-small">${this.escapeHtml(h.new_selector || '—')}</td>
                                <td>${h.success !== false
                                    ? '<span class="badge badge-success">✓ Réparé</span>'
                                    : '<span class="badge badge-danger">✗ Échec</span>'}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    // -------------------------------------------------------------------------
    // Render: Per-site report
    // -------------------------------------------------------------------------

    renderBySite(healings) {
        const el = document.getElementById('bu-bysite-body');
        if (!el) return;

        if (healings.length === 0) {
            el.innerHTML = '<div class="empty-state">Aucune donnée.</div>';
            return;
        }

        // Aggregate by site
        const stats = {};
        for (const h of healings) {
            const site = h.site || '(inconnu)';
            if (!stats[site]) stats[site] = { total: 0, success: 0, failure: 0 };
            stats[site].total++;
            if (h.success !== false) stats[site].success++;
            else stats[site].failure++;
        }

        const sitesSorted = Object.keys(stats).sort((a, b) =>
            stats[b].total - stats[a].total
        );

        el.innerHTML = `
            <div class="table-wrapper">
                <table class="table">
                    <thead>
                        <tr>
                            <th>Site</th>
                            <th>Total healings</th>
                            <th>Succès</th>
                            <th>Échecs</th>
                            <th>Taux de succès</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${sitesSorted.map(site => {
                            const s = stats[site];
                            const rate = s.total > 0 ? Math.round((s.success / s.total) * 100) : 0;
                            const rateClass = rate >= 80 ? 'badge-success' : rate >= 50 ? 'badge-warning' : 'badge-danger';
                            return `
                                <tr>
                                    <td><strong>${this.escapeHtml(site)}</strong></td>
                                    <td>${s.total}</td>
                                    <td class="text-success">${s.success}</td>
                                    <td class="text-danger">${s.failure}</td>
                                    <td><span class="badge ${rateClass}">${rate}%</span></td>
                                </tr>
                            `;
                        }).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    // -------------------------------------------------------------------------
    // Render: Manual heal form (already in render(), wired via events)
    // -------------------------------------------------------------------------

    // -------------------------------------------------------------------------
    // Events
    // -------------------------------------------------------------------------

    setupEventListeners() {
        this._on(this.container.querySelector('#bu-refresh-btn'), 'click', () => this.loadData());

        this._on(this.container.querySelector('#bu-site-filter'), 'input', (e) => {
            this._siteFilter = e.target.value;
            this.loadHistory();
        });

        const healForm = this.container.querySelector('#bu-heal-form');
        this._on(healForm, 'submit', (e) => {
            e.preventDefault();
            this.submitHeal(healForm);
        });
    }

    async submitHeal(form) {
        const resultEl = this.container.querySelector('#bu-heal-result');
        const submitBtn = this.container.querySelector('#bu-heal-submit');

        const payload = {
            url: form.querySelector('#bu-url').value.trim(),
            selector: form.querySelector('#bu-selector').value.trim(),
            description: form.querySelector('#bu-description').value.trim(),
            site: form.querySelector('#bu-site').value.trim()
        };

        // Validate URL scheme before sending
        try {
            const parsed = new URL(payload.url);
            if (!['http:', 'https:'].includes(parsed.protocol)) {
                if (resultEl) {
                    resultEl.style.display = '';
                    resultEl.innerHTML = '<div class="alert alert-danger">✗ URL invalide — seuls http:// et https:// sont acceptés.</div>';
                }
                return;
            }
        } catch {
            if (resultEl) {
                resultEl.style.display = '';
                resultEl.innerHTML = '<div class="alert alert-danger">✗ URL invalide.</div>';
            }
            return;
        }

        if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = '⏳ En cours…'; }
        if (resultEl) resultEl.style.display = 'none';

        try {
            const data = await window.dashboardAPI.post('/api/browser-use/heal-config', payload);

            if (resultEl) {
                const success = data.success !== false;
                resultEl.style.display = '';
                resultEl.innerHTML = success
                    ? `<div class="alert alert-success">✓ Heal réussi — nouveau sélecteur : <code>${this.escapeHtml(data.new_selector || '(voir config)')}</code></div>`
                    : `<div class="alert alert-danger">✗ Échec : ${this.escapeHtml(data.error || data.message || 'Erreur inconnue')}</div>`;
            }

            // Refresh history after successful heal
            setTimeout(() => this.loadHistory(), 1000);
        } catch (err) {
            if (resultEl) {
                resultEl.style.display = '';
                resultEl.innerHTML = `<div class="alert alert-danger">✗ Erreur réseau : ${this.escapeHtml(String(err))}</div>`;
            }
        } finally {
            if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = '⚡ Lancer le heal'; }
        }
    }

    // -------------------------------------------------------------------------
    // Auto-refresh
    // -------------------------------------------------------------------------

    setupAutoRefresh() {
        this.refreshInterval = setInterval(() => this.loadData(), 30000);
    }

    // -------------------------------------------------------------------------
    // Utilities
    // -------------------------------------------------------------------------

    escapeHtml(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    formatTs(ts) {
        if (!ts) return '—';
        try {
            const d = typeof ts === 'number' ? new Date(ts * 1000) : new Date(ts);
            return d.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'medium' });
        } catch {
            return String(ts);
        }
    }
}

// Register with dashboard
if (typeof window !== 'undefined') {
    window.BrowserUseSection = BrowserUseSection;
}
