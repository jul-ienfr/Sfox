/**
 * Sandbox Section - Environnement de test isolé
 * Add-on standalone pour Camoufox Optimizer
 * 
 * Permet de tester configs, mocks API, simulations checkout, et profiling performance.
 * Utilise les APIs backend de addon-sandbox.
 */

class SandboxSection {
    constructor(container) {
        this.container = container;
        this.testResults = [];
        this.mockResponses = new Map();
        this.isRunning = false;
        this.pollInterval = null;
        this.profiles = [];
        this.configs = [];
    }

    init() {
        this.render();
        this.loadProfiles();
        this.loadConfigs();
        this.loadMocks();
        this.loadStatus();
    }

    // ========================================================================
    // Chargement des données
    // ========================================================================

    async loadProfiles() {
        try {
            console.log('[Sandbox] Chargement des profils...');
            const response = await fetch('/api/profiles');
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            console.log('[Sandbox] Profils reçus:', data);
            this.profiles = data.profiles || [];
            
            if (this.profiles.length === 0) {
                console.warn('[Sandbox] Aucun profil trouvé. Créez des profils dans data/profiles/');
            }
            
            this.updateProfileSelect();
        } catch (error) {
            console.error('[Sandbox] Erreur chargement profils:', error);
            this.profiles = [];
            this.updateProfileSelect();
        }
    }

    async loadConfigs() {
        try {
            console.log('[Sandbox] Chargement des configurations...');
            const response = await fetch('/api/configs');
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            console.log('[Sandbox] Configs reçues:', data);
            this.configs = data.configs || [];
            
            if (this.configs.length === 0) {
                console.warn('[Sandbox] Aucune config trouvée dans site_configs/');
            }
            
            this.updateConfigSelect();
        } catch (error) {
            console.error('[Sandbox] Erreur chargement configs:', error);
            this.configs = [];
            this.updateConfigSelect();
        }
    }

    async loadMocks() {
        try {
            const response = await fetch('/api/sandbox/mocks');
            const data = await response.json();
            if (data.success && data.data) {
                this.mockResponses.clear();
                data.data.forEach(mock => {
                    this.mockResponses.set(mock.endpoint, {
                        status: mock.status_code,
                        response: mock.response_body,
                        delay: mock.delay_ms
                    });
                });
                this.renderMockList();
            }
        } catch (error) {
            console.error('Erreur chargement mocks:', error);
        }
    }

    async loadStatus() {
        try {
            const response = await fetch('/api/sandbox/status');
            const data = await response.json();
            if (data.success && data.data) {
                this.isRunning = data.data.is_running;
                this.updateUIState();
                
                if (this.isRunning) {
                    this.startPolling();
                }
            }
        } catch (error) {
            console.error('Erreur chargement status:', error);
        }
    }

    updateProfileSelect() {
        const select = document.getElementById('sandbox-profile-select');
        if (!select) {
            console.error('[Sandbox] Element sandbox-profile-select non trouvé');
            return;
        }

        if (!this.profiles || this.profiles.length === 0) {
            select.innerHTML = '<option value="">⚠️ Aucun profil disponible</option>';
            return;
        }

        select.innerHTML = '<option value="">-- Sélectionner un profil --</option>' +
            this.profiles.map(p => 
                `<option value="${p.name}">${p.name}${p.email ? ` (${p.email})` : ''}</option>`
            ).join('');
        
        console.log(`[Sandbox] ${this.profiles.length} profil(s) chargé(s)`);
    }

    updateConfigSelect() {
        const select = document.getElementById('sandbox-config-select');
        if (!select) return;

        select.innerHTML = '<option value="">-- Sélectionner une config --</option>' +
            (this.configs || []).map(c => 
                `<option value="${c.name}">${c.name}</option>`
            ).join('');
    }

    // ========================================================================
    // Rendu de l'interface
    // ========================================================================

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
                            <button class="btn btn-primary" id="sandbox-start-btn" 
                                onclick="window.sandboxSection.startTest()">
                                ▶️ Démarrer Test
                            </button>
                            <button class="btn btn-secondary" id="sandbox-stop-btn" 
                                onclick="window.sandboxSection.stopTest()" disabled>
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

