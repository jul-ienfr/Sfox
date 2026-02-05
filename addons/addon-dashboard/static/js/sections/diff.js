/**
 * Section Diff - Config Diff Tool
 * Comparaison entre deux configurations
 */

class DiffSection {
    constructor(container) {
        this.container = container;
    }

    render() {
        if (!this.container) return;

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
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Ignorer l'ordre des tableaux
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" checked style="margin-right: 0.5rem;">
                                Ignorer les commentaires
                            </label>
                            <label style="display: flex; align-items: center;">
                                <input type="checkbox" style="margin-right: 0.5rem;">
                                Ignorer les valeurs par défaut
                            </label>
                        </div>
                    </div>

                    <button class="btn btn-primary" onclick="window.diffSection?.comparConfigs()">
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

        // Charger les configs disponibles
        this.loadConfigs();
        window.diffSection = this;
    }

    async loadConfigs() {
        try {
            const response = await fetch('/api/configs');
            const data = await response.json();
            const selectA = document.getElementById('diff-config-a');
            const selectB = document.getElementById('diff-config-b');
            
            if (data.configs) {
                data.configs.forEach(config => {
                    if (selectA) {
                        const optionA = document.createElement('option');
                        optionA.value = config.name;
                        optionA.textContent = config.name;
                        selectA.appendChild(optionA);
                    }
                    if (selectB) {
                        const optionB = document.createElement('option');
                        optionB.value = config.name;
                        optionB.textContent = config.name;
                        selectB.appendChild(optionB);
                    }
                });
            }
        } catch (error) {
            console.error('Erreur chargement configs:', error);
        }
    }

    async comparConfigs() {
        const configA = document.getElementById('diff-config-a')?.value;
        const configB = document.getElementById('diff-config-b')?.value;

        if (!configA || !configB) {
            alert('Veuillez sélectionner deux configurations');
            return;
        }

        if (configA === configB) {
            alert('Veuillez sélectionner deux configurations différentes');
            return;
        }

        const resultsDiv = document.getElementById('diff-results');
        const summarySpan = document.getElementById('diff-summary');
        const contentDiv = document.getElementById('diff-content');

        // Simulation de résultats
        const differences = [
            { type: 'added', path: 'phases.checkout.selectors.promo_code', value: '#promo-input' },
            { type: 'removed', path: 'phases.shipping.wait_time', value: 2000 },
            { type: 'modified', path: 'settings.timeout', oldValue: 5000, newValue: 10000 },
            { type: 'modified', path: 'domains[0]', oldValue: 'example.com', newValue: 'shop.example.com' }
        ];

        if (resultsDiv) resultsDiv.style.display = 'block';
        
        if (summarySpan) {
            summarySpan.textContent = `${differences.length} différence(s)`;
            summarySpan.className = 'card-badge badge-warning';
        }

        if (contentDiv) {
            contentDiv.innerHTML = `
                <div style="margin-bottom: 1rem;">
                    <strong>Comparaison:</strong> ${configA} ↔ ${configB}
                </div>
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
                                <code style="font-size: 0.85rem;">${diff.path}</code>
                                <div style="margin-top: 0.5rem; font-size: 0.9rem;">
                                    ${diff.type === 'added' ? 
                                        `<span style="color: var(--success-color);">+ ${JSON.stringify(diff.value)}</span>` :
                                        diff.type === 'removed' ?
                                        `<span style="color: var(--danger-color);">- ${JSON.stringify(diff.value)}</span>` :
                                        `<span style="color: var(--danger-color);">- ${JSON.stringify(diff.oldValue)}</span><br>
                                         <span style="color: var(--success-color);">+ ${JSON.stringify(diff.newValue)}</span>`
                                    }
                                </div>
                            </div>
                        </div>
                    </div>
                `).join('')}
                <div style="margin-top: 1.5rem; padding: 1rem; background: var(--card-bg); border-radius: var(--border-radius);">
                    <strong>Résumé:</strong>
                    <ul style="margin: 0.5rem 0 0 1.5rem;">
                        <li style="color: var(--success-color);">${differences.filter(d => d.type === 'added').length} ajout(s)</li>
                        <li style="color: var(--danger-color);">${differences.filter(d => d.type === 'removed').length} suppression(s)</li>
                        <li style="color: var(--warning-color);">${differences.filter(d => d.type === 'modified').length} modification(s)</li>
                    </ul>
                </div>
            `;
        }
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = DiffSection;
}
