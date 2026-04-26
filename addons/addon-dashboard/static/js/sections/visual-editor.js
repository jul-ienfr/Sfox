/**
 * Visual Editor Section - Éditeur visuel de configuration
 * Interface graphique pour éditer les configurations de sites
 */

class VisualEditorSection extends SectionBase {
    constructor(container) {
        super(container, 'visual-editor');
        this.currentSite = null;
        this.config = null;
    }

    async loadData() {
        try {
            const configs = await this.apiGet('/api/configs');
            this.siteConfigs = configs?.configs || [];
        } catch (error) {
            console.warn('Impossible de charger les configurations:', error);
            this.siteConfigs = [];
        }
    }

    renderContent() {
        return `
            <div class="visual-editor-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🎨 Éditeur visuel</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="ve-load-config">
                                <i class="icon-folder"></i> Charger
                            </button>
                            <button class="btn-primary" id="ve-save-config">
                                <i class="icon-save"></i> Sauvegarder
                            </button>
                        </div>
                    </div>

                    <!-- Sélecteur de site -->
                    <div class="ve-site-selector">
                        <label>Site à éditer:</label>
                        <select id="ve-site-select">
                            <option value="">-- Sélectionner un site --</option>
                            ${this.siteConfigs.map(c => `<option value="${c.id || c.name}">${c.name || c.id}</option>`).join('')}
                        </select>
                    </div>

                    <!-- Éditeur visuel -->
                    <div class="ve-editor-container">
                        <!-- Onglets de l'éditeur -->
                        <div class="ve-tabs">
                            <button class="ve-tab active" data-tab="general">⚙️ Général</button>
                            <button class="ve-tab" data-tab="selectors">🎯 Sélecteurs</button>
                            <button class="ve-tab" data-tab="steps">📋 Étapes</button>
                            <button class="ve-tab" data-tab="timing">⏱️ Timing</button>
                            <button class="ve-tab" data-tab="advanced">🔧 Avancé</button>
                        </div>

                        <!-- Contenu des onglets -->
                        <div class="ve-tab-content">
                            <div class="ve-tab-pane active" data-pane="general">
                                ${this.renderGeneralPane()}
                            </div>
                            <div class="ve-tab-pane" data-pane="selectors">
                                ${this.renderSelectorsPane()}
                            </div>
                            <div class="ve-tab-pane" data-pane="steps">
                                ${this.renderStepsPane()}
                            </div>
                            <div class="ve-tab-pane" data-pane="timing">
                                ${this.renderTimingPane()}
                            </div>
                            <div class="ve-tab-pane" data-pane="advanced">
                                ${this.renderAdvancedPane()}
                            </div>
                        </div>
                    </div>

                    <!-- Aperçu JSON -->
                    <div class="ve-json-preview">
                        <div class="ve-header">
                            <h4>📄 Aperçu JSON</h4>
                            <button class="btn-secondary btn-sm" id="ve-copy-json">
                                📋 Copier
                            </button>
                        </div>
                        <pre id="ve-json-output" class="json-preview"></pre>
                    </div>
                </div>
            </div>
        `;
    }

    renderGeneralPane() {
        return `
            <div class="ve-form-group">
                <label>Nom du site</label>
                <input type="text" id="ve-site-name" placeholder="ex: MonSite" class="form-input">
            </div>
            <div class="ve-form-group">
                <label>URL de base</label>
                <input type="url" id="ve-base-url" placeholder="https://example.com" class="form-input">
            </div>
            <div class="ve-form-group">
                <label>Type de checkout</label>
                <select id="ve-checkout-type" class="form-select">
                    <option value="stripe">Stripe</option>
                    <option value="paypal">PayPal</option>
                    <option value="custom">Personnalisé</option>
                </select>
            </div>
            <div class="ve-form-group">
                <label>Délai par défaut (ms)</label>
                <input type="number" id="ve-default-delay" value="1000" class="form-input">
            </div>
        `;
    }

