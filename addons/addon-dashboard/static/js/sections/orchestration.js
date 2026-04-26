/**
 * Orchestration Section - Multi-Instance Management
 * Extends SectionBase for common functionality
 */

class OrchestrationSection extends SectionBase {
    constructor(container) {
        super(container, 'orchestration', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        
        this.instances = [];
        this.clusterStatus = null;
        this.config = {};
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await Promise.all([
            this.loadClusterStatus(),
            this.loadInstances(),
            this.loadConfig()
        ]);
    }

    async loadClusterStatus() {
        try {
            const data = await this.apiGet('/api/orchestration/cluster');
            this.clusterStatus = data.cluster || data;
        } catch (error) {
            console.error('Erreur chargement cluster status:', error);
            this.clusterStatus = { status: 'unknown', nodes: 0 };
        }
    }

    async loadInstances() {
        try {
            const data = await this.apiGet('/api/orchestration/instances');
            this.instances = data.instances || [];
        } catch (error) {
            console.error('Erreur chargement instances:', error);
            this.instances = [];
        }
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/orchestration/config');
            this.config = data.config || {};
        } catch (error) {
            console.error('Erreur chargement config orchestration:', error);
            this.config = {
                load_balancing: 'round_robin',
                failover_enabled: true,
                health_check_interval: 30,
                max_retries: 3
            };
        }
    }

    renderContent() {
        return `
            <div class="orchestration-section">
                ${this.renderClusterOverview()}
                ${this.renderInstancesList()}
                ${this.renderConfigPanel()}
                ${this.renderAggregatedMetrics()}
                ${this.renderModals()}
            </div>
        `;
    }

