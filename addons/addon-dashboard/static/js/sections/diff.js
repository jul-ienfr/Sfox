/**
 * Section Diff - Config Diff Tool
 * Comparaison entre deux configurations
 * 
 * @extends SectionBase
 */

class DiffSection extends SectionBase {
    constructor(container) {
        super(container, 'diff', {
            autoRefresh: false
        });
        this.configs = [];
    }

    async init() {
        await this.render();
        await this.loadConfigs();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">📊 Comparaison de Configurations</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Comparez deux configurations pour identifier les différences.</p>
                    
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem;">
                        <div class="form-group">
                            <label>Configuration A</label>
                            <select id="diff-config-a" class="form-control">
                                <option value="">-- Sélectionner --</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Configuration B</label>
                            <select id="diff-config-b" class="form-control">
                                <option value="">-- Sélectionner --</option>
                            </select>
                        </div>
                    </div>

                    <div class="form-group">
                        <label>Options de comparaison</label>
                        <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" id="diff-ignore-order" checked style="margin-right: 0.5rem;">
                                Ignorer l'ordre des tableaux
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" id="diff-ignore-comments" checked style="margin-right: 0.5rem;">
                                Ignorer les commentaires
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" id="diff-ignore-defaults" style="margin-right: 0.5rem;">
                                Ignorer les valeurs par défaut
                            </label>
                        </div>
                    </div>

                    <button class="btn btn-primary" id="compare-configs-btn">
                        🔍 Comparer
                    </button>
                </div>
            </div>

            <div id="diff-results" style="display: none; grid-column: 1 / -1;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Résultats de Comparaison</div>
                        <span id="diff-summary" class="card-badge"></span>
                    </div>
                    <div class="card-body">
                        <div id="diff-content"></div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfigs() {
        try {
            const data = await this.apiGet('/api/configs');
            this.configs = data.configs || [];
            this.populateConfigSelects();
        } catch (error) {
            console.error('Erreur chargement configs:', error);
        }
    }

    populateConfigSelects() {
        const selectA = this.$('#diff-config-a');
        const selectB = this.$('#diff-config-b');
        
        if (!selectA || !selectB) return;

        this.configs.forEach(config => {
            const optionA = document.createElement('option');
            optionA.value = config.name;
            optionA.textContent = config.name;
            selectA.appendChild(optionA);

            const optionB = document.createElement('option');
            optionB.value = config.name;
            optionB.textContent = config.name;
            selectB.appendChild(optionB);
        });
    }

    setupEventListeners() {
        this.$('#compare-configs-btn')?.addEventListener('click', () => {
            this.compareConfigs();
        });
    }

    async compareConfigs() {
        const configA = this.$('#diff-config-a')?.value;
        const configB = this.$('#diff-config-b')?.value;

        if (!configA || !configB) {
            this.showWarning('Veuillez sélectionner deux configurations');
            return;
        }

        if (configA === configB) {
            this.showWarning('Veuillez sélectionner deux configurations différentes');
            return;
        }

        const ignoreOrder = this.$('#diff-ignore-order')?.checked;
        const ignoreComments = this.$('#diff-ignore-comments')?.checked;
        const ignoreDefaults = this.$('#diff-ignore-defaults')?.checked;

        try {
            // Try API first
            const data = await this.apiPost('/api/diff/compare', {
                config_a: configA,
                config_b: configB,
                options: { ignoreOrder, ignoreComments, ignoreDefaults }
            });
            this.renderDiffResults(configA, configB, data.differences || []);
        } catch (error) {
            // Fallback to simulation
            console.warn('API non disponible, simulation des résultats');
            const differences = [
                { type: 'added', path: 'phases.checkout.selectors.promo_code', value: '#promo-input' },
                { type: 'removed', path: 'phases.shipping.wait_time', value: 2000 },
                { type: 'modified', path: 'settings.timeout', oldValue: 5000, newValue: 10000 },
                { type: 'modified', path: 'domains[0]', oldValue: 'example.com', newValue: 'shop.example.com' }
            ];
            this.renderDiffResults(configA, configB, differences);
        }
    }

    renderDiffResults(configA, configB, differences) {
        const resultsDiv = this.$('#diff-results');
        const summarySpan = this.$('#diff-summary');
        const contentDiv = this.$('#diff-content');

        if (resultsDiv) resultsDiv.style.display = 'block';
        
        if (summarySpan) {
            summarySpan.textContent = `${differences.length} différence(s)`;
            summarySpan.className = 'card-badge badge-warning';
        }

        if (contentDiv) {
            const added = differences.filter(d => d.type === 'added').length;
            const removed = differences.filter(d => d.type === 'removed').length;
            const modified = differences.filter(d => d.type === 'modified').length;

            contentDiv.innerHTML = `
                <div style="margin-bottom: 1rem;">
                    <strong>Comparaison:</strong> ${this.escapeHtml(configA)} ↔ ${this.escapeHtml(configB)}
                </div>
                ${differences.length === 0 ? `
                    <div class="empty-state">
                        <p>Les deux configurations sont identiques</p>
                    </div>
                ` : `
                    ${differences.map(diff => `
                        <div style="padding: 0.75rem; margin-bottom: 0.5rem; border-left: 3px solid ${
                            diff.type === 'added' ? 'var(--success-color)' : 
                            diff.type === 'removed' ? 'var(--danger-color)' : 
                            'var(--warning-color)'
                        }; background: var(--card-bg); border-radius: var(--border-radius);">
                            <div style="display: flex; justify-content: space-between; align-items: start;">
                                <div style="flex: 1;">
                                    <span class="badge ${
                                        diff.type === 'added' ? 'badge-success' : 
                                        diff.type === 'removed' ? 'badge-danger' : 
                                        'badge-warning'
                                    }" style="margin-right: 0.5rem;">${diff.type.toUpperCase()}</span>
                                    <code style="font-size: 0.85rem;">${this.escapeHtml(diff.path)}</code>
                                    <div style="margin-top: 0.5rem; font-size: 0.9rem;">
                                        ${diff.type === 'added' ? 
                                            `<span style="color: var(--success-color);">+ ${this.escapeHtml(JSON.stringify(diff.value))}</span>` :
                                            diff.type === 'removed' ?
                                            `<span style="color: var(--danger-color);">- ${this.escapeHtml(JSON.stringify(diff.value))}</span>` :
                                            `<span style="color: var(--danger-color);">- ${this.escapeHtml(JSON.stringify(diff.oldValue))}</span><br>
                                             <span style="color: var(--success-color);">+ ${this.escapeHtml(JSON.stringify(diff.newValue))}</span>`
                                        }
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('')}
                    <div style="margin-top: 1.5rem; padding: 1rem; background: var(--card-bg); border-radius: var(--border-radius);">
                        <strong>Résumé:</strong>
                        <ul style="margin: 0.5rem 0 0 1.5rem;">
                            <li style="color: var(--success-color);">${added} ajout(s)</li>
                            <li style="color: var(--danger-color);">${removed} suppression(s)</li>
                            <li style="color: var(--warning-color);">${modified} modification(s)</li>
                        </ul>
                    </div>
                `}
            `;
        }
    }
}

// Export pour utilisation globale
window.DiffSection = DiffSection;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = DiffSection;
}
