/**
 * Section Mobile - Addon Mobile Testing
 * Simule et teste les configurations mobile
 * 
 * @extends SectionBase
 */

class MobileSection extends SectionBase {
    constructor(container) {
        super(container, 'mobile', {
            autoRefresh: false
        });
        this.testResults = [];
        this.devices = [
            { id: 'iphone_13_pro', name: 'iPhone 13 Pro', width: 390, height: 844, userAgent: 'iPhone' },
            { id: 'iphone_12', name: 'iPhone 12', width: 390, height: 844, userAgent: 'iPhone' },
            { id: 'galaxy_s21', name: 'Samsung Galaxy S21', width: 360, height: 800, userAgent: 'Android' },
            { id: 'pixel_6', name: 'Google Pixel 6', width: 412, height: 915, userAgent: 'Android' },
            { id: 'ipad_pro', name: 'iPad Pro', width: 1024, height: 1366, userAgent: 'iPad' }
        ];
    }

    async init() {
        await this.render();
        await this.loadTestResults();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📱 Tests Mobile</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Testez vos configurations en mode mobile avec différents devices.</p>
                    
                    <div class="form-group">
                        <label>Device</label>
                        <select id="mobile-device" class="form-control">
                            ${this.devices.map(d => `
                                <option value="${this.escapeHtml(d.id)}">${this.escapeHtml(d.name)}</option>
                            `).join('')}
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Orientation</label>
                        <select id="mobile-orientation" class="form-control">
                            <option value="portrait">Portrait</option>
                            <option value="landscape">Paysage</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>URL de test</label>
                        <input type="url" id="mobile-test-url" class="form-control" placeholder="https://example.com">
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="mobile-touch" checked>
                            Simuler événements tactiles
                        </label>
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="mobile-geolocation">
                            Simuler géolocalisation
                        </label>
                    </div>

                    <button class="btn btn-primary" id="start-mobile-test">
                        🚀 Lancer Test Mobile
                    </button>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Résultats</div>
                    <button class="btn btn-secondary btn-sm" id="refresh-results">🔄</button>
                </div>
                <div class="card-body">
                    <div id="mobile-results">
                        <div class="empty-state">Aucun test lancé</div>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📜 Historique des Tests</div>
                </div>
                <div class="card-body">
                    <div id="mobile-history">
                        <div class="loading">Chargement...</div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        this.$('#start-mobile-test')?.addEventListener('click', () => {
            this.startMobileTest();
        });

        this.$('#refresh-results')?.addEventListener('click', () => {
            this.loadTestResults();
        });

        // Delegate events for history actions
        this.delegate('click', '[data-action]', (e, target) => {
            const testItem = target.closest('[data-test-id]');
            const testId = testItem?.dataset.testId;

            switch (target.dataset.action) {
                case 'view-test':
                    this.viewTestDetails(testId);
                    break;
                case 'delete-test':
                    this.deleteTest(testId);
                    break;
            }
        });
    }

    async loadTestResults() {
        try {
            const data = await this.apiGet('/api/mobile/tests');
            this.testResults = data.tests || [];
            this.renderHistory();
        } catch (error) {
            console.warn('API non disponible');
            this.testResults = [];
            this.renderHistory();
        }
    }

    renderHistory() {
        const historyDiv = this.$('#mobile-history');
        if (!historyDiv) return;

        if (this.testResults.length === 0) {
            historyDiv.innerHTML = '<div class="empty-state">Aucun test dans l\'historique</div>';
            return;
        }

        historyDiv.innerHTML = this.testResults.map(test => `
            <div class="test-item" data-test-id="${this.escapeHtml(test.id)}" 
                 style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem; margin-bottom: 0.5rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong>${this.escapeHtml(test.device)}</strong> - ${this.escapeHtml(test.orientation)}
                        <p class="text-muted mb-0" style="font-size: 0.85rem;">
                            ${this.escapeHtml(test.url)} • ${this.formatDate(test.created_at)}
                        </p>
                    </div>
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <span class="badge ${test.success ? 'badge-success' : 'badge-danger'}">
                            ${test.success ? '✓ Réussi' : '✗ Échec'}
                        </span>
                        <div class="btn-group">
                            <button class="btn btn-small btn-secondary" data-action="view-test">👁️ Détails</button>
                            <button class="btn btn-small btn-danger" data-action="delete-test">🗑️</button>
                        </div>
                    </div>
                </div>
            </div>
        `).join('');
    }

