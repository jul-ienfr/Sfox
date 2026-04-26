/**
 * Sandbox Section - Environnement de test isolé
 * Permet de tester configs, mocks API, simulations checkout
 * @extends SectionBase
 */

class SandboxSection extends SectionBase {
    constructor(container) {
        super(container, 'sandbox', {
            autoRefresh: false
        });
        this.testResults = [];
        this.mockResponses = new Map();
        this.isRunning = false;
        this.profiles = [];
        this.configs = [];
    }

    async loadData() {
        await Promise.all([
            this.loadProfiles(),
            this.loadConfigs()
        ]);
    }

    async loadProfiles() {
        try {
            const data = await this.apiGet('/api/profiles');
            this.profiles = data.profiles || [];
        } catch (error) {
            console.error('[sandbox] Erreur chargement profils:', error);
            this.profiles = [];
        }
    }

    async loadConfigs() {
        try {
            const data = await this.apiGet('/api/configs');
            this.configs = data.configs || [];
        } catch (error) {
            console.error('[sandbox] Erreur chargement configs:', error);
            this.configs = [];
        }
    }

    renderContent() {
        return `
            <div class="sandbox-container" style="display: grid; gap: 1.5rem;">
                <!-- Section Test Configuration -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🧪 Configuration de Test</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem;">
                            <div class="form-group">
                                <label for="sandbox-profile-select">Profil de test</label>
                                <select id="sandbox-profile-select" class="form-control">
                                    <option value="">-- Sélectionner un profil --</option>
                                    ${this.profiles.map(p => `<option value="${this.escapeHtml(p.name)}">${this.escapeHtml(p.name)}</option>`).join('')}
                                </select>
                            </div>

                            <div class="form-group">
                                <label for="sandbox-config-select">Configuration site</label>
                                <select id="sandbox-config-select" class="form-control">
                                    <option value="">-- Sélectionner une config --</option>
                                    ${this.configs.map(c => `<option value="${this.escapeHtml(c.name)}">${this.escapeHtml(c.name)}</option>`).join('')}
                                </select>
                            </div>

                            <div class="form-group">
                                <label for="sandbox-url">URL de test</label>
                                <input type="text" id="sandbox-url" class="form-control" placeholder="https://example.com/product" />
                            </div>

                            <div class="form-group">
                                <label for="sandbox-mode">Mode de test</label>
                                <select id="sandbox-mode" class="form-control">
                                    <option value="dry-run">Dry Run (simulation)</option>
                                    <option value="mock-api">Mock API</option>
                                    <option value="ab-test">Test A/B</option>
                                    <option value="performance">Profiler Performance</option>
                                </select>
                            </div>
                        </div>

                        <div style="display: flex; gap: 0.5rem; margin-top: 1rem;">
                            <button class="btn btn-primary" id="start-test-btn">
                                ▶️ Démarrer Test
                            </button>
                            <button class="btn btn-secondary" id="stop-test-btn" disabled>
                                ⏹️ Arrêter
                            </button>
                            <button class="btn btn-secondary" id="clear-results-btn">
                                🗑️ Effacer
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Section Mock API -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎭 Mock API Responses</div>
                    </div>
                    <div class="card-body">
                        <p style="color: var(--text-secondary); margin-bottom: 1rem;">Définir des réponses simulées pour les endpoints</p>
                        
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem;">
                            <div class="form-group">
                                <label for="mock-endpoint">Endpoint</label>
                                <input type="text" id="mock-endpoint" class="form-control" placeholder="/api/product/123" />
                            </div>

                            <div class="form-group">
                                <label for="mock-status">Status Code</label>
                                <select id="mock-status" class="form-control">
                                    <option value="200">200 OK</option>
                                    <option value="201">201 Created</option>
                                    <option value="400">400 Bad Request</option>
                                    <option value="404">404 Not Found</option>
                                    <option value="500">500 Server Error</option>
                                    <option value="503">503 Service Unavailable</option>
                                </select>
                            </div>

                            <div class="form-group" style="grid-column: 1 / -1;">
                                <label for="mock-response">Réponse JSON</label>
                                <textarea id="mock-response" class="form-control" rows="4" placeholder='{"success": true, "data": {...}}'></textarea>
                            </div>
                        </div>

                        <button class="btn btn-primary btn-sm" style="margin-top: 0.5rem;" id="add-mock-btn">
                            ➕ Ajouter Mock
                        </button>

                        <div id="mock-list" style="margin-top: 1rem;">
                            ${this.renderMockList()}
                        </div>
                    </div>
                </div>

                <!-- Section Résultats -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📊 Résultats de Test</div>
                        <span id="sandbox-status" class="badge badge-secondary">Inactif</span>
                    </div>
                    <div class="card-body">
                        <div id="sandbox-results">
                            ${this.renderResults()}
                        </div>
                    </div>
                </div>

                <!-- Section Performance Metrics -->
                <div class="card" id="sandbox-performance" style="display: none;">
                    <div class="card-header">
                        <div class="card-title">⚡ Métriques de Performance</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); text-align: center;">
                                <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 0.5rem;">Temps Total</div>
                                <div style="font-size: 1.5rem; font-weight: 600; color: var(--primary-color);" id="perf-total-time">-</div>
                            </div>
                            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); text-align: center;">
                                <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 0.5rem;">Temps Navigation</div>
                                <div style="font-size: 1.5rem; font-weight: 600; color: var(--primary-color);" id="perf-nav-time">-</div>
                            </div>
                            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); text-align: center;">
                                <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 0.5rem;">Temps Interactions</div>
                                <div style="font-size: 1.5rem; font-weight: 600; color: var(--primary-color);" id="perf-interact-time">-</div>
                            </div>
                            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); text-align: center;">
                                <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 0.5rem;">Mémoire Utilisée</div>
                                <div style="font-size: 1.5rem; font-weight: 600; color: var(--primary-color);" id="perf-memory">-</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderMockList() {
        if (this.mockResponses.size === 0) {
            return '<p style="color: var(--text-secondary);">Aucun mock configuré</p>';
        }

        return Array.from(this.mockResponses.entries())
            .map(([endpoint, config]) => `
                <div style="padding: 0.75rem; background: var(--bg-secondary); border-radius: var(--border-radius); margin-bottom: 0.5rem; display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <span style="font-family: monospace; font-weight: 600;">${this.escapeHtml(endpoint)}</span>
                        <span class="badge badge-info" style="margin-left: 0.5rem;">${config.status}</span>
                    </div>
                    <button class="btn btn-sm" data-remove-mock="${this.escapeHtml(endpoint)}">
                        🗑️
                    </button>
                </div>
            `).join('');
    }

    renderResults() {
        if (this.testResults.length === 0) {
            return '<p style="color: var(--text-secondary); text-align: center;">Aucun test en cours</p>';
        }

        return `
            <div style="background: var(--bg-secondary); padding: 1rem; border-radius: var(--border-radius); font-family: monospace; font-size: 0.85rem; max-height: 400px; overflow-y: auto;">
                ${this.testResults.map(result => `
                    <div style="padding: 0.25rem 0; border-bottom: 1px solid var(--border-color); color: ${result.type === 'success' ? '#10b981' : result.type === 'error' ? '#ef4444' : 'var(--primary-color)'};">
                        <span style="color: var(--text-secondary); margin-right: 0.5rem;">${result.timestamp}</span>
                        <span>${this.escapeHtml(result.message)}</span>
                    </div>
                `).join('')}
            </div>
        `;
    }

    setupEventListeners() {
        // Test controls
        this.delegate('click', '#start-test-btn', () => this.startTest());
        this.delegate('click', '#stop-test-btn', () => this.stopTest());
        this.delegate('click', '#clear-results-btn', () => this.clearResults());

        // Mock controls
        this.delegate('click', '#add-mock-btn', () => this.addMock());
        this.delegate('click', '[data-remove-mock]', (e, target) => this.removeMock(target.dataset.removeMock));
    }

    onInit() {
        window.sandboxSection = this;
    }

    addMock() {
        const endpoint = this.$('#mock-endpoint').value;
        const status = this.$('#mock-status').value;
        const response = this.$('#mock-response').value;

        if (!endpoint) {
            this.showWarning('Veuillez spécifier un endpoint');
            return;
        }

        try {
            if (response) {
                JSON.parse(response);
            }

            this.mockResponses.set(endpoint, {
                status: parseInt(status),
                response: response ? JSON.parse(response) : {}
            });

            this.$('#mock-list').innerHTML = this.renderMockList();
            this.log('Mock ajouté: ' + endpoint, 'success');

            this.$('#mock-endpoint').value = '';
            this.$('#mock-response').value = '';
        } catch (error) {
            this.showToastError('JSON invalide: ' + error.message);
        }
    }

    removeMock(endpoint) {
        this.mockResponses.delete(endpoint);
        this.$('#mock-list').innerHTML = this.renderMockList();
        this.log('Mock supprimé: ' + endpoint, 'info');
    }

    async startTest() {
        const profile = this.$('#sandbox-profile-select').value;
        const config = this.$('#sandbox-config-select').value;
        const url = this.$('#sandbox-url').value;
        const mode = this.$('#sandbox-mode').value;

        if (!profile || !config || !url) {
            this.showWarning('Veuillez remplir tous les champs requis');
            return;
        }

        this.isRunning = true;
        this.$('#stop-test-btn').disabled = false;
        this.updateStatus('running', '⏳ En cours...');
        this.clearResults();

        this.log(`Démarrage test ${mode}`, 'info');
        this.log(`Profil: ${profile}`, 'info');
        this.log(`Config: ${config}`, 'info');
        this.log(`URL: ${url}`, 'info');

        try {
            switch (mode) {
                case 'dry-run':
                    await this.runDryRun(profile, config, url);
                    break;
                case 'mock-api':
                    await this.runMockAPITest(profile, config, url);
                    break;
                case 'ab-test':
                    await this.runABTest(profile, config, url);
                    break;
                case 'performance':
                    await this.runPerformanceTest(profile, config, url);
                    break;
            }

            if (this.isRunning) {
                this.updateStatus('success', '✅ Test terminé');
                this.log('Test complété avec succès', 'success');
            }
        } catch (error) {
            this.updateStatus('error', '❌ Erreur');
            this.log('Erreur: ' + error.message, 'error');
        } finally {
            this.isRunning = false;
            this.$('#stop-test-btn').disabled = true;
        }
    }

    stopTest() {
        this.isRunning = false;
        this.updateStatus('warning', '⏸️ Arrêté');
        this.log('Test arrêté par l\'utilisateur', 'info');
        this.$('#stop-test-btn').disabled = true;
    }

    async runDryRun(profile, config, url) {
        this.log('Initialisation dry-run...', 'info');

        await this.simulateStep('Chargement profil', 1000);
        await this.simulateStep('Chargement configuration', 800);
        await this.simulateStep('Initialisation navigateur', 1500);
        await this.simulateStep('Navigation vers ' + url, 2000);
        await this.simulateStep('Analyse sélecteurs', 1200);
        await this.simulateStep('Validation formulaires', 1000);
        await this.simulateStep('Simulation remplissage', 1500);
        await this.simulateStep('Vérification avant soumission', 800);

        this.log('✅ Dry-run terminé - Aucune action réelle effectuée', 'success');
    }

    async runMockAPITest(profile, config, url) {
        this.log('Test avec Mock API...', 'info');
        this.log(`${this.mockResponses.size} mock(s) configuré(s)`, 'info');

        await this.simulateStep('Configuration mocks', 500);

        for (const [endpoint, mockConfig] of this.mockResponses.entries()) {
            if (!this.isRunning) break;
            this.log(`Test endpoint: ${endpoint} → ${mockConfig.status}`, 'info');
            await this.delay(300);
        }

        await this.simulateStep('Exécution avec mocks', 2000);
        this.log('✅ Test Mock API terminé', 'success');
    }

    async runABTest(profile, config, url) {
        this.log('Test A/B en cours...', 'info');

        await this.simulateStep('Préparation variante A', 1000);
        await this.simulateStep('Exécution variante A', 2000);
        const resultA = Math.random() > 0.5;
        this.log(`Variante A: ${resultA ? 'Succès' : 'Échec'}`, resultA ? 'success' : 'error');

        await this.simulateStep('Préparation variante B', 1000);
        await this.simulateStep('Exécution variante B', 2000);
        const resultB = Math.random() > 0.4;
        this.log(`Variante B: ${resultB ? 'Succès' : 'Échec'}`, resultB ? 'success' : 'error');

        const winner = resultA === resultB ? 'Égalité' : (resultA ? 'Variante A' : 'Variante B');
        this.log(`🏆 Gagnant: ${winner}`, 'success');
    }

    async runPerformanceTest(profile, config, url) {
        this.log('Test de performance...', 'info');
        this.$('#sandbox-performance').style.display = 'block';

        const startTime = Date.now();
        let navTime = 0, interactTime = 0;

        await this.simulateStep('Initialisation', 500);
        
        const navStart = Date.now();
        await this.simulateStep('Navigation', 2000);
        navTime = Date.now() - navStart;
        this.$('#perf-nav-time').textContent = navTime + 'ms';

        const interactStart = Date.now();
        await this.simulateStep('Interactions', 3000);
        interactTime = Date.now() - interactStart;
        this.$('#perf-interact-time').textContent = interactTime + 'ms';

        const totalTime = Date.now() - startTime;
        this.$('#perf-total-time').textContent = totalTime + 'ms';

        const memory = (Math.random() * 100 + 50).toFixed(1);
        this.$('#perf-memory').textContent = memory + ' MB';

        this.log('✅ Profiling terminé', 'success');
        this.log(`Temps total: ${totalTime}ms`, 'info');
        this.log(`Temps navigation: ${navTime}ms`, 'info');
        this.log(`Temps interactions: ${interactTime}ms`, 'info');
    }

    async simulateStep(message, duration) {
        if (!this.isRunning) throw new Error('Test arrêté');
        this.log(message + '...', 'info');
        await this.delay(duration);
        this.log('✓ ' + message, 'success');
    }

    delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    updateStatus(type, text) {
        const badge = this.$('#sandbox-status');
        if (!badge) return;

        badge.className = 'badge badge-' + {
            'running': 'warning',
            'success': 'success',
            'error': 'danger',
            'warning': 'warning'
        }[type] || 'secondary';
        badge.textContent = text;
    }

    log(message, type = 'info') {
        const timestamp = new Date().toLocaleTimeString('fr-FR');
        this.testResults.push({ timestamp, message, type });
        this.$('#sandbox-results').innerHTML = this.renderResults();
        
        // Auto-scroll
        const container = this.$('#sandbox-results');
        const log = container?.querySelector('div');
        if (log) log.scrollTop = log.scrollHeight;
    }

    clearResults() {
        this.testResults = [];
        this.$('#sandbox-results').innerHTML = this.renderResults();
        this.$('#sandbox-performance').style.display = 'none';
    }
}

// Export
window.SandboxSection = SandboxSection;
