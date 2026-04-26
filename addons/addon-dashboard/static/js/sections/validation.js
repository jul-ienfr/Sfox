/**
 * Validation Section - Validation de configuration
 * Vérification et validation des configs avant utilisation
 */

class ValidationSection extends SectionBase {
    constructor(container) {
        super(container, 'validation');
        this.validationResults = [];
        this.configsToValidate = [];
    }

    async loadData() {
        try {
            const [configs, sites] = await Promise.all([
                this.apiGet('/api/configs'),
                this.apiGet('/api/sites')
            ]);
            this.configsToValidate = configs?.configs || [];
            this.sites = sites?.sites || [];
        } catch (error) {
            console.warn('Impossible de charger les configurations:', error);
            this.configsToValidate = [];
        }
    }

    renderContent() {
        return `
            <div class="validation-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>✅ Validation des configurations</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="run-validation">
                                ▶️ Lancer la validation
                            </button>
                        </div>
                    </div>

                    <!-- Sélection des configs -->
                    <div class="validation-configs">
                        <h4>📋 Configurations à valider</h4>
                        <div class="configs-checklist" id="validation-configs-list">
                            ${this.renderConfigsList()}
                        </div>
                        <div class="validation-options">
                            <label class="checkbox-item">
                                <input type="checkbox" id="val-check-selectors" checked>
                                <span>Vérifier les sélecteurs CSS</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="val-check-urls" checked>
                                <span>Vérifier les URLs</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="val-check-timing" checked>
                                <span>Vérifier les paramètres de timing</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="val-check-completeness" checked>
                                <span>Vérifier la complétude</span>
                            </label>
                        </div>
                    </div>

                    <!-- Résultats de validation -->
                    <div class="validation-results" id="validation-results">
                        ${this.renderResults()}
                    </div>

                    <!-- Résumé -->
                    <div class="validation-summary" id="validation-summary">
                        <p class="text-muted">Cliquez sur "Lancer la validation" pour commencer</p>
                    </div>
                </div>
            </div>
        `;
    }

    renderConfigsList() {
        if (this.configsToValidate.length === 0) {
            return '<p class="text-muted">Aucune configuration trouvée</p>';
        }
        
        return this.configsToValidate.map((config, index) => `
            <label class="checkbox-item">
                <input type="checkbox" class="val-config-check" data-index="${index}" checked>
                <span>${config.name || config.id || `Config ${index + 1}`}</span>
            </label>
        `).join('');
    }