    renderSelectorsPane() {
        return `
            <div class="ve-selector-list">
                <div class="ve-selector-item">
                    <label>Carte numéro</label>
                    <input type="text" id="ve-selector-card" placeholder="#card-number" class="form-input">
                </div>
                <div class="ve-selector-item">
                    <label>Expiration</label>
                    <input type="text" id="ve-selector-expiry" placeholder="#card-expiry" class="form-input">
                </div>
                <div class="ve-selector-item">
                    <label>CVV</label>
                    <input type="text" id="ve-selector-cvv" placeholder="#card-cvv" class="form-input">
                </div>
                <div class="ve-selector-item">
                    <label>Titulaire</label>
                    <input type="text" id="ve-selector-holder" placeholder="#card-holder" class="form-input">
                </div>
                <div class="ve-selector-item">
                    <label>Bouton submit</label>
                    <input type="text" id="ve-selector-submit" placeholder="button[type='submit']" class="form-input">
                </div>
                <div class="ve-selector-item">
                    <label>Message d'erreur</label>
                    <input type="text" id="ve-selector-error" placeholder=".error-message" class="form-input">
                </div>
            </div>
        `;
    }

    renderStepsPane() {
        return `
            <div class="ve-steps-list">
                <div class="ve-step-item" draggable="true">
                    <span class="step-number">1</span>
                    <div class="step-content">
                        <input type="text" value="Remplir le numéro de carte" class="form-input">
                        <select class="form-select">
                            <option>Action: Remplir</option>
                            <option>Action: Cliquer</option>
                            <option>Action: Attendre</option>
                            <option>Action: Vérifier</option>
                        </select>
                    </div>
                    <button class="btn-icon">🗑️</button>
                </div>
                <div class="ve-step-item" draggable="true">
                    <span class="step-number">2</span>
                    <div class="step-content">
                        <input type="text" value="Remplir l'expiration" class="form-input">
                        <select class="form-select">
                            <option>Action: Remplir</option>
                            <option>Action: Cliquer</option>
                            <option>Action: Attendre</option>
                            <option>Action: Vérifier</option>
                        </select>
                    </div>
                    <button class="btn-icon">🗑️</button>
                </div>
                <div class="ve-step-item" draggable="true">
                    <span class="step-number">3</span>
                    <div class="step-content">
                        <input type="text" value="Cliquer sur le bouton submit" class="form-input">
                        <select class="form-select">
                            <option>Action: Remplir</option>
                            <option>Action: Cliquer</option>
                            <option>Action: Attendre</option>
                            <option>Action: Vérifier</option>
                        </select>
                    </div>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
            <button class="btn-secondary" id="ve-add-step">➕ Ajouter une étape</button>
        `;
    }

    renderTimingPane() {
        return `
            <div class="ve-timing-config">
                <div class="ve-form-group">
                    <label>Délai entre les champs (ms)</label>
                    <input type="number" id="ve-field-delay" value="100" min="0" max="5000" class="form-input">
                </div>
                <div class="ve-form-group">
                    <label>Délai après soumission (ms)</label>
                    <input type="number" id="ve-submit-delay" value="2000" min="0" max="30000" class="form-input">
                </div>
                <div class="ve-form-group">
                    <label>Délai de réponse max (ms)</label>
                    <input type="number" id="ve-response-timeout" value="10000" min="1000" max="60000" class="form-input">
                </div>
                <div class="ve-form-group">
                    <label>Randomisation (%)</label>
                    <input type="range" id="ve-randomization" min="0" max="50" value="10" class="form-range">
                    <span class="range-value">10%</span>
                </div>
            </div>
        `;
    }

