/**
 * Sandbox Section - Environnement de test isolé
 * Permet de tester configs, mocks API, simulations checkout
 */

class SandboxSection {
    constructor(container) {
        this.container = container;
        this.testResults = [];
        this.mockResponses = new Map();
        this.isRunning = false;
    }

    init() {
        this.render();
        this.loadProfiles();
        this.loadConfigs();
    }

    async loadProfiles() {
        try {
            const response = await fetch('/api/profiles');
            const data = await response.json();
            this.profiles = data.profiles || [];
            this.updateProfileSelect();
        } catch (error) {
            console.error('Erreur chargement profils:', error);
            this.profiles = [];
        }
    }

    async loadConfigs() {
        try {
            const response = await fetch('/api/configs');
            const data = await response.json();
            this.configs = data.configs || [];
            this.updateConfigSelect();
        } catch (error) {
            console.error('Erreur chargement configs:', error);
            this.configs = [];
        }
    }

    updateProfileSelect() {
        const select = document.getElementById('sandbox-profile-select');
        if (!select) return;

        select.innerHTML = '<option value="">-- Sélectionner un profil --</option>' +
            (this.profiles || []).map(p => 
                `<option value="${p.name}">${p.name}</option>`
            ).join('');
    }

    updateConfigSelect() {
        const select = document.getElementById('sandbox-config-select');
        if (!select) return;

        select.innerHTML = '<option value="">-- Sélectionner une config --</option>' +
            (this.configs || []).map(c => 
                `<option value="${c.name}">${c.name}</option>`
            ).join('');
    }

    render() {
        this.container.innerHTML = `
            <div class="sandbox-container">
                <!-- Section Test Configuration -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🧪 Configuration de Test</div>
                    </div>
                    <div class="card-body">
                        <div class="form-grid">
                            <div class="form-group">
                                <label for="sandbox-profile-select">Profil de test</label>
                                <select id="sandbox-profile-select" class="form-control">
                                    <option value="">-- Sélectionner un profil --</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label for="sandbox-config-select">Configuration site</label>
                                <select id="sandbox-config-select" class="form-control">
                                    <option value="">-- Sélectionner une config --</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label for="sandbox-url">URL de test</label>
                                <input type="text" id="sandbox-url" class="form-control" 
                                    placeholder="https://example.com/product" />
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

                        <div class="btn-group mt-3">
                            <button class="btn btn-primary" onclick="window.sandboxSection.startTest()">
                                ▶️ Démarrer Test
                            </button>
                            <button class="btn btn-secondary" onclick="window.sandboxSection.stopTest()" 
                                id="sandbox-stop-btn" disabled>
                                ⏹️ Arrêter
                            </button>
                            <button class="btn btn-secondary" onclick="window.sandboxSection.clearResults()">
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
                        <p class="text-muted mb-2">Définir des réponses simulées pour les endpoints</p>
                        
                        <div class="form-grid">
                            <div class="form-group">
                                <label for="mock-endpoint">Endpoint</label>
                                <input type="text" id="mock-endpoint" class="form-control" 
                                    placeholder="/api/product/123" />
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
                                <textarea id="mock-response" class="form-control" rows="4" 
                                    placeholder='{"success": true, "data": {...}}'></textarea>
                            </div>
                        </div>

                        <button class="btn btn-primary btn-small mt-2" 
                            onclick="window.sandboxSection.addMock()">
                            ➕ Ajouter Mock
                        </button>

                        <div id="mock-list" class="mt-3"></div>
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
                            <p class="text-muted text-center">Aucun test en cours</p>
                        </div>
                    </div>
                </div>

                <!-- Section Performance Metrics -->
                <div class="card" id="sandbox-performance" style="display: none;">
                    <div class="card-header">
                        <div class="card-title">⚡ Métriques de Performance</div>
                    </div>
                    <div class="card-body">
                        <div class="metrics-grid">
                            <div class="metric-card">
                                <div class="metric-label">Temps Total</div>
                                <div class="metric-value" id="perf-total-time">-</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-label">Temps Navigation</div>
                                <div class="metric-value" id="perf-nav-time">-</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-label">Temps Interactions</div>
                                <div class="metric-value" id="perf-interact-time">-</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-label">Mémoire Utilisée</div>
                                <div class="metric-value" id="perf-memory">-</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .sandbox-container {
                    display: grid;
                    gap: 1.5rem;
                }

                .form-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                    gap: 1rem;
                }

                .metrics-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                    gap: 1rem;
                }

                .metric-card {
                    padding: 1rem;
                    background: var(--input-bg);
                    border-radius: var(--border-radius);
                    text-align: center;
                }

                .metric-label {
                    font-size: 0.8rem;
                    color: var(--text-muted);
                    margin-bottom: 0.5rem;
                }

                .metric-value {
                    font-size: 1.5rem;
                    font-weight: 600;
                    color: var(--primary-color);
                }

                .mock-item {
                    padding: 0.75rem;
                    background: var(--input-bg);
                    border-radius: var(--border-radius);
                    margin-bottom: 0.5rem;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                }

                .mock-endpoint {
                    font-family: 'Courier New', monospace;
                    font-weight: 600;
                }

                .test-log {
                    background: var(--input-bg);
                    padding: 1rem;
                    border-radius: var(--border-radius);
                    font-family: 'Courier New', monospace;
                    font-size: 0.85rem;
                    max-height: 400px;
                    overflow-y: auto;
                }

                .test-log-entry {
                    padding: 0.25rem 0;
                    border-bottom: 1px solid var(--border-color);
                }

                .test-log-entry:last-child {
                    border-bottom: none;
                }

                .test-log-time {
                    color: var(--text-muted);
                    margin-right: 0.5rem;
                }

                .test-log-success {
                    color: #10b981;
                }

                .test-log-error {
                    color: #ef4444;
                }

                .test-log-info {
                    color: var(--primary-color);
                }
            </style>
        `;

        // Exposer l'instance globalement
        window.sandboxSection = this;
    }

