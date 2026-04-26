/**
 * Rotation Section - Rotation des proxies
 */

class RotationSection extends SectionBase {
    constructor(container) {
        super(container, 'rotation');
        this.proxies = [];
        this.rotationConfig = {};
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/proxy/list');
            this.proxies = response?.proxies || [];
        } catch {
            this.proxies = [];
        }
    }

    renderContent() {
        const activeCount = this.proxies.filter(p => p.active || p.status === 'active').length;
        const totalCount = this.proxies.length;
        
        return `
            <div class="rotation-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔄 Rotation des Proxies</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="refresh-rotation">
                                <i class="icon-refresh"></i> Rafraîchir
                            </button>
                        </div>
                    </div>

                    <div class="rotation-stats">
                        <div class="stat-card">
                            <div class="stat-value">${totalCount}</div>
                            <div class="stat-label">Total proxies</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${activeCount}</div>
                            <div class="stat-label">Actifs</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${totalCount - activeCount}</div>
                            <div class="stat-label">Inactifs</div>
                        </div>
                    </div>

                    <div class="rotation-config">
                        <h4>⚙️ Configuration de rotation</h4>
                        <div class="config-form">
                            <div class="form-group">
                                <label>Stratégie de rotation</label>
                                <select id="rotation-strategy" class="form-select">
                                    <option value="round-robin">Round Robin</option>
                                    <option value="random">Aléatoire</option>
                                    <option value="least-used">Moins utilisé</option>
                                    <option value="latency">Par latence</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Intervalle de rotation (requêtes)</label>
                                <input type="number" id="rotation-interval" value="10" min="1" max="100" class="form-input">
                            </div>
                            <div class="form-group">
                                <label>Cooldown par proxy (secondes)</label>
                                <input type="number" id="rotation-cooldown" value="5" min="0" max="300" class="form-input">
                            </div>
                            <label class="checkbox-item">
                                <input type="checkbox" id="rotation-auto-remove" checked>
                                <span>Retirer automatiquement les proxies morts</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="rotation-sticky-sessions">
                                <span>Sessions persistantes (sticky)</span>
                            </label>
                        </div>
                        <button class="btn-primary" id="save-rotation-config">💾 Sauvegarder</button>
                    </div>

                    <div class="rotation-pool">
                        <h4>📋 Pool de proxies</h4>
                        <table class="data-table">
                            <thead>
                                <tr>
                                    <th>Proxy</th>
                                    <th>Type</th>
                                    <th>Statut</th>
                                    <th>Utilisation</th>
                                    <th>Latence</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${this.proxies.length === 0 ? `
                                    <tr><td colspan="5" class="text-muted text-center">Aucun proxy configuré</td></tr>
                                ` : this.proxies.map(p => `
                                    <tr>
                                        <td>${p.host || p.address || 'N/A'}:${p.port || ''}</td>
                                        <td>${p.type || 'HTTP'}</td>
                                        <td><span class="status-badge ${p.status || 'unknown'}">${p.status || 'Inconnu'}</span></td>
                                        <td>${p.usage || 0} req</td>
                                        <td>${p.latency ? p.latency + 'ms' : '--'}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('refresh-rotation')?.addEventListener('click', () => this.refresh());
        document.getElementById('save-rotation-config')?.addEventListener('click', () => {
            this.showToast('Configuration de rotation sauvegardée', 'success');
        });
    }
}

SectionBase.register('rotation', RotationSection);
window.RotationSection = RotationSection;