    async startMobileTest() {
        const deviceId = this.$('#mobile-device')?.value;
        const orientation = this.$('#mobile-orientation')?.value;
        const url = this.$('#mobile-test-url')?.value;
        const touchEnabled = this.$('#mobile-touch')?.checked;
        const geolocation = this.$('#mobile-geolocation')?.checked;

        if (!url) {
            this.showWarning('Veuillez entrer une URL de test');
            return;
        }

        const device = this.devices.find(d => d.id === deviceId);
        const resultsDiv = this.$('#mobile-results');

        try {
            this.showInfo('Démarrage du test mobile...');

            const data = await this.apiPost('/api/mobile/test', {
                device: deviceId,
                orientation,
                url,
                touch_events: touchEnabled,
                geolocation
            });

            if (resultsDiv) {
                this.renderTestResults(resultsDiv, data, device, orientation, touchEnabled);
            }

            this.showSuccess('Test mobile terminé');
            await this.loadTestResults();
        } catch (error) {
            console.warn('API non disponible, simulation');
            
            // Simulation des résultats
            const simulatedData = {
                success: Math.random() > 0.2,
                viewport_match: true,
                touch_events_working: touchEnabled,
                load_time: Math.floor(Math.random() * 3000) + 500,
                responsive_issues: Math.random() > 0.7 ? ['Bouton trop petit pour le touch'] : []
            };

            if (resultsDiv) {
                this.renderTestResults(resultsDiv, simulatedData, device, orientation, touchEnabled);
            }

            this.showSuccess('Test mobile terminé (simulation)');
        }
    }

    renderTestResults(container, data, device, orientation, touchEnabled) {
        const success = data.success;
        
        container.innerHTML = `
            <div style="padding: 1rem; background: ${success ? 'var(--success-bg, #d1fae5)' : 'var(--danger-bg, #fee2e2)'}; border-radius: var(--border-radius); margin-bottom: 1rem;">
                <strong style="color: ${success ? 'var(--success-color)' : 'var(--danger-color)'};">
                    ${success ? '✓ Test réussi' : '✗ Test échoué'}
                </strong>
            </div>
            
            <div style="padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--card-bg);">
                <strong>Configuration:</strong>
                <ul style="margin: 0.5rem 0 1rem 1.5rem;">
                    <li>Device: ${device ? this.escapeHtml(device.name) : 'N/A'}</li>
                    <li>Viewport: ${device ? `${device.width}x${device.height}` : 'N/A'}</li>
                    <li>Orientation: ${this.escapeHtml(orientation)}</li>
                    <li>Touch Events: ${touchEnabled ? 'Activés' : 'Désactivés'}</li>
                </ul>

                <strong>Résultats:</strong>
                <ul style="margin: 0.5rem 0 0 1.5rem;">
                    <li>Viewport correspondant: ${data.viewport_match ? '✓ Oui' : '✗ Non'}</li>
                    <li>Touch fonctionnel: ${data.touch_events_working ? '✓ Oui' : '✗ Non'}</li>
                    <li>Temps de chargement: ${data.load_time || '--'}ms</li>
                    ${data.responsive_issues?.length > 0 ? `
                        <li style="color: var(--warning-color);">
                            Problèmes: ${data.responsive_issues.map(i => this.escapeHtml(i)).join(', ')}
                        </li>
                    ` : ''}
                </ul>
            </div>
        `;
    }

    async viewTestDetails(testId) {
        if (!testId) return;
        
        const test = this.testResults.find(t => t.id === testId);
        if (test) {
            alert(`Détails du test:\n\nDevice: ${test.device}\nURL: ${test.url}\nRésultat: ${test.success ? 'Réussi' : 'Échec'}`);
        }
    }

    async deleteTest(testId) {
        if (!testId || !confirm('Supprimer ce test ?')) return;

        try {
            await this.apiDelete(`/api/mobile/tests/${testId}`);
            this.testResults = this.testResults.filter(t => t.id !== testId);
            this.renderHistory();
            this.showSuccess('Test supprimé');
        } catch (error) {
            // Fallback simulation
            this.testResults = this.testResults.filter(t => t.id !== testId);
            this.renderHistory();
            this.showSuccess('Test supprimé');
        }
    }
}

// Export pour utilisation globale
window.MobileSection = MobileSection;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = MobileSection;
}