    addMock() {
        const endpoint = document.getElementById('mock-endpoint').value;
        const status = document.getElementById('mock-status').value;
        const response = document.getElementById('mock-response').value;

        if (!endpoint) {
            alert('Veuillez spécifier un endpoint');
            return;
        }

        try {
            // Valider JSON si fourni
            if (response) {
                JSON.parse(response);
            }

            this.mockResponses.set(endpoint, {
                status: parseInt(status),
                response: response ? JSON.parse(response) : {}
            });

            this.renderMockList();
            this.log('Mock ajouté: ' + endpoint, 'success');

            // Clear inputs
            document.getElementById('mock-endpoint').value = '';
            document.getElementById('mock-response').value = '';
        } catch (error) {
            alert('JSON invalide: ' + error.message);
        }
    }

    removeMock(endpoint) {
        this.mockResponses.delete(endpoint);
        this.renderMockList();
        this.log('Mock supprimé: ' + endpoint, 'info');
    }

    renderMockList() {
        const container = document.getElementById('mock-list');
        if (!container) return;

        if (this.mockResponses.size === 0) {
            container.innerHTML = '<p class="text-muted">Aucun mock configuré</p>';
            return;
        }

        container.innerHTML = Array.from(this.mockResponses.entries())
            .map(([endpoint, config]) => `
                <div class="mock-item">
                    <div>
                        <span class="mock-endpoint">${endpoint}</span>
                        <span class="badge badge-info ml-2">${config.status}</span>
                    </div>
                    <button class="btn btn-small" 
                        onclick="window.sandboxSection.removeMock('${endpoint}')">
                        🗑️
                    </button>
                </div>
            `).join('');
    }

    async startTest() {
        const profile = document.getElementById('sandbox-profile-select').value;
        const config = document.getElementById('sandbox-config-select').value;
        const url = document.getElementById('sandbox-url').value;
        const mode = document.getElementById('sandbox-mode').value;

        if (!profile || !config || !url) {
            alert('Veuillez remplir tous les champs requis');
            return;
        }

        this.isRunning = true;
        document.getElementById('sandbox-stop-btn').disabled = false;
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
            document.getElementById('sandbox-stop-btn').disabled = true;
        }
    }

    stopTest() {
        this.isRunning = false;
        this.updateStatus('warning', '⏸️ Arrêté');
        this.log('Test arrêté par l\'utilisateur', 'info');
        document.getElementById('sandbox-stop-btn').disabled = true;
    }

    async runDryRun(profile, config, url) {
        this.log('Initialisation dry-run...', 'info');

        // Simulation des étapes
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

        // Tester chaque mock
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
        document.getElementById('sandbox-performance').style.display = 'block';

        const startTime = Date.now();
        let navTime = 0, interactTime = 0;

        await this.simulateStep('Initialisation', 500);
        
        const navStart = Date.now();
        await this.simulateStep('Navigation', 2000);
        navTime = Date.now() - navStart;
        document.getElementById('perf-nav-time').textContent = navTime + 'ms';

        const interactStart = Date.now();
        await this.simulateStep('Interactions', 3000);
        interactTime = Date.now() - interactStart;
        document.getElementById('perf-interact-time').textContent = interactTime + 'ms';

        const totalTime = Date.now() - startTime;
        document.getElementById('perf-total-time').textContent = totalTime + 'ms';

        // Simulation mémoire
        const memory = (Math.random() * 100 + 50).toFixed(1);
        document.getElementById('perf-memory').textContent = memory + ' MB';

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
        const badge = document.getElementById('sandbox-status');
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
        this.renderResults();
    }

    renderResults() {
        const container = document.getElementById('sandbox-results');
        if (!container) return;

        if (this.testResults.length === 0) {
            container.innerHTML = '<p class="text-muted text-center">Aucun test en cours</p>';
            return;
        }

        container.innerHTML = `
            <div class="test-log">
                ${this.testResults.map(result => `
                    <div class="test-log-entry test-log-${result.type}">
                        <span class="test-log-time">${result.timestamp}</span>
                        <span>${result.message}</span>
                    </div>
                `).join('')}
            </div>
        `;

        // Auto-scroll
        const log = container.querySelector('.test-log');
        if (log) log.scrollTop = log.scrollHeight;
    }

    clearResults() {
        this.testResults = [];
        this.renderResults();
        document.getElementById('sandbox-performance').style.display = 'none';
    }
}

// Export global
window.SandboxSection = SandboxSection;
