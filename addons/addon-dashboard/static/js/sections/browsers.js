/**
 * Section Browsers - Gestion des navigateurs locaux (Navigateur/)
 * Permet de voir les navigateurs installés et de les mettre à jour.
 */

class BrowsersSection extends SectionBase {
    constructor(container) {
        super(container, 'browsers', {
            autoRefresh: false
        });
        this.browsers = [];
        this.updateStatus = {};
        this._pollTimer = null;
    }

    async init() {
        await this.render();
        await this.loadData();
        this.setupEventListeners();
    }

    async loadData() {
        try {
            const resp = await fetch('/api/browsers/status');
            if (resp.ok) {
                const data = await resp.json();
                this.browsers = data.browsers || [];
                this.updateStatus = data.update_status || {};
            }
        } catch (e) {
            console.error('[BrowsersSection] loadData error:', e);
        }
        this.updateUI();
    }

    async render() {
        this.container.innerHTML = `
            <div class="section-header">
                <h2>Navigateurs</h2>
                <p class="section-subtitle">Navigateurs installés dans le dossier <code>Navigateur/</code></p>
            </div>
            <div id="browsers-list" class="browsers-grid"></div>
            <div id="browsers-update-banner" class="update-banner" style="display:none"></div>
        `;
    }

    updateUI() {
        const listEl = this.container.querySelector('#browsers-list');
        if (!listEl) return;

        listEl.innerHTML = this.browsers.map(b => this._renderBrowserCard(b)).join('');

        // If an update is running, start polling
        if (this.updateStatus.running) {
            this._startPolling();
        }
    }

    _renderBrowserCard(browser) {
        const statusIcon = browser.installed
            ? '<span class="status-dot status-success"></span>'
            : '<span class="status-dot status-error"></span>';
        const statusText = browser.installed ? 'Installé' : 'Non installé';
        const version = browser.version || '—';

        const isUpdating = this.updateStatus.running && this.updateStatus.browser === browser.id;
        const progress = isUpdating ? this.updateStatus.progress : '';

        let actions = '';
        if (browser.installed) {
            if (isUpdating) {
                actions = `<div class="update-progress">
                    <span class="spinner-small"></span>
                    <span>${this._esc(progress)}</span>
                </div>`;
            } else {
                actions = `
                    <button class="btn btn-sm btn-outline" data-action="check-update" data-browser="${browser.id}">
                        Vérifier mise à jour
                    </button>
                    <button class="btn btn-sm btn-primary" data-action="update" data-browser="${browser.id}" style="display:none">
                        Mettre à jour
                    </button>
                `;
            }
        }

        return `
            <div class="browser-card" data-browser-id="${browser.id}">
                <div class="browser-card-header">
                    <div class="browser-name">
                        ${this._getBrowserIcon(browser.id)}
                        <strong>${this._esc(browser.name)}</strong>
                    </div>
                    <div class="browser-status">${statusIcon} ${statusText}</div>
                </div>
                <div class="browser-card-body">
                    <div class="browser-version">Version : <code>${this._esc(version)}</code></div>
                    <div class="browser-path text-muted">${this._esc(browser.path)}</div>
                </div>
                <div class="browser-card-actions">${actions}</div>
                <div class="browser-update-info" data-info-for="${browser.id}" style="display:none"></div>
            </div>
        `;
    }

    _getBrowserIcon(id) {
        const icons = {
            'camoufox': '🦊',
            'fingerprint-chromium': '🔒',
            'chromium': '🌐',
        };
        return `<span class="browser-icon">${icons[id] || '🌐'}</span>`;
    }

    setupEventListeners() {
        this.container.addEventListener('click', async (e) => {
            const btn = e.target.closest('[data-action]');
            if (!btn) return;

            const action = btn.dataset.action;
            const browserId = btn.dataset.browser;

            if (action === 'check-update') {
                await this._checkUpdate(browserId, btn);
            } else if (action === 'update') {
                await this._triggerUpdate(browserId);
            }
        });
    }

    async _checkUpdate(browserId, btn) {
        btn.disabled = true;
        btn.textContent = 'Vérification...';

        try {
            const resp = await fetch(`/api/browsers/check-update/${browserId}`);
            const data = await resp.json();

            const infoEl = this.container.querySelector(`[data-info-for="${browserId}"]`);
            if (!infoEl) return;

            if (data.error) {
                infoEl.innerHTML = `<span class="text-warning">Erreur : ${this._esc(data.error)}</span>`;
                infoEl.style.display = 'block';
            } else if (data.available) {
                infoEl.innerHTML = `
                    <span class="text-success">Mise à jour disponible : <strong>${this._esc(data.remote_version)}</strong></span>
                    <br><span class="text-muted">Installé : ${this._esc(data.local_version)} — Téléchargement : ~${data.size_mb} MB</span>
                `;
                infoEl.style.display = 'block';
                // Show the update button
                const card = this.container.querySelector(`[data-browser-id="${browserId}"]`);
                const updateBtn = card?.querySelector('[data-action="update"]');
                if (updateBtn) {
                    updateBtn.style.display = '';
                    updateBtn.dataset.url = data.download_url;
                }
            } else {
                infoEl.innerHTML = `<span class="text-success">Déjà à jour (${this._esc(data.local_version)})</span>`;
                infoEl.style.display = 'block';
            }
        } catch (e) {
            console.error('[BrowsersSection] checkUpdate error:', e);
        } finally {
            btn.disabled = false;
            btn.textContent = 'Vérifier mise à jour';
        }
    }

    async _triggerUpdate(browserId) {
        const csrf = document.querySelector('meta[name="csrf-token"]')?.content
            || window._csrfToken || '';

        try {
            const resp = await fetch(`/api/browsers/update/${browserId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': csrf,
                },
                body: JSON.stringify({}),
            });
            const data = await resp.json();

            if (data.status === 'started') {
                this.showToast(`Mise à jour de ${browserId} en cours...`);
                this._startPolling();
            } else if (data.error) {
                this.showToast(data.error, 'error');
            }
        } catch (e) {
            console.error('[BrowsersSection] triggerUpdate error:', e);
            this.showToast('Erreur lors du lancement de la mise à jour', 'error');
        }
    }

    _startPolling() {
        if (this._pollTimer) return;
        this._pollTimer = setInterval(async () => {
            await this.loadData();
            if (!this.updateStatus.running) {
                clearInterval(this._pollTimer);
                this._pollTimer = null;
                if (this.updateStatus.error) {
                    this.showToast(`Erreur : ${this.updateStatus.error}`, 'error');
                } else {
                    this.showToast('Mise à jour terminée !', 'success');
                }
            }
        }, 2000);
    }

    showToast(message, type = 'info') {
        if (window.app?.showToast) {
            window.app.showToast(message, type);
        }
    }

    _esc(str) {
        if (!str) return '';
        const d = document.createElement('div');
        d.textContent = str;
        return d.innerHTML;
    }

    destroy() {
        if (this._pollTimer) {
            clearInterval(this._pollTimer);
            this._pollTimer = null;
        }
    }
}

SectionBase.register('browsers', BrowsersSection);
