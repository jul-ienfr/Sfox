/**
 * Cookie Consent Manager Section - Dashboard Integration
 * Gestion des consentements cookies et GDPR
 */

export class CookieConsentSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.rules = [];
        this.stats = {};
        this.history = [];
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadRules();
        await this.loadStats();
        await this.loadHistory();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="cookie-consent-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🍪 Cookie Consent Manager</h3>
                        <button class="btn-primary" id="toggle-cookie-consent">
                            <i class="icon-power"></i> <span id="consent-status">Désactivé</span>
                        </button>
                    </div>

                    <!-- Stats Overview -->
                    <div class="consent-stats">
                        <div class="stat-card">
                            <div class="stat-label">Bannières Gérées</div>
                            <div class="stat-value" id="banners-handled">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Sites Configurés</div>
                            <div class="stat-value" id="sites-configured">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Taux de Détection</div>
                            <div class="stat-value" id="detection-rate">--%</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Temps Moyen</div>
                            <div class="stat-value" id="avg-time">-- ms</div>
                        </div>
                    </div>

                    <!-- Default Action Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration Générale</h4>
                        </div>
                        <form id="consent-form" class="form-grid">
                            <div class="form-group">
                                <label>Action par défaut</label>
                                <select name="default_action">
                                    <option value="accept_all">Tout accepter</option>
                                    <option value="reject_all">Tout refuser</option>
                                    <option value="accept_necessary">Accepter nécessaires</option>
                                    <option value="custom">Personnalisé</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Délai avant action (ms)</label>
                                <input type="number" name="action_delay" value="500" min="0" max="5000">
                            </div>

                            <div class="form-group">
                                <label>Timeout détection (ms)</label>
                                <input type="number" name="detection_timeout" value="5000" min="1000" max="30000">
                            </div>

                            <div class="form-group">
                                <label>Nombre max de tentatives</label>
                                <input type="number" name="max_retries" value="3" min="1" max="10">
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="auto_detect" checked>
                                    Détection automatique
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="learn_mode">
                                    Mode apprentissage
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="wait_for_banner" checked>
                                    Attendre la bannière
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="log_actions" checked>
                                    Journaliser les actions
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Custom Consent Preferences (when default_action is custom) -->
                    <div class="custom-preferences-panel hidden" id="custom-preferences">
                        <div class="subsection-header">
                            <h4>🎛️ Préférences Personnalisées</h4>
                        </div>
                        <div class="preferences-grid">
                            <div class="preference-item">
                                <div class="preference-label">
                                    <span class="pref-name">Cookies Nécessaires</span>
                                    <span class="pref-desc">Fonctionnement du site</span>
                                </div>
                                <label class="toggle">
                                    <input type="checkbox" name="pref_necessary" checked disabled>
                                    <span class="toggle-slider"></span>
                                </label>
                            </div>

                            <div class="preference-item">
                                <div class="preference-label">
                                    <span class="pref-name">Cookies Analytics</span>
                                    <span class="pref-desc">Statistiques d'utilisation</span>
                                </div>
                                <label class="toggle">
                                    <input type="checkbox" name="pref_analytics">
                                    <span class="toggle-slider"></span>
                                </label>
                            </div>

                            <div class="preference-item">
                                <div class="preference-label">
                                    <span class="pref-name">Cookies Marketing</span>
                                    <span class="pref-desc">Publicités ciblées</span>
                                </div>
                                <label class="toggle">
                                    <input type="checkbox" name="pref_marketing">
                                    <span class="toggle-slider"></span>
                                </label>
                            </div>

                            <div class="preference-item">
                                <div class="preference-label">
                                    <span class="pref-name">Cookies Fonctionnels</span>
                                    <span class="pref-desc">Préférences utilisateur</span>
                                </div>
                                <label class="toggle">
                                    <input type="checkbox" name="pref_functional" checked>
                                    <span class="toggle-slider"></span>
                                </label>
                            </div>
                        </div>
                    </div>

                    <!-- Site-Specific Rules -->
                    <div class="rules-panel">
                        <div class="subsection-header">
                            <h4>📋 Règles par Site</h4>
                            <button class="btn-primary" id="add-rule-btn">➕ Ajouter Règle</button>
                        </div>
                        <div class="rules-list" id="rules-list">
                            <div class="loading">Chargement des règles...</div>
                        </div>
                    </div>

                    <!-- Banner Selectors Database -->
                    <div class="selectors-panel">
                        <div class="subsection-header">
                            <h4>🔍 Base de Sélecteurs</h4>
                            <button class="btn-secondary" id="import-selectors">📥 Importer</button>
                        </div>
                        <div class="selectors-info">
                            <div class="info-item">
                                <span class="info-label">Sélecteurs connus:</span>
                                <span class="info-value" id="known-selectors">--</span>
                            </div>
                            <div class="info-item">
                                <span class="info-label">Providers supportés:</span>
                                <span class="info-value" id="supported-providers">--</span>
                            </div>
                            <div class="info-item">
                                <span class="info-label">Dernière mise à jour:</span>
                                <span class="info-value" id="selectors-update">--</span>
                            </div>
                        </div>
                        <div class="selectors-providers" id="selectors-providers">
                            <!-- Provider icons will be inserted here -->
                        </div>
                    </div>

                    <!-- Action History -->
                    <div class="history-panel">
                        <div class="subsection-header">
                            <h4>📜 Historique des Actions</h4>
                            <button class="btn-secondary" id="refresh-history">🔄</button>
                        </div>
                        <div class="history-list" id="history-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Rule Modal -->
                    <div id="rule-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4 id="rule-modal-title">Nouvelle Règle</h4>
                                <button class="modal-close" id="close-rule-modal">&times;</button>
                            </div>
                            <form id="rule-form">
                                <div class="form-group">
                                    <label>Domaine du site</label>
                                    <input type="text" name="domain" required placeholder="Ex: example.com">
                                    <small>Utilisez * pour un wildcard (ex: *.example.com)</small>
                                </div>

                                <div class="form-group">
                                    <label>Action</label>
                                    <select name="action">
                                        <option value="accept_all">Tout accepter</option>
                                        <option value="reject_all">Tout refuser</option>
                                        <option value="accept_necessary">Accepter nécessaires</option>
                                        <option value="custom">Personnalisé</option>
                                        <option value="ignore">Ignorer</option>
                                    </select>
                                </div>

                                <div class="form-group">
                                    <label>Provider (optionnel)</label>
                                    <select name="provider">
                                        <option value="">Auto-détection</option>
                                        <option value="onetrust">OneTrust</option>
                                        <option value="cookiebot">Cookiebot</option>
                                        <option value="quantcast">Quantcast</option>
                                        <option value="trustarc">TrustArc</option>
                                        <option value="didomi">Didomi</option>
                                        <option value="osano">Osano</option>
                                        <option value="custom">Custom</option>
                                    </select>
                                </div>

                                <div class="form-group custom-selectors hidden" id="custom-selectors-group">
                                    <label>Sélecteur bouton accepter</label>
                                    <input type="text" name="accept_selector" placeholder="#accept-btn, .consent-accept">
                                </div>

                                <div class="form-group custom-selectors hidden">
                                    <label>Sélecteur bouton refuser</label>
                                    <input type="text" name="reject_selector" placeholder="#reject-btn, .consent-reject">
                                </div>

                                <div class="form-group">
                                    <label>
                                        <input type="checkbox" name="active" checked>
                                        Règle active
                                    </label>
                                </div>

                                <div class="form-group">
                                    <label>Notes</label>
                                    <textarea name="notes" rows="2" placeholder="Notes optionnelles"></textarea>
                                </div>

                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-rule">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/cookie-consent/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            this.updateConsentStatus();
            this.toggleCustomPreferences();
        } catch (error) {
            console.error('Erreur chargement config cookie consent:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('consent-form');
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    updateConsentStatus() {
        const status = document.getElementById('consent-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    toggleCustomPreferences() {
        const panel = document.getElementById('custom-preferences');
        const action = document.querySelector('[name="default_action"]')?.value;
        panel.classList.toggle('hidden', action !== 'custom');
    }

    async loadRules() {
        try {
            const response = await fetch('/api/cookie-consent/rules');
            const data = await response.json();
            this.rules = data.rules || [];
            this.renderRules();
        } catch (error) {
            console.error('Erreur chargement règles:', error);
        }
    }

    renderRules() {
        const list = document.getElementById('rules-list');

        if (this.rules.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune règle définie</div>';
            return;
        }

        list.innerHTML = this.rules.map(rule => `
            <div class="rule-item ${rule.active ? 'active' : 'inactive'}" data-rule-id="${rule.id}">
                <div class="rule-info">
                    <div class="rule-domain">${rule.domain}</div>
                    <div class="rule-details">
                        <span class="rule-action">${this.getActionLabel(rule.action)}</span>
                        ${rule.provider ? `<span class="rule-provider">${rule.provider}</span>` : ''}
                    </div>
                </div>
                <div class="rule-status">
                    <span class="status-badge ${rule.active ? 'active' : 'inactive'}">
                        ${rule.active ? '✅ Actif' : '⏹️ Inactif'}
                    </span>
                </div>
                <div class="rule-actions">
                    <button class="btn-secondary btn-sm" data-action="edit-rule">✏️</button>
                    <button class="btn-secondary btn-sm" data-action="toggle-rule">
                        ${rule.active ? '⏸️' : '▶️'}
                    </button>
                    <button class="btn-danger btn-sm" data-action="delete-rule">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    getActionLabel(action) {
        const labels = {
            'accept_all': '✅ Tout accepter',
            'reject_all': '❌ Tout refuser',
            'accept_necessary': '⚙️ Nécessaires',
            'custom': '🎛️ Personnalisé',
            'ignore': '🚫 Ignorer'
        };
        return labels[action] || action;
    }

    async loadStats() {
        try {
            const response = await fetch('/api/cookie-consent/stats');
            const data = await response.json();
            this.stats = data;
            this.updateStats();
            this.loadSelectorsInfo();
        } catch (error) {
            console.error('Erreur chargement stats:', error);
        }
    }

    updateStats() {
        document.getElementById('banners-handled').textContent = this.stats.banners_handled || 0;
        document.getElementById('sites-configured').textContent = this.stats.sites_configured || 0;
        document.getElementById('detection-rate').textContent = (this.stats.detection_rate || 0) + '%';
        document.getElementById('avg-time').textContent = (this.stats.avg_time || 0) + ' ms';
    }

    async loadSelectorsInfo() {
        try {
            const response = await fetch('/api/cookie-consent/selectors');
            const data = await response.json();
            
            document.getElementById('known-selectors').textContent = data.count || 0;
            document.getElementById('supported-providers').textContent = data.providers?.length || 0;
            document.getElementById('selectors-update').textContent = 
                data.last_update ? new Date(data.last_update).toLocaleDateString('fr-FR') : 'N/A';

            // Render provider icons
            const providersContainer = document.getElementById('selectors-providers');
            if (data.providers) {
                providersContainer.innerHTML = data.providers.map(p => `
                    <span class="provider-badge">${p}</span>
                `).join('');
            }
        } catch (error) {
            console.error('Erreur chargement selectors info:', error);
        }
    }

    async loadHistory() {
        try {
            const response = await fetch('/api/cookie-consent/history?limit=20');
            const data = await response.json();
            this.history = data.history || [];
            this.renderHistory();
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    renderHistory() {
        const list = document.getElementById('history-list');

        if (this.history.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune action enregistrée</div>';
            return;
        }

        list.innerHTML = this.history.map(entry => `
            <div class="history-item ${entry.success ? 'success' : 'failed'}">
                <div class="history-icon">${entry.success ? '✅' : '❌'}</div>
                <div class="history-content">
                    <div class="history-domain">${entry.domain}</div>
                    <div class="history-action">${this.getActionLabel(entry.action)}</div>
                    <div class="history-time">${new Date(entry.timestamp).toLocaleString('fr-FR')}</div>
                </div>
                <div class="history-duration">${entry.duration || '--'} ms</div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle consent manager
        document.getElementById('toggle-cookie-consent')?.addEventListener('click', () => {
            this.toggleConsentManager();
        });

        // Save config
        document.getElementById('consent-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Default action change
        document.querySelector('[name="default_action"]')?.addEventListener('change', () => {
            this.toggleCustomPreferences();
        });

        // Add rule
        document.getElementById('add-rule-btn')?.addEventListener('click', () => {
            this.showRuleModal();
        });

        // Close rule modal
        document.getElementById('close-rule-modal')?.addEventListener('click', () => {
            this.hideRuleModal();
        });

        document.getElementById('cancel-rule')?.addEventListener('click', () => {
            this.hideRuleModal();
        });

        // Provider change
        document.querySelector('[name="provider"]')?.addEventListener('change', (e) => {
            this.toggleCustomSelectors(e.target.value === 'custom');
        });

        // Rule form
        document.getElementById('rule-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveRule();
        });

        // Import selectors
        document.getElementById('import-selectors')?.addEventListener('click', () => {
            this.importSelectors();
        });

        // Refresh history
        document.getElementById('refresh-history')?.addEventListener('click', () => {
            this.loadHistory();
        });

        // Rule actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;

            const item = action.closest('[data-rule-id]');
            const ruleId = item?.dataset.ruleId;

            switch (action.dataset.action) {
                case 'edit-rule':
                    this.editRule(ruleId);
                    break;
                case 'toggle-rule':
                    this.toggleRule(ruleId);
                    break;
                case 'delete-rule':
                    this.deleteRule(ruleId);
                    break;
            }
        });
    }

    showRuleModal(rule = null) {
        const modal = document.getElementById('rule-modal');
        const form = document.getElementById('rule-form');
        const title = document.getElementById('rule-modal-title');

        form.reset();
        
        if (rule) {
            title.textContent = 'Modifier la Règle';
            form.dataset.ruleId = rule.id;
            form.elements.domain.value = rule.domain;
            form.elements.action.value = rule.action;
            form.elements.provider.value = rule.provider || '';
            form.elements.accept_selector.value = rule.accept_selector || '';
            form.elements.reject_selector.value = rule.reject_selector || '';
            form.elements.active.checked = rule.active;
            form.elements.notes.value = rule.notes || '';
            this.toggleCustomSelectors(rule.provider === 'custom');
        } else {
            title.textContent = 'Nouvelle Règle';
            delete form.dataset.ruleId;
            this.toggleCustomSelectors(false);
        }

        modal.classList.remove('hidden');
    }

    hideRuleModal() {
        document.getElementById('rule-modal').classList.add('hidden');
    }

    toggleCustomSelectors(show) {
        this.container.querySelectorAll('.custom-selectors').forEach(el => {
            el.classList.toggle('hidden', !show);
        });
    }

    async toggleConsentManager() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/cookie-consent/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateConsentStatus();
                this.showToast(`Cookie Consent ${isActive ? 'désactivé' : 'activé'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle cookie consent:', error);
        }
    }

    async saveConfig() {
        const form = document.getElementById('consent-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['auto_detect', 'learn_mode', 'wait_for_banner', 'log_actions'].forEach(key => {
            config[key] = form.elements[key].checked;
        });

        // Handle custom preferences if applicable
        if (config.default_action === 'custom') {
            config.preferences = {
                necessary: true,
                analytics: document.querySelector('[name="pref_analytics"]')?.checked || false,
                marketing: document.querySelector('[name="pref_marketing"]')?.checked || false,
                functional: document.querySelector('[name="pref_functional"]')?.checked || false
            };
        }

        try {
            const response = await fetch('/api/cookie-consent/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.config = config;
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async saveRule() {
        const form = document.getElementById('rule-form');
        const formData = new FormData(form);
        const ruleId = form.dataset.ruleId;

        const rule = Object.fromEntries(formData);
        rule.active = form.elements.active.checked;

        try {
            const url = ruleId ? `/api/cookie-consent/rules/${ruleId}` : '/api/cookie-consent/rules';
            const method = ruleId ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(rule)
            });

            if (response.ok) {
                this.hideRuleModal();
                await this.loadRules();
                this.showToast(ruleId ? 'Règle modifiée' : 'Règle créée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde règle:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async editRule(ruleId) {
        const rule = this.rules.find(r => r.id === ruleId);
        if (rule) {
            this.showRuleModal(rule);
        }
    }

    async toggleRule(ruleId) {
        const rule = this.rules.find(r => r.id === ruleId);
        if (!rule) return;

        try {
            const response = await fetch(`/api/cookie-consent/rules/${ruleId}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !rule.active })
            });

            if (response.ok) {
                await this.loadRules();
                this.showToast('Règle mise à jour', 'success');
            }
        } catch (error) {
            console.error('Erreur toggle règle:', error);
        }
    }

    async deleteRule(ruleId) {
        if (!confirm('Supprimer cette règle ?')) return;

        try {
            const response = await fetch(`/api/cookie-consent/rules/${ruleId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadRules();
                this.showToast('Règle supprimée', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression règle:', error);
        }
    }

    async importSelectors() {
        try {
            const response = await fetch('/api/cookie-consent/selectors/import', {
                method: 'POST'
            });

            if (response.ok) {
                await this.loadSelectorsInfo();
                this.showToast('Sélecteurs importés', 'success');
            }
        } catch (error) {
            console.error('Erreur import selectors:', error);
            this.showToast('Erreur import', 'error');
        }
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }
}

window.CookieConsentSection = CookieConsentSection;
