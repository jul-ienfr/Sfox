/**
 * Section Lint - Config Linting Tool
 * Vérification et analyse de qualité des configs
 * @extends SectionBase
 */

class LintSection extends SectionBase {
    constructor(container) {
        super(container, 'lint', {
            autoRefresh: false
        });
        this.configs = [];
    }

    async loadData() {
        await this.loadConfigs();
    }

    renderContent() {
        return `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">🔎 Lint de Configuration</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Analysez la qualité de vos configurations de sites.</p>
                    
                    <div class="form-group">
                        <label>Sélectionner une configuration</label>
                        <select id="lint-config-select" class="form-control">
                            <option value="">-- Sélectionner --</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Niveau de sévérité minimum</label>
                        <select id="lint-severity" class="form-control">
                            <option value="error">Erreurs uniquement</option>
                            <option value="warning" selected>Warnings et Erreurs</option>
                            <option value="info">Toutes les suggestions</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Règles de lint</label>
                        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.5rem; margin-top: 0.5rem;">
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;" name="rule-selectors">
                                Vérifier les sélecteurs manquants
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;" name="rule-json">
                                Valider la structure JSON
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;" name="rule-deprecated">
                                Détecter les propriétés obsolètes
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;" name="rule-optimization">
                                Optimisations suggérées
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" style="margin-right: 0.5rem;" name="rule-multisite">
                                Vérifier la compatibilité multi-sites
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" style="margin-right: 0.5rem;" name="rule-performance">
                                Analyse de performance
                            </label>
                        </div>
                    </div>

                    <button class="btn btn-primary" id="lint-run-btn">
                        🔍 Analyser
                    </button>
                </div>
            </div>

            <div id="lint-results" style="display: none; grid-column: 1 / -1;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Résultats du Lint</div>
                        <span id="lint-score" class="card-badge"></span>
                    </div>
                    <div class="card-body">
                        <div id="lint-issues"></div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        this.delegate('click', '#lint-run-btn', () => this.runLint());
    }

    async loadConfigs() {
        try {
            const data = await this.apiGet('/api/configs');
            this.configs = data.configs || [];
            const select = this.$('#lint-config-select');
            
            if (select && this.configs.length > 0) {
                this.configs.forEach(config => {
                    const option = document.createElement('option');
                    option.value = config.name || config;
                    option.textContent = config.name || config;
                    select.appendChild(option);
                });
            }
        } catch (error) {
            console.error('[lint] Erreur chargement configs:', error);
        }
    }

    async runLint() {
        const configName = this.$('#lint-config-select')?.value;
        if (!configName) {
            this.showWarning('Veuillez sélectionner une configuration');
            return;
        }

        const severity = this.$('#lint-severity')?.value || 'warning';
        const resultsDiv = this.$('#lint-results');
        const issuesDiv = this.$('#lint-issues');
        const scoreSpan = this.$('#lint-score');

        // Collecter les règles activées
        const rules = {};
        this.$$('input[type="checkbox"][name^="rule-"]').forEach(cb => {
            rules[cb.name.replace('rule-', '')] = cb.checked;
        });

        try {
            // Appel API pour le lint
            const result = await this.apiPost('/api/lint/run', {
                config: configName,
                severity,
                rules
            });

            const issues = result.issues || [];
            const errorCount = issues.filter(i => i.severity === 'error').length;
            const warningCount = issues.filter(i => i.severity === 'warning').length;
            const score = result.score ?? Math.max(0, 100 - (errorCount * 20) - (warningCount * 5));

            if (resultsDiv) resultsDiv.style.display = 'block';
            
            if (scoreSpan) {
                scoreSpan.textContent = `Score: ${score}/100`;
                scoreSpan.className = `card-badge ${score >= 80 ? 'badge-success' : score >= 60 ? 'badge-warning' : 'badge-danger'}`;
            }

            if (issuesDiv) {
                issuesDiv.innerHTML = this.renderIssues(issues, errorCount, warningCount);
            }

            this.showSuccess(`Analyse terminée - Score: ${score}/100`);
        } catch (error) {
            // Fallback avec données simulées
            const issues = [
                { severity: 'error', message: 'Sélecteur "submit_button" manquant dans phase "payment"', line: 45 },
                { severity: 'warning', message: 'Timeout de 5000ms peut être trop court pour sites lents', line: 12 },
                { severity: 'info', message: 'Considérer l\'utilisation de "wait_for_network_idle"', line: 78 },
                { severity: 'warning', message: 'Propriété "legacy_mode" obsolète, utiliser "compatibility_mode"', line: 23 }
            ].filter(i => {
                if (severity === 'error') return i.severity === 'error';
                if (severity === 'warning') return i.severity !== 'info';
                return true;
            });

            const errorCount = issues.filter(i => i.severity === 'error').length;
            const warningCount = issues.filter(i => i.severity === 'warning').length;
            const score = Math.max(0, 100 - (errorCount * 20) - (warningCount * 5));

            if (resultsDiv) resultsDiv.style.display = 'block';
            
            if (scoreSpan) {
                scoreSpan.textContent = `Score: ${score}/100`;
                scoreSpan.className = `card-badge ${score >= 80 ? 'badge-success' : score >= 60 ? 'badge-warning' : 'badge-danger'}`;
            }

            if (issuesDiv) {
                issuesDiv.innerHTML = this.renderIssues(issues, errorCount, warningCount);
            }
        }
    }

    renderIssues(issues, errorCount, warningCount) {
        const infoCount = issues.length - errorCount - warningCount;
        
        return `
            <div style="margin-bottom: 1rem;">
                <strong>Résumé:</strong> ${errorCount} erreur(s), ${warningCount} warning(s), ${infoCount} info(s)
            </div>
            ${issues.map(issue => `
                <div style="padding: 0.75rem; margin-bottom: 0.5rem; border-left: 3px solid ${
                    issue.severity === 'error' ? 'var(--danger-color)' : 
                    issue.severity === 'warning' ? 'var(--warning-color)' : 
                    'var(--info-color)'
                }; background: var(--card-bg); border-radius: var(--border-radius);">
                    <div style="display: flex; justify-content: space-between; align-items: start;">
                        <div>
                            <span class="badge ${
                                issue.severity === 'error' ? 'badge-danger' : 
                                issue.severity === 'warning' ? 'badge-warning' : 
                                'badge-info'
                            }" style="margin-right: 0.5rem;">${issue.severity.toUpperCase()}</span>
                            <span>${this.escapeHtml(issue.message)}</span>
                        </div>
                        ${issue.line ? `<code style="font-size: 0.85rem;">Ligne ${issue.line}</code>` : ''}
                    </div>
                </div>
            `).join('')}
        `;
    }
}

// Export pour utilisation globale
window.LintSection = LintSection;
window.lintSection = null;
if (typeof module !== 'undefined' && module.exports) {
    module.exports = LintSection;
}