    renderAdvancedPane() {
        return `
            <div class="ve-advanced-config">
                <div class="ve-checkbox-group">
                    <label class="checkbox-item">
                        <input type="checkbox" id="ve-3ds-support">
                        <span>Support 3D Secure</span>
                    </label>
                    <label class="checkbox-item">
                        <input type="checkbox" id="ve-auto-retry">
                        <span>Retry automatique en cas d'échec</span>
                    </label>
                    <label class="checkbox-item">
                        <input type="checkbox" id="ve-stealth-mode">
                        <span>Mode furtif</span>
                    </label>
                    <label class="checkbox-item">
                        <input type="checkbox" id="ve-screenshot">
                        <span>Capture d'écran en cas d'erreur</span>
                    </label>
                </div>
                <div class="ve-form-group">
                    <label>User-Agent personnalisé</label>
                    <textarea id="ve-user-agent" rows="2" class="form-textarea" placeholder="Laisser vide pour automatique"></textarea>
                </div>
                <div class="ve-form-group">
                    <label>En-têtes additionnels</label>
                    <textarea id="ve-custom-headers" rows="3" class="form-textarea" placeholder='{"X-Custom-Header": "value"}'></textarea>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Tabs
        this.container.querySelectorAll('.ve-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                this.switchTab(tab.dataset.tab);
            });
        });
        
        // Site select
        const siteSelect = document.getElementById('ve-site-select');
        if (siteSelect) {
            siteSelect.addEventListener('change', () => {
                this.loadSiteConfig(siteSelect.value);
            });
        }
        
        // Copy JSON
        const copyBtn = document.getElementById('ve-copy-json');
        if (copyBtn) {
            copyBtn.addEventListener('click', () => {
                const jsonOutput = document.getElementById('ve-json-output');
                if (jsonOutput?.textContent) {
                    navigator.clipboard.writeText(jsonOutput.textContent);
                    this.showToast('JSON copié', 'success');
                }
            });
        }
        
        // Update JSON preview
        this.container.querySelectorAll('input, select, textarea').forEach(input => {
            input.addEventListener('input', () => this.updateJsonPreview());
        });
    }

    switchTab(tabName) {
        // Update tabs
        this.container.querySelectorAll('.ve-tab').forEach(t => t.classList.remove('active'));
        this.container.querySelector(`.ve-tab[data-tab="${tabName}"]`)?.classList.add('active');
        
        // Update panes
        this.container.querySelectorAll('.ve-tab-pane').forEach(p => p.classList.remove('active'));
        this.container.querySelector(`.ve-tab-pane[data-pane="${tabName}"]`)?.classList.add('active');
    }

    loadSiteConfig(siteId) {
        const config = this.siteConfigs.find(c => (c.id || c.name) === siteId);
        if (config) {
            this.currentSite = config;
            this.populateForm(config);
            this.updateJsonPreview();
        }
    }

    populateForm(config) {
        const fields = {
            've-site-name': config.name || '',
            've-base-url': config.base_url || '',
            've-checkout-type': config.checkout_type || 'stripe',
            've-default-delay': config.default_delay || 1000
        };
        
        for (const [id, value] of Object.entries(fields)) {
            const el = document.getElementById(id);
            if (el) el.value = value;
        }
        
        if (config.selectors) {
            document.getElementById('ve-selector-card').value = config.selectors.card || '';
            document.getElementById('ve-selector-expiry').value = config.selectors.expiry || '';
            document.getElementById('ve-selector-cvv').value = config.selectors.cvv || '';
        }
    }

    updateJsonPreview() {
        const jsonOutput = document.getElementById('ve-json-output');
        if (!jsonOutput) return;
        
        const config = this.buildConfigFromForm();
        jsonOutput.textContent = JSON.stringify(config, null, 2);
    }

    buildConfigFromForm() {
        return {
            name: document.getElementById('ve-site-name')?.value || '',
            base_url: document.getElementById('ve-base-url')?.value || '',
            checkout_type: document.getElementById('ve-checkout-type')?.value || 'stripe',
            default_delay: parseInt(document.getElementById('ve-default-delay')?.value) || 1000,
            selectors: {
                card: document.getElementById('ve-selector-card')?.value || '',
                expiry: document.getElementById('ve-selector-expiry')?.value || '',
                cvv: document.getElementById('ve-selector-cvv')?.value || '',
                holder: document.getElementById('ve-selector-holder')?.value || '',
                submit: document.getElementById('ve-selector-submit')?.value || ''
            }
        };
    }
}

SectionBase.register('visual-editor', VisualEditorSection);
window.VisualEditorSection = VisualEditorSection;