    renderResults() {
        if (this.validationResults.length === 0) {
            return '';
        }
        
        return `
            <h4>📊 Résultats de validation</h4>
            <div class="results-list">
                ${this.validationResults.map(result => `
                    <div class="result-item ${result.status}">
                        <div class="result-icon">
                            ${result.status === 'pass' ? '✅' : (result.status === 'warning' ? '⚠️' : '❌')}
                        </div>
                        <div class="result-content">
                            <div class="result-config">${result.configName}</div>
                            <div class="result-check">${result.check}</div>
                            <div class="result-message">${result.message}</div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    setupEventListeners() {
        const runBtn = document.getElementById('run-validation');
        if (runBtn) {
            runBtn.addEventListener('click', () => {
                this.runValidation();
            });
        }
    }

    async runValidation() {
        this.validationResults = [];
        
        const selectedIndices = [];
        this.container.querySelectorAll('.val-config-check:checked').forEach(cb => {
            selectedIndices.push(parseInt(cb.dataset.index));
        });
        
        if (selectedIndices.length === 0) {
            this.showToast('Sélectionnez au moins une configuration', 'warning');
            return;
        }
        
        const checks = {
            selectors: document.getElementById('val-check-selectors')?.checked,
            urls: document.getElementById('val-check-urls')?.checked,
            timing: document.getElementById('val-check-timing')?.checked,
            completeness: document.getElementById('val-check-completeness')?.checked
        };
        
        for (const index of selectedIndices) {
            const config = this.configsToValidate[index];
            if (!config) continue;
            
            const configName = config.name || config.id || `Config ${index + 1}`;
            
            // Validation de complétude
            if (checks.completeness) {
                this.validateCompleteness(config, configName);
            }
            
            // Validation des URLs
            if (checks.urls) {
                this.validateUrls(config, configName);
            }
            
            // Validation des sélecteurs
            if (checks.selectors) {
                this.validateSelectors(config, configName);
            }
            
            // Validation du timing
            if (checks.timing) {
                this.validateTiming(config, configName);
            }
        }
        
        // Mettre à jour l'UI
        const resultsDiv = document.getElementById('validation-results');
        if (resultsDiv) resultsDiv.innerHTML = this.renderResults();
        
        const summaryDiv = document.getElementById('validation-summary');
        if (summaryDiv) summaryDiv.innerHTML = this.renderSummary();
        
        this.showToast(`Validation terminée: ${this.validationResults.length} vérification(s)`, 'success');
    }

    validateCompleteness(config, configName) {
        const requiredFields = ['name', 'base_url'];
        
        for (const field of requiredFields) {
            if (!config[field]) {
                this.validationResults.push({
                    configName,
                    check: 'Complétude',
                    status: 'fail',
                    message: `Champ requis manquant: ${field}`
                });
            } else {
                this.validationResults.push({
                    configName,
                    check: 'Complétude',
                    status: 'pass',
                    message: `Champ ${field} présent`
                });
            }
        }
    }

    validateUrls(config, configName) {
        const urls = [config.base_url, config.checkout_url].filter(Boolean);
        
        for (const url of urls) {
            try {
                new URL(url);
                this.validationResults.push({
                    configName,
                    check: 'URL',
                    status: 'pass',
                    message: `URL valide: ${url}`
                });
            } catch {
                this.validationResults.push({
                    configName,
                    check: 'URL',
                    status: 'fail',
                    message: `URL invalide: ${url}`
                });
            }
        }
        
        if (urls.length === 0) {
            this.validationResults.push({
                configName,
                check: 'URL',
                status: 'warning',
                message: 'Aucune URL configurée'
            });
        }
    }

    validateSelectors(config, configName) {
        const selectors = config.selectors || {};
        const importantSelectors = ['card', 'expiry', 'cvv', 'submit'];
        
        for (const sel of importantSelectors) {
            if (!selectors[sel]) {
                this.validationResults.push({
                    configName,
                    check: 'Sélecteurs',
                    status: 'warning',
                    message: `Sélecteur manquant: ${sel}`
                });
            } else {
                this.validationResults.push({
                    configName,
                    check: 'Sélecteurs',
                    status: 'pass',
                    message: `Sélecteur ${sel}: ${selectors[sel]}`
                });
            }
        }
    }

    validateTiming(config, configName) {
        const delay = config.default_delay || config.delay;
        
        if (delay && (delay < 50 || delay > 30000)) {
            this.validationResults.push({
                configName,
                check: 'Timing',
                status: 'warning',
                message: `Délai inhabituel: ${delay}ms (recommandé: 100-5000ms)`
            });
        } else if (delay) {
            this.validationResults.push({
                configName,
                check: 'Timing',
                status: 'pass',
                message: `Délai: ${delay}ms`
            });
        }
    }

    renderSummary() {
        const total = this.validationResults.length;
        const passed = this.validationResults.filter(r => r.status === 'pass').length;
        const warnings = this.validationResults.filter(r => r.status === 'warning').length;
        const failed = this.validationResults.filter(r => r.status === 'fail').length;
        
        return `
            <div class="summary-stats">
                <div class="summary-item pass">
                    <span class="summary-icon">✅</span>
                    <span class="summary-count">${passed}</span>
                    <span class="summary-label">Validé</span>
                </div>
                <div class="summary-item warning">
                    <span class="summary-icon">⚠️</span>
                    <span class="summary-count">${warnings}</span>
                    <span class="summary-label">Avertissements</span>
                </div>
                <div class="summary-item fail">
                    <span class="summary-icon">❌</span>
                    <span class="summary-count">${failed}</span>
                    <span class="summary-label">Échoué</span>
                </div>
                <div class="summary-item total">
                    <span class="summary-icon">📊</span>
                    <span class="summary-count">${total}</span>
                    <span class="summary-label">Total</span>
                </div>
            </div>
        `;
    }
}

SectionBase.register('validation', ValidationSection);
window.ValidationSection = ValidationSection;