                            <div class="form-group">
                                <label for="mock-delay">Délai (ms)</label>
                                <input type="number" id="mock-delay" class="form-control" 
                                    placeholder="0" value="0" min="0" />
                            </div>

                            <div class="form-group" style="grid-column: 1 / -1;">
                                <label for="mock-response">Réponse JSON</label>
                                <textarea id="mock-response" class="form-control" rows="4" 
                                    placeholder='{"success": true, "data": {...}}'></textarea>
                            </div>
                        </div>

                        <div class="btn-group mt-2">
                            <button class="btn btn-primary btn-small" 
                                onclick="window.sandboxSection.addMock()">
                                ➕ Ajouter Mock
                            </button>
                            <button class="btn btn-secondary btn-small" 
                                onclick="window.sandboxSection.clearMocks()">
                                🗑️ Tout supprimer
                            </button>
                        </div>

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

                <!-- Section Historique -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📜 Historique des Tests</div>
                        <button class="btn btn-small" onclick="window.sandboxSection.loadHistory()">
                            🔄 Rafraîchir
                        </button>
                    </div>
                    <div class="card-body">
                        <div id="sandbox-history">
                            <p class="text-muted text-center">Chargement...</p>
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
                    background: var(--input-bg, #f5f5f5);
                    border-radius: var(--border-radius, 8px);
                    text-align: center;
                }

