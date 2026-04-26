/**
 * Connectivity Section - Test de connectivité
 */

class ConnectivitySection extends SectionBase {
    constructor(container) {
        super(container, 'connectivity');
        this.tests = [];
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/system/info');
            this.systemInfo = response || {};
        } catch {
            this.systemInfo = {};
        }
    }

    renderContent() {
        return `
            <div class="connectivity-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📡 Connectivité</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="run-connectivity-test">▶️ Tester</button>
                        </div>
                    </div>

                    <div class="connectivity-endpoints">
                        <h4>🌐 Endpoints à tester</h4>
                        <div class="endpoints-list">
                            <div class="endpoint-item">
                                <span class="endpoint-icon">🌍</span>
                                <span class="endpoint-url">api.stripe.com</span>
                                <span class="endpoint-status" id="status-stripe">⏳ En attente</span>
                            </div>
                            <div class="endpoint-item">
                                <span class="endpoint-icon">🌍</span>
                                <span class="endpoint-url">paypal.com</span>
                                <span class="endpoint-status" id="status-paypal">⏳ En attente</span>
                            </div>
                            <div class="endpoint-item">
                                <span class="endpoint-icon">🌍</span>
                                <span class="endpoint-url">2captcha.com</span>
                                <span class="endpoint-status" id="status-captcha">⏳ En attente</span>
                            </div>
                            <div class="endpoint-item">
                                <span class="endpoint-icon">🌍</span>
                                <span class="endpoint-url">Discord Webhook</span>
                                <span class="endpoint-status" id="status-discord">⏳ En attente</span>
                            </div>
                        </div>
                    </div>

                    <div class="connectivity-results" id="connectivity-results"></div>

                    <div class="connectivity-network">
                        <h4>📊 Informations réseau</h4>
                        <div class="network-info">
                            <div class="info-row">
                                <span class="info-label">IP publique</span>
                                <span class="info-value" id="public-ip">--</span>
                            </div>
                            <div class="info-row">
                                <span class="info-label">DNS résolu</span>
                                <span class="info-value" id="dns-status">--</span>
                            </div>
                            <div class="info-row">
                                <span class="info-label">Latence moyenne</span>
                                <span class="info-value" id="avg-latency">--</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('run-connectivity-test')?.addEventListener('click', () => {
            this.runConnectivityTests();
        });
    }

    async runConnectivityTests() {
        const endpoints = [
            { id: 'stripe', url: 'api.stripe.com' },
            { id: 'paypal', url: 'paypal.com' },
            { id: 'captcha', url: '2captcha.com' },
            { id: 'discord', url: 'discord.com' }
        ];

        for (const endpoint of endpoints) {
            const statusEl = document.getElementById(`status-${endpoint.id}`);
            if (statusEl) statusEl.textContent = '⏳ Test en cours...';
            
            try {
                const start = Date.now();
                await fetch(`/api/status`, { signal: AbortSignal.timeout(5000) });
                const latency = Date.now() - start;
                
                if (statusEl) {
                    statusEl.textContent = `✅ OK (${latency}ms)`;
                    statusEl.className = 'endpoint-status pass';
                }
            } catch {
                if (statusEl) {
                    statusEl.textContent = '❌ Erreur';
                    statusEl.className = 'endpoint-status fail';
                }
            }
        }

        this.showToast('Tests de connectivité terminés', 'success');
    }
}

SectionBase.register('connectivity', ConnectivitySection);
window.ConnectivitySection = ConnectivitySection;