    renderClusterOverview() {
        const status = this.clusterStatus || {};
        const statusClass = status.status === 'healthy' ? 'success' : status.status === 'degraded' ? 'warning' : 'danger';
        const activeInstances = this.instances.filter(i => i.status === 'active' || i.status === 'online').length;

        return `
            <div class="card" style="margin-bottom: 1.5rem;">
                <div class="card-header">
                    <div class="card-title">🌐 Vue d'ensemble du Cluster</div>
                    <div class="card-actions">
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.refreshAll()">🔄 Rafraîchir</button>
                    </div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Statut</div>
                            <div style="font-size: 1.5rem; font-weight: bold; color: var(--${statusClass}-color);">
                                ${status.status === 'healthy' ? '✅ Sain' : status.status === 'degraded' ? '⚠️ Dégradé' : '❌ Erreur'}
                            </div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Instances actives</div>
                            <div style="font-size: 1.5rem; font-weight: bold;">${activeInstances} / ${this.instances.length}</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Load Balancing</div>
                            <div style="font-size: 1rem; font-weight: bold;">${this.formatLoadBalancing(this.config.load_balancing)}</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Failover</div>
                            <div style="font-size: 1rem; font-weight: bold; color: ${this.config.failover_enabled ? 'var(--success-color)' : 'var(--text-secondary)'};">
                                ${this.config.failover_enabled ? '✅ Activé' : '❌ Désactivé'}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderInstancesList() {
        return `
            <div class="card" style="margin-bottom: 1.5rem;">
                <div class="card-header">
                    <div class="card-title">🖥️ Instances (${this.instances.length})</div>
                    <div class="card-actions">
                        <button class="btn btn-sm btn-primary" onclick="window.orchestrationSection.showAddInstanceModal()">➕ Ajouter</button>
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.pingAllInstances()">📡 Ping All</button>
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.syncAllInstances()">🔄 Sync All</button>
                    </div>
                </div>
                <div class="card-body">
                    ${this.instances.length === 0 ? 
                        '<div class="empty-state">Aucune instance configurée</div>' :
                        `<div style="display: grid; gap: 1rem;">${this.instances.map(i => this.renderInstanceCard(i)).join('')}</div>`
                    }
                </div>
            </div>
        `;
    }

    renderInstanceCard(instance) {
        const statusClass = instance.status === 'active' || instance.status === 'online' ? 'success' : 
                           instance.status === 'inactive' || instance.status === 'offline' ? 'danger' : 'warning';
        const statusText = this.getStatusText(instance.status);

        return `
            <div class="instance-card" style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px; border-left: 4px solid var(--${statusClass}-color);">
                <div style="display: flex; justify-content: space-between; align-items: start; flex-wrap: wrap; gap: 1rem;">
                    <div>
                        <div style="font-weight: bold; font-size: 1.1rem;">${this.escapeHtml(instance.name || instance.id)}</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(instance.url || instance.host || '')}</div>
                        <div style="margin-top: 0.5rem;">
                            <span class="badge" style="background: var(--${statusClass}-color); color: white; padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.8rem;">
                                ${statusText}
                            </span>
                            ${instance.last_ping ? `<span style="font-size: 0.8rem; color: var(--text-secondary); margin-left: 0.5rem;">Dernier ping: ${this.timeAgo(instance.last_ping)}</span>` : ''}
                        </div>
                    </div>
                    <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.pingInstance('${instance.id}')" title="Ping">📡</button>
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.checkHealth('${instance.id}')" title="Health Check">❤️</button>
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.syncInstance('${instance.id}')" title="Sync">🔄</button>
                        <button class="btn btn-sm btn-secondary" onclick="window.orchestrationSection.showInstanceLogs('${instance.id}')" title="Logs">📋</button>
                        <button class="btn btn-sm btn-warning" onclick="window.orchestrationSection.triggerFailover('${instance.id}')" title="Failover">⚡</button>
                        <button class="btn btn-sm btn-danger" onclick="window.orchestrationSection.removeInstance('${instance.id}')" title="Supprimer">🗑️</button>
                    </div>
                </div>
                ${instance.metrics ? `
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(100px, 1fr)); gap: 0.5rem; margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border-color);">
                        <div style="text-align: center;">
                            <div style="font-size: 0.75rem; color: var(--text-secondary);">CPU</div>
                            <div style="font-weight: bold;">${instance.metrics.cpu || 0}%</div>
                        </div>
                        <div style="text-align: center;">
                            <div style="font-size: 0.75rem; color: var(--text-secondary);">RAM</div>
                            <div style="font-weight: bold;">${instance.metrics.memory || 0}%</div>
                        </div>
                        <div style="text-align: center;">
                            <div style="font-size: 0.75rem; color: var(--text-secondary);">Checkouts</div>
                            <div style="font-weight: bold;">${instance.metrics.checkouts || 0}</div>
                        </div>
                        <div style="text-align: center;">
                            <div style="font-size: 0.75rem; color: var(--text-secondary);">Succès</div>
                            <div style="font-weight: bold; color: var(--success-color);">${instance.metrics.success_rate || 0}%</div>
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
    }

    renderConfigPanel() {
        return `
            <div class="card" style="margin-bottom: 1.5rem;">
                <div class="card-header">
                    <div class="card-title">⚙️ Configuration Cluster</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                        <div class="form-group">
                            <label>Load Balancing</label>
                            <select id="orch-load-balancing" class="form-control" onchange="window.orchestrationSection.updateConfigField('load_balancing', this.value)">
                                <option value="round_robin" ${this.config.load_balancing === 'round_robin' ? 'selected' : ''}>Round Robin</option>
                                <option value="least_connections" ${this.config.load_balancing === 'least_connections' ? 'selected' : ''}>Least Connections</option>
                                <option value="weighted" ${this.config.load_balancing === 'weighted' ? 'selected' : ''}>Weighted</option>
                                <option value="random" ${this.config.load_balancing === 'random' ? 'selected' : ''}>Random</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Health Check Interval (s)</label>
                            <input type="number" id="orch-health-interval" class="form-control" value="${this.config.health_check_interval || 30}" min="5" max="300"
                                   onchange="window.orchestrationSection.updateConfigField('health_check_interval', parseInt(this.value))">
                        </div>
                        <div class="form-group">
                            <label>Max Retries</label>
                            <input type="number" id="orch-max-retries" class="form-control" value="${this.config.max_retries || 3}" min="1" max="10"
                                   onchange="window.orchestrationSection.updateConfigField('max_retries', parseInt(this.value))">
                        </div>
                        <div class="form-group">
                            <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer;">
                                <input type="checkbox" id="orch-failover" ${this.config.failover_enabled ? 'checked' : ''}
                                       onchange="window.orchestrationSection.updateConfigField('failover_enabled', this.checked)">
                                Failover automatique
                            </label>
                        </div>
                    </div>
                    <button class="btn btn-primary" style="margin-top: 1rem;" onclick="window.orchestrationSection.saveConfig()">
                        💾 Sauvegarder Configuration
                    </button>
                </div>
            </div>
        `;
    }

    renderAggregatedMetrics() {
        const totalCheckouts = this.instances.reduce((sum, i) => sum + (i.metrics?.checkouts || 0), 0);
        const avgSuccessRate = this.instances.length > 0 
            ? Math.round(this.instances.reduce((sum, i) => sum + (i.metrics?.success_rate || 0), 0) / this.instances.length)
            : 0;

        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Métriques Agrégées</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Total Checkouts</div>
                            <div style="font-size: 2rem; font-weight: bold;">${totalCheckouts}</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 0.9rem; color: var(--text-secondary);">Taux Succès Moyen</div>
                            <div style="font-size: 2rem; font-weight: bold; color: var(--success-color);">${avgSuccessRate}%</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderModals() {
        return `
            <!-- Add Instance Modal -->
            <div id="add-instance-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.orchestrationSection.closeModal('add-instance-modal')"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>➕ Ajouter une Instance</h3>
                        <button class="modal-close" onclick="window.orchestrationSection.closeModal('add-instance-modal')">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom</label>
                            <input type="text" id="new-instance-name" class="form-control" placeholder="Instance 1">
                        </div>
                        <div class="form-group">
                            <label>URL / Host</label>
                            <input type="text" id="new-instance-url" class="form-control" placeholder="http://localhost:5001">
                        </div>
                        <div class="form-group">
                            <label>Token API (optionnel)</label>
                            <input type="text" id="new-instance-token" class="form-control" placeholder="secret-token">
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.orchestrationSection.closeModal('add-instance-modal')">Annuler</button>
                        <button class="btn btn-primary" onclick="window.orchestrationSection.addInstance()">Ajouter</button>
                    </div>
                </div>
            </div>

            <!-- Instance Logs Modal -->
            <div id="instance-logs-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.orchestrationSection.closeModal('instance-logs-modal')"></div>
                <div class="modal-content" style="max-width: 800px;">
                    <div class="modal-header">
                        <h3>📋 Logs Instance</h3>
                        <button class="modal-close" onclick="window.orchestrationSection.closeModal('instance-logs-modal')">×</button>
                    </div>
                    <div class="modal-body">
                        <pre id="instance-logs-content" style="background: var(--bg-secondary); padding: 1rem; border-radius: 8px; max-height: 400px; overflow: auto; font-size: 0.85rem;">Chargement...</pre>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.orchestrationSection.refreshInstanceLogs()">🔄 Rafraîchir</button>
                        <button class="btn btn-secondary" onclick="window.orchestrationSection.closeModal('instance-logs-modal')">Fermer</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        window.orchestrationSection = this;
    }