                .metric-label {
                    font-size: 0.8rem;
                    color: var(--text-muted, #6c757d);
                    margin-bottom: 0.5rem;
                }

                .metric-value {
                    font-size: 1.5rem;
                    font-weight: 600;
                    color: var(--primary-color, #007bff);
                }

                .mock-item {
                    padding: 0.75rem;
                    background: var(--input-bg, #f5f5f5);
                    border-radius: var(--border-radius, 8px);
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
                    background: var(--input-bg, #f5f5f5);
                    padding: 1rem;
                    border-radius: var(--border-radius, 8px);
                    font-family: 'Courier New', monospace;
                    font-size: 0.85rem;
                    max-height: 400px;
                    overflow-y: auto;
                }

                .test-log-entry {
                    padding: 0.25rem 0;
                    border-bottom: 1px solid var(--border-color, #dee2e6);
                }

                .test-log-entry:last-child {
                    border-bottom: none;
                }

                .test-log-time {
                    color: var(--text-muted, #6c757d);
                    margin-right: 0.5rem;
                }

                .test-log-success {
                    color: #10b981;
                }

                .test-log-error {
                    color: #ef4444;
                }

                .test-log-info {
                    color: var(--primary-color, #007bff);
                }

                .history-item {
                    padding: 0.75rem;
                    background: var(--input-bg, #f5f5f5);
                    border-radius: var(--border-radius, 8px);
                    margin-bottom: 0.5rem;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                }

                .history-item.success {
                    border-left: 3px solid #10b981;
                }

                .history-item.error {
                    border-left: 3px solid #ef4444;
                }

                .history-item.stopped {
                    border-left: 3px solid #f59e0b;
                }

                .history-info {
                    flex: 1;
                }

                .history-mode {
                    font-weight: 600;
                    margin-right: 0.5rem;
                }

                .history-time {
                    font-size: 0.8rem;
                    color: var(--text-muted, #6c757d);
                }
            </style>
        `;

        // Exposer l'instance globalement
        window.sandboxSection = this;
        
        // Charger l'historique
        this.loadHistory();
    }

    // ========================================================================
    // Gestion des Mocks
    // ========================================================================

    async addMock() {
        const endpoint = document.getElementById('mock-endpoint').value;
        const status = document.getElementById('mock-status').value;
        const delay = document.getElementById('mock-delay').value || 0;
        const response = document.getElementById('mock-response').value;

        if (!endpoint) {
            alert('Veuillez spécifier un endpoint');
            return;
        }

        let responseBody = {};
        try {
            if (response) {
                responseBody = JSON.parse(response);
            }
        } catch (error) {
            alert('JSON invalide: ' + error.message);
            return;
        }

        try {
            const res = await fetch('/api/sandbox/mocks', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    endpoint: endpoint,
                    status_code: parseInt(status),
                    response_body: responseBody,
                    delay_ms: parseInt(delay)
                })
            });

            const data = await res.json();
            if (data.success) {
                this.mockResponses.set(endpoint, {
                    status: parseInt(status),
                    response: responseBody,
                    delay: parseInt(delay)
                });
                this.renderMockList();
                this.log('Mock ajouté: ' + endpoint, 'success');

                // Clear inputs
                document.getElementById('mock-endpoint').value = '';
                document.getElementById('mock-response').value = '';
                document.getElementById('mock-delay').value = '0';
            } else {
                alert('Erreur: ' + data.error);
            }
        } catch (error) {
            alert('Erreur: ' + error.message);
        }
    }

    async removeMock(endpoint) {
        try {
            const res = await fetch('/api/sandbox/mocks/' + encodeURIComponent(endpoint), {
                method: 'DELETE'
            });

            const data = await res.json();
            if (data.success) {
                this.mockResponses.delete(endpoint);
                this.renderMockList();
                this.log('Mock supprimé: ' + endpoint, 'info');
            }
        } catch (error) {
            console.error('Erreur suppression mock:', error);
        }
    }

    async clearMocks() {
        try {
            const res = await fetch('/api/sandbox/mocks', {
                method: 'DELETE'
            });

            const data = await res.json();
            if (data.success) {
                this.mockResponses.clear();
                this.renderMockList();
                this.log('Tous les mocks supprimés', 'info');
            }
        } catch (error) {
            console.error('Erreur suppression mocks:', error);
        }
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
                        ${config.delay > 0 ? `<span class="badge badge-secondary ml-1">${config.delay}ms</span>` : ''}
                    </div>
                    <button class="btn btn-small" 
                        onclick="window.sandboxSection.removeMock('${endpoint}')">
                        🗑️
                    </button>
                </div>
            `).join('');
    }

    // ========================================================================
    // Gestion des Tests
    // ========================================================================

    async startTest() {
        const profile = document.getElementById('sandbox-profile-select').value;
        const config = document.getElementById('sandbox-config-select').value;
        const url = document.getElementById('sandbox-url').value;
        const mode = document.getElementById('sandbox-mode').value;

        if (!profile || !config || !url) {
            alert('Veuillez remplir tous les champs requis');
            return;
        }

        try {
            const res = await fetch('/api/sandbox/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ mode, profile, config, url })
            });

            const data = await res.json();
            if (data.success) {
                this.isRunning = true;
                this.testResults = [];
                this.updateUIState();
                this.updateStatus('running', '⏳ En cours...');
                
                this.log(`Démarrage test ${mode}`, 'info');
                this.log(`Profil: ${profile}`, 'info');
                this.log(`Config: ${config}`, 'info');
                this.log(`URL: ${url}`, 'info');
                
                // Démarrer le polling pour les mises à jour
                this.startPolling();
            } else {
                alert('Erreur: ' + data.error);
            }
        } catch (error) {
            alert('Erreur: ' + error.message);
        }
    }

    async stopTest() {
        try {
            const res = await fetch('/api/sandbox/stop', { method: 'POST' });
            const data = await res.json();
            
            if (data.success) {
                this.isRunning = false;
                this.stopPolling();
                this.updateUIState();
                this.updateStatus('warning', '⏸️ Arrêté');
                this.log('Test arrêté par l\'utilisateur', 'info');
            }
        } catch (error) {
            console.error('Erreur arrêt test:', error);
        }
    }

    startPolling() {
        if (this.pollInterval) return;
        
        this.pollInterval = setInterval(() => this.pollCurrentTest(), 1000);
    }

    stopPolling() {
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
            this.pollInterval = null;
        }
    }

    async pollCurrentTest() {
        try {
            const res = await fetch('/api/sandbox/current');
            const data = await res.json();
            
            if (data.success && data.data) {
                const test = data.data;
                
                // Mettre à jour les logs
                if (test.logs && test.logs.length > this.testResults.length) {
                    this.testResults = test.logs.map(log => ({
                        timestamp: new Date(log.time).toLocaleTimeString('fr-FR'),
                        message: log.message,
                        type: log.level
                    }));
                    this.renderResults();
                }
                
                // Mettre à jour les métriques si performance test
                if (test.metrics && Object.keys(test.metrics).length > 0) {
                    this.updatePerformanceMetrics(test.metrics);
                }
                
                // Vérifier si terminé
                if (test.status !== 'running') {
                    this.isRunning = false;
                    this.stopPolling();
                    this.updateUIState();
                    
                    if (test.status === 'success') {
                        this.updateStatus('success', '✅ Test terminé');
                    } else if (test.status === 'error') {
                        this.updateStatus('error', '❌ Erreur');
                    } else {
                        this.updateStatus('warning', '⏸️ Arrêté');
                    }
                    
                    this.loadHistory();
                }
            } else if (!data.data) {
                // Plus de test en cours
                this.isRunning = false;
                this.stopPolling();
                this.updateUIState();
            }
        } catch (error) {
            console.error('Erreur polling:', error);
        }
    }

    updatePerformanceMetrics(metrics) {
        const perfCard = document.getElementById('sandbox-performance');
        if (perfCard) perfCard.style.display = 'block';
        
        if (metrics.total_time_ms !== undefined) {
            document.getElementById('perf-total-time').textContent = metrics.total_time_ms + 'ms';
        }
        if (metrics.nav_time_ms !== undefined) {
            document.getElementById('perf-nav-time').textContent = metrics.nav_time_ms + 'ms';
        }
        if (metrics.interact_time_ms !== undefined) {
            document.getElementById('perf-interact-time').textContent = metrics.interact_time_ms + 'ms';
        }
        if (metrics.memory_mb !== undefined) {
            document.getElementById('perf-memory').textContent = metrics.memory_mb + ' MB';
        }
    }

    updateUIState() {
        const startBtn = document.getElementById('sandbox-start-btn');
        const stopBtn = document.getElementById('sandbox-stop-btn');
        
        if (startBtn) startBtn.disabled = this.isRunning;
        if (stopBtn) stopBtn.disabled = !this.isRunning;
    }

    // ========================================================================
    // Historique
    // ========================================================================

    async loadHistory() {
        try {
            const res = await fetch('/api/sandbox/results');
            const data = await res.json();
            
            const container = document.getElementById('sandbox-history');
            if (!container) return;
            
            if (!data.success || !data.data || data.data.length === 0) {
                container.innerHTML = '<p class="text-muted text-center">Aucun historique</p>';
                return;
            }
            
            container.innerHTML = data.data.slice(0, 20).map(test => {
                const startedAt = new Date(test.started_at).toLocaleString('fr-FR');
                const modeLabels = {
                    'dry-run': '🏃 Dry Run',
                    'mock-api': '🎭 Mock API',
                    'ab-test': '🔀 Test A/B',
                    'performance': '⚡ Performance'
                };
                
                return `
                    <div class="history-item ${test.status}">
                        <div class="history-info">
                            <span class="history-mode">${modeLabels[test.mode] || test.mode}</span>
                            <span class="badge badge-${test.status === 'success' ? 'success' : test.status === 'error' ? 'danger' : 'warning'}">${test.status}</span>
                            <br>
                            <span class="history-time">${startedAt} - ${test.config}</span>
                        </div>
                        <button class="btn btn-small" onclick="window.sandboxSection.viewTestDetails('${test.test_id}')">
                            👁️ Détails
                        </button>
                    </div>
                `;
            }).join('');
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    async viewTestDetails(testId) {
        try {
            // Récupérer les détails du test depuis l'API
            const response = await fetch(`/api/sandbox/test/${testId}`);
            const data = await response.json();
            
            if (data.error) {
                alert(`Erreur: ${data.error}`);
                return;
            }
            
            const test = data.test || data;
            
            // Créer le modal
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.id = 'test-details-modal';
            modal.innerHTML = `
                <div class="modal-backdrop" onclick="document.getElementById('test-details-modal').remove()"></div>
                <div class="modal-content" style="max-width: 700px;">
                    <div class="modal-header">
                        <h3>📋 Détails du test</h3>
                        <button class="btn-icon" onclick="document.getElementById('test-details-modal').remove()">✕</button>
                    </div>
                    <div class="modal-body">
                        <div class="test-details-grid">
                            <div class="detail-row">
                                <span class="detail-label">ID:</span>
                                <span class="detail-value">${test.test_id || testId}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Type:</span>
                                <span class="detail-value">${test.type || 'N/A'}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Statut:</span>
                                <span class="badge badge-${test.status === 'success' ? 'success' : test.status === 'running' ? 'warning' : 'danger'}">
                                    ${test.status || 'N/A'}
                                </span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Configuration:</span>
                                <span class="detail-value">${test.config || test.config_name || 'N/A'}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Profil:</span>
                                <span class="detail-value">${test.profile || 'N/A'}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Démarré:</span>
                                <span class="detail-value">${test.started_at ? new Date(test.started_at).toLocaleString('fr-FR') : 'N/A'}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Terminé:</span>
                                <span class="detail-value">${test.ended_at ? new Date(test.ended_at).toLocaleString('fr-FR') : 'En cours...'}</span>
                            </div>
                            <div class="detail-row">
                                <span class="detail-label">Durée:</span>
                                <span class="detail-value">${test.duration_seconds ? test.duration_seconds.toFixed(2) + 's' : 'N/A'}</span>
                            </div>
                        </div>
                        
                        ${test.phases_completed ? `
                        <div class="detail-section">
                            <h4>Phases complétées</h4>
                            <ul class="phases-list">
                                ${test.phases_completed.map(p => `<li>✓ ${p}</li>`).join('')}
                            </ul>
                        </div>
                        ` : ''}
                        
                        ${test.errors && test.errors.length > 0 ? `
                        <div class="detail-section">
                            <h4>Erreurs</h4>
                            <div class="errors-list">
                                ${test.errors.map(e => `<div class="error-item">❌ ${e}</div>`).join('')}
                            </div>
                        </div>
                        ` : ''}
                        
                        ${test.log && test.log.length > 0 ? `
                        <div class="detail-section">
                            <h4>Journal</h4>
                            <div class="test-log" style="max-height: 200px; overflow-y: auto;">
                                ${test.log.map(l => `<div class="log-entry">${l}</div>`).join('')}
                            </div>
                        </div>
                        ` : ''}
                        
                        ${test.result ? `
                        <div class="detail-section">
                            <h4>Résultat</h4>
                            <pre class="result-json">${JSON.stringify(test.result, null, 2)}</pre>
                        </div>
                        ` : ''}
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="document.getElementById('test-details-modal').remove()">Fermer</button>
                    </div>
                </div>
            `;
            
            // Supprimer l'ancien modal s'il existe
            const oldModal = document.getElementById('test-details-modal');
            if (oldModal) oldModal.remove();
            
            // Ajouter le style du modal si nécessaire
            if (!document.getElementById('test-details-style')) {
                const style = document.createElement('style');
                style.id = 'test-details-style';
                style.textContent = `
                    .test-details-grid { display: grid; gap: 0.75rem; }
                    .detail-row { display: flex; gap: 1rem; align-items: center; padding: 0.5rem 0; border-bottom: 1px solid var(--border-color); }
                    .detail-label { font-weight: 600; min-width: 120px; color: var(--text-secondary); }
                    .detail-value { color: var(--text-primary); }
                    .detail-section { margin-top: 1.5rem; }
                    .detail-section h4 { font-size: 0.9rem; margin-bottom: 0.75rem; color: var(--text-primary); }
                    .phases-list { margin: 0; padding-left: 1.5rem; }
                    .phases-list li { margin-bottom: 0.25rem; color: var(--success); }
                    .errors-list { background: rgba(239, 68, 68, 0.1); padding: 0.75rem; border-radius: 8px; }
                    .error-item { margin-bottom: 0.5rem; color: var(--danger); }
                    .log-entry { font-family: monospace; font-size: 0.8rem; padding: 0.25rem 0; border-bottom: 1px solid var(--border-color); }
                    .result-json { background: var(--bg-tertiary); padding: 1rem; border-radius: 8px; font-size: 0.8rem; overflow-x: auto; }
                `;
                document.head.appendChild(style);
            }
            
            document.body.appendChild(modal);
            modal.style.display = 'flex';
            
        } catch (error) {
            console.error('Erreur chargement détails test:', error);
            alert(`Erreur lors du chargement des détails: ${error.message}`);
        }
    }

    // ========================================================================
    // Utilitaires
    // ========================================================================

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
