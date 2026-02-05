/**
 * Section Lint - Config Linting Tool
 * Vérification et analyse de qualité des configs
 */

class LintSection {
    constructor(container) {
        this.container = container;
    }

    render() {
        if (!this.container) return;

        this.container.innerHTML = `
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
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Vérifier les sélecteurs manquants
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Valider la structure JSON
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Détecter les propriétés obsolètes
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Optimisations suggérées
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" style="margin-right: 0.5rem;">
                                Vérifier la compatibilité multi-sites
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" style="margin-right: 0.5rem;">
                                Analyse de performance
                            </label>
                        </div>
                    </div>

                    <button class="btn btn-primary" onclick="window.lintSection?.runLint()">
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

        // Charger les configs disponibles
        this.loadConfigs();
        window.lintSection = this;
    }

    async loadConfigs() {
        try {
            const response = await fetch('/api/configs');
            const data = await response.json();
            const select = document.getElementById('lint-config-select');
            
            if (select && data.configs) {
                data.configs.forEach(config => {
                    const option = document.createElement('option');
                    option.value = config.name;
                    option.textContent = config.name;
                    select.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Erreur chargement configs:', error);
        }
    }

    async runLint() {
        const configName = document.getElementById('lint-config-select')?.value;
        if (!configName) {
            alert('Veuillez sélectionner une configuration');
            return;
        }

        const resultsDiv = document.getElementById('lint-results');
        const issuesDiv = document.getElementById('lint-issues');
        const scoreSpan = document.getElementById('lint-score');

        // Simulation de résultats de lint
        const issues = [
            { severity: 'error', message: 'Sélecteur "submit_button" manquant dans phase "payment"', line: 45 },
            { severity: 'warning', message: 'Timeout de 5000ms peut être trop court pour sites lents', line: 12 },
            { severity: 'info', message: 'Considérer l\'utilisation de "wait_for_network_idle"', line: 78 },
            { severity: 'warning', message: 'Propriété "legacy_mode" obsolète, utiliser "compatibility_mode"', line: 23 }
        ];

        const errorCount = issues.filter(i => i.severity === 'error').length;
        const warningCount = issues.filter(i => i.severity === 'warning').length;
        const score = Math.max(0, 100 - (errorCount * 20) - (warningCount * 5));

        if (resultsDiv) resultsDiv.style.display = 'block';
        
        if (scoreSpan) {
            scoreSpan.textContent = `Score: ${score}/100`;
            scoreSpan.className = `card-badge ${score >= 80 ? 'badge-success' : score >= 60 ? 'badge-warning' : 'badge-danger'}`;
        }

        if (issuesDiv) {
            issuesDiv.innerHTML = `
                <div style="margin-bottom: 1rem;">
                    <strong>Résumé:</strong> ${errorCount} erreur(s), ${warningCount} warning(s), ${issues.length - errorCount - warningCount} info(s)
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
                                <span>${issue.message}</span>
                            </div>
                            <code style="font-size: 0.85rem;">Ligne ${issue.line}</code>
                        </div>
                    </div>
                `).join('')}
            `;
        }
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = LintSection;
}
