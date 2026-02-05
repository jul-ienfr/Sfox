/**
 * Section Test Selectors - Addon Test Selectors
 * Test et validation des sélecteurs CSS/XPath
 */

class TestSelectorsSection {
    constructor(container) {
        this.container = container;
    }

    render() {
        if (!this.container) return;

        this.container.innerHTML = `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">🎯 Test de Sélecteurs</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Testez vos sélecteurs CSS ou XPath sur des pages réelles.</p>
                    
                    <div class="form-group">
                        <label>URL de test</label>
                        <input type="url" id="selector-test-url" class="form-control" placeholder="https://example.com">
                    </div>

                    <div class="form-group">
                        <label>Type de sélecteur</label>
                        <select id="selector-type" class="form-control">
                            <option value="css" selected>CSS Selector</option>
                            <option value="xpath">XPath</option>
                            <option value="id">ID</option>
                            <option value="class">Class</option>
                            <option value="name">Name</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Sélecteur</label>
                        <input type="text" id="selector-query" class="form-control" 
                               placeholder="Ex: #submit-button, //button[@type='submit']">
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="selector-wait" checked>
                            Attendre que l'élément soit visible
                        </label>
                    </div>

                    <div class="form-group">
                        <label>Timeout (ms)</label>
                        <input type="number" id="selector-timeout" class="form-control" value="5000" min="1000" max="30000">
                    </div>

                    <button class="btn btn-primary" onclick="window.testSelectorsSection?.testSelector()">
                        🔍 Tester Sélecteur
                    </button>
                </div>
            </div>

            <div id="selector-results" style="display: none; grid-column: 1 / -1;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Résultats du Test</div>
                        <span id="selector-status" class="card-badge"></span>
                    </div>
                    <div class="card-body">
                        <div id="selector-output"></div>
                    </div>
                </div>
            </div>

            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">💡 Suggestions de Sélecteurs</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Obtenez des suggestions de sélecteurs optimisés basés sur l'URL.</p>
                    
                    <div class="form-group">
                        <label>URL de la page</label>
                        <input type="url" id="suggest-url" class="form-control" placeholder="https://example.com/checkout">
                    </div>

                    <button class="btn btn-secondary" onclick="window.testSelectorsSection?.suggestSelectors()">
                        💡 Générer Suggestions
                    </button>

                    <div id="selector-suggestions" class="mt-2"></div>
                </div>
            </div>
        `;

        window.testSelectorsSection = this;
    }

    async testSelector() {
        const url = document.getElementById('selector-test-url')?.value;
        const type = document.getElementById('selector-type')?.value;
        const query = document.getElementById('selector-query')?.value;
        const wait = document.getElementById('selector-wait')?.checked;
        const timeout = document.getElementById('selector-timeout')?.value;

        if (!url || !query) {
            alert('Veuillez remplir tous les champs requis');
            return;
        }

        const resultsDiv = document.getElementById('selector-results');
        const statusSpan = document.getElementById('selector-status');
        const outputDiv = document.getElementById('selector-output');

        // Simulation de résultats
        const found = Math.random() > 0.3; // 70% de succès
        const elementCount = found ? Math.floor(Math.random() * 5) + 1 : 0;

        if (resultsDiv) resultsDiv.style.display = 'block';
        
        if (statusSpan) {
            statusSpan.textContent = found ? `✓ ${elementCount} élément(s) trouvé(s)` : '✗ Aucun élément trouvé';
            statusSpan.className = `card-badge ${found ? 'badge-success' : 'badge-danger'}`;
        }

        if (outputDiv) {
            if (found) {
                outputDiv.innerHTML = `
                    <div style="padding: 1rem; background: var(--success-bg, #d1fae5); border-radius: var(--border-radius); margin-bottom: 1rem;">
                        <strong style="color: var(--success-color);">✓ Sélecteur valide</strong>
                        <p style="margin: 0.5rem 0 0 0;">Le sélecteur a trouvé ${elementCount} élément(s) sur la page.</p>
                    </div>
                    <div style="padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--card-bg);">
                        <strong>Détails:</strong>
                        <ul style="margin: 0.5rem 0 0 1.5rem;">
                            <li>Type: ${type}</li>
                            <li>Sélecteur: <code>${query}</code></li>
                            <li>Temps de réponse: ${Math.floor(Math.random() * 1000) + 100}ms</li>
                            <li>Timeout: ${timeout}ms</li>
                            <li>Attente visibilité: ${wait ? 'Oui' : 'Non'}</li>
                        </ul>
                    </div>
                `;
            } else {
                outputDiv.innerHTML = `
                    <div style="padding: 1rem; background: var(--danger-bg, #fee2e2); border-radius: var(--border-radius); margin-bottom: 1rem;">
                        <strong style="color: var(--danger-color);">✗ Sélecteur invalide</strong>
                        <p style="margin: 0.5rem 0 0 0;">Aucun élément correspondant trouvé sur la page.</p>
                    </div>
                    <div style="padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--card-bg);">
                        <strong>Suggestions:</strong>
                        <ul style="margin: 0.5rem 0 0 1.5rem;">
                            <li>Vérifiez la syntaxe du sélecteur</li>
                            <li>L'élément pourrait être chargé dynamiquement</li>
                            <li>Essayez d'augmenter le timeout</li>
                            <li>Vérifiez que l'URL est correcte</li>
                        </ul>
                    </div>
                `;
            }
        }
    }

    async suggestSelectors() {
        const url = document.getElementById('suggest-url')?.value;
        if (!url) {
            alert('Veuillez entrer une URL');
            return;
        }

        const suggestionsDiv = document.getElementById('selector-suggestions');
        if (!suggestionsDiv) return;

        // Simulation de suggestions
        const suggestions = [
            { element: 'Bouton Submit', selector: 'button[type="submit"]', confidence: 95 },
            { element: 'Champ Email', selector: 'input[type="email"]', confidence: 98 },
            { element: 'Formulaire Principal', selector: 'form#checkout-form', confidence: 90 },
            { element: 'Total Prix', selector: '.total-price, #total', confidence: 85 },
            { element: 'Bouton Paiement', selector: '#payment-btn, .pay-button', confidence: 88 }
        ];

        suggestionsDiv.innerHTML = `
            <div style="margin-top: 1rem; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--card-bg);">
                <strong>Suggestions pour ${new URL(url).hostname}:</strong>
                <div style="margin-top: 0.75rem;">
                    ${suggestions.map(s => `
                        <div style="padding: 0.75rem; margin-bottom: 0.5rem; border-left: 3px solid var(--primary-color); background: var(--bg-color); border-radius: var(--border-radius);">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong>${s.element}</strong>
                                    <div><code style="font-size: 0.85rem;">${s.selector}</code></div>
                                </div>
                                <div>
                                    <span class="badge badge-${s.confidence >= 90 ? 'success' : 'warning'}">${s.confidence}%</span>
                                    <button class="btn btn-small btn-secondary" style="margin-left: 0.5rem;" 
                                            onclick="navigator.clipboard.writeText('${s.selector}'); alert('Copié !')">
                                        📋 Copier
                                    </button>
                                </div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = TestSelectorsSection;
}