    // === Actions ===

    async addInstance() {
        const name = this.$('#new-instance-name')?.value.trim();
        const url = this.$('#new-instance-url')?.value.trim();
        const token = this.$('#new-instance-token')?.value.trim();

        if (!name || !url) {
            this.showToastError('Veuillez remplir le nom et l\'URL');
            return;
        }

        try {
            await this.apiPost('/api/orchestration/instances', { name, url, token });
            this.closeModal('add-instance-modal');
            this.showSuccess('Instance ajoutée');
            await this.loadInstances();
            this.render();
        } catch (error) {
            console.error('Erreur ajout instance:', error);
            this.showToastError('Erreur lors de l\'ajout');
        }
    }

    async removeInstance(id) {
        if (!confirm('Supprimer cette instance ?')) return;

        try {
            await this.apiDelete(`/api/orchestration/instances/${id}`);
            this.showSuccess('Instance supprimée');
            await this.loadInstances();
            this.render();
        } catch (error) {
            console.error('Erreur suppression instance:', error);
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async pingInstance(id) {
        try {
            const data = await this.apiPost(`/api/orchestration/instances/${id}/ping`);
            if (data.success) {
                this.showSuccess(`Ping réussi (${data.latency || 0}ms)`);
            } else {
                this.showToastError('Ping échoué');
            }
            await this.loadInstances();
            this.render();
        } catch (error) {
            console.error('Erreur ping:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    async checkHealth(id) {
        try {
            const data = await this.apiGet(`/api/orchestration/instances/${id}/health`);
            if (data.healthy) {
                this.showSuccess('Instance en bonne santé');
            } else {
                this.showWarning('Instance dégradée');
            }
        } catch (error) {
            console.error('Erreur health check:', error);
            this.showToastError('Erreur health check');
        }
    }

    async syncInstance(id) {
        try {
            await this.apiPost(`/api/orchestration/instances/${id}/sync`);
            this.showSuccess('Synchronisation lancée');
        } catch (error) {
            console.error('Erreur sync:', error);
            this.showToastError('Erreur de synchronisation');
        }
    }

    async triggerFailover(id) {
        if (!confirm('Déclencher le failover pour cette instance ?')) return;

        try {
            await this.apiPost(`/api/orchestration/instances/${id}/failover`);
            this.showSuccess('Failover déclenché');
            await this.loadInstances();
            this.render();
        } catch (error) {
            console.error('Erreur failover:', error);
            this.showToastError('Erreur failover');
        }
    }

    async showInstanceLogs(id) {
        this.currentLogsInstanceId = id;
        this.$('#instance-logs-modal')?.classList.remove('hidden');
        await this.refreshInstanceLogs();
    }

    async refreshInstanceLogs() {
        const logsContent = this.$('#instance-logs-content');
        if (!logsContent || !this.currentLogsInstanceId) return;

        try {
            const data = await this.apiGet(`/api/orchestration/instances/${this.currentLogsInstanceId}/logs`);
            logsContent.textContent = data.logs || 'Aucun log disponible';
        } catch (error) {
            logsContent.textContent = 'Erreur de chargement des logs';
        }
    }

    async refreshAll() {
        await this.loadData();
        this.render();
        this.showInfo('Données rafraîchies');
    }

    async pingAllInstances() {
        this.showInfo('Ping de toutes les instances...');
        for (const instance of this.instances) {
            await this.pingInstance(instance.id);
        }
    }

    async syncAllInstances() {
        this.showInfo('Synchronisation de toutes les instances...');
        for (const instance of this.instances) {
            await this.syncInstance(instance.id);
        }
        this.showSuccess('Toutes les instances synchronisées');
    }

    async autoFailoverCheck() {
        if (!this.config.failover_enabled) return;

        const unhealthyInstances = this.instances.filter(i => i.status === 'offline' || i.status === 'error');
        for (const instance of unhealthyInstances) {
            console.log(`Auto-failover pour instance ${instance.id}`);
            await this.triggerFailover(instance.id);
        }
    }

    async stopAllInstances() {
        if (!confirm('Arrêter toutes les instances ?')) return;

        try {
            await this.apiPost('/api/orchestration/stop-all');
            this.showSuccess('Toutes les instances arrêtées');
            await this.loadInstances();
            this.render();
        } catch (error) {
            console.error('Erreur stop all:', error);
            this.showToastError('Erreur lors de l\'arrêt');
        }
    }

    updateConfigField(field, value) {
        this.config[field] = value;
    }

    async saveConfig() {
        try {
            await this.apiPost('/api/orchestration/config', this.config);
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur de sauvegarde');
        }
    }

    showAddInstanceModal() {
        this.$('#add-instance-modal')?.classList.remove('hidden');
    }

    closeModal(modalId) {
        this.$(`#${modalId}`)?.classList.add('hidden');
    }

    getStatusClass(status) {
        if (status === 'active' || status === 'online' || status === 'healthy') return 'success';
        if (status === 'inactive' || status === 'offline' || status === 'error') return 'danger';
        return 'warning';
    }

    getStatusText(status) {
        const texts = {
            'active': '🟢 Actif',
            'online': '🟢 En ligne',
            'healthy': '🟢 Sain',
            'inactive': '🔴 Inactif',
            'offline': '🔴 Hors ligne',
            'error': '🔴 Erreur',
            'degraded': '🟡 Dégradé',
            'starting': '🟡 Démarrage',
            'stopping': '🟡 Arrêt'
        };
        return texts[status] || status;
    }

    formatLoadBalancing(type) {
        const labels = {
            'round_robin': 'Round Robin',
            'least_connections': 'Least Connections',
            'weighted': 'Weighted',
            'random': 'Random'
        };
        return labels[type] || type;
    }

    onDestroy() {
        window.orchestrationSection = null;
    }
}

window.OrchestrationSection = OrchestrationSection;
