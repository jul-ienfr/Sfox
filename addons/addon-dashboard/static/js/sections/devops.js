/**
 * DevOps Section - CI/CD, Docker & System Health
 * Extends SectionBase for common functionality
 */

class DevOpsSection extends SectionBase {
    constructor(container) {
        super(container, 'devops', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        
        this.dockerStatus = null;
        this.containers = [];
        this.images = [];
        this.systemHealth = {};
        this.pipelineStatus = null;
        this.config = {};
        this.logsRefreshInterval = null;
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await Promise.all([
            this.checkDocker(),
            this.loadContainers(),
            this.loadImages(),
            this.loadSystemHealth(),
            this.loadPipelineStatus(),
            this.loadConfig()
        ]);
    }

    async checkDocker() {
        try {
            const data = await this.apiGet('/api/devops/docker/status');
            this.dockerStatus = data.status || data || {};
        } catch (error) {
            console.error('Erreur check Docker:', error);
            this.dockerStatus = { available: false };
        }
    }

    async loadContainers() {
        try {
            const data = await this.apiGet('/api/devops/docker/containers');
            this.containers = data.containers || [];
        } catch (error) {
            console.error('Erreur chargement containers:', error);
            this.containers = [];
        }
    }

    async loadImages() {
        try {
            const data = await this.apiGet('/api/devops/docker/images');
            this.images = data.images || [];
        } catch (error) {
            console.error('Erreur chargement images:', error);
            this.images = [];
        }
    }

    async loadSystemHealth() {
        try {
            const data = await this.apiGet('/api/devops/health');
            this.systemHealth = data.checks || data || {};
        } catch (error) {
            console.error('Erreur chargement health:', error);
            this.systemHealth = {};
        }
    }

    async loadPipelineStatus() {
        try {
            const data = await this.apiGet('/api/devops/pipeline/status');
            this.pipelineStatus = data.pipeline || data || {};
        } catch (error) {
            console.error('Erreur chargement pipeline:', error);
            this.pipelineStatus = null;
        }
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/devops/config');
            this.config = data.config || {};
        } catch (error) {
            console.error('Erreur chargement config:', error);
            this.config = {};
        }
    }

    renderContent() {
        const dockerAvailable = this.dockerStatus?.available || this.dockerStatus?.running;

        return `
            <div class="devops-section">
                <!-- System Health -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">❤️ Santé Système</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.devopsSection.refreshAll()">🔄 Rafraîchir</button>
                        </div>
                    </div>
                    <div class="card-body">
                        ${this.renderSystemHealth()}
                    </div>
                </div>

                <!-- Docker Status -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🐳 Docker</div>
                        <div class="card-actions">
                            <span style="padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.85rem; background: var(--${dockerAvailable ? 'success' : 'danger'}-color); color: white;">
                                ${dockerAvailable ? '✅ Disponible' : '❌ Non disponible'}
                            </span>
                        </div>
                    </div>
                    <div class="card-body">
                        ${this.renderDockerStatus()}
                    </div>
                </div>

                <!-- Containers & Images -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    
                    <!-- Containers -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📦 Conteneurs (${this.containers.length})</div>
                        </div>
                        <div class="card-body" style="max-height: 350px; overflow-y: auto;">
                            ${this.renderContainers()}
                        </div>
                    </div>

                    <!-- Images -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🖼️ Images (${this.images.length})</div>
                        </div>
                        <div class="card-body" style="max-height: 350px; overflow-y: auto;">
                            ${this.renderImages()}
                        </div>
                    </div>
                </div>

                <!-- Docker Actions -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🔧 Actions Docker</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 1rem;">
                            <button class="btn btn-primary" onclick="window.devopsSection.dockerBuild()" ${!dockerAvailable ? 'disabled' : ''}>
                                🔨 Build Image
                            </button>
                            <button class="btn btn-secondary" onclick="window.devopsSection.dockerPush()" ${!dockerAvailable ? 'disabled' : ''}>
                                📤 Push Image
                            </button>
                            <button class="btn btn-secondary" onclick="window.devopsSection.dockerRun()" ${!dockerAvailable ? 'disabled' : ''}>
                                ▶️ Run Container
                            </button>
                        </div>
                        <div class="form-group">
                            <label>Logs du conteneur</label>
                            <select id="container-select" class="form-control" onchange="window.devopsSection.loadContainerLogs()">
                                <option value="">Sélectionner un conteneur</option>
                                ${this.containers.map(c => `<option value="${this.escapeHtml(c.id || c.name)}">${this.escapeHtml(c.name || c.id)}</option>`).join('')}
                            </select>
                        </div>
                        <pre id="container-logs" style="background: #1e1e1e; color: #d4d4d4; padding: 1rem; border-radius: 8px; max-height: 200px; overflow: auto; font-family: monospace; font-size: 0.85rem;"></pre>
                    </div>
                </div>

                <!-- CI/CD Pipeline -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🚀 Pipeline CI/CD</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-primary" onclick="window.devopsSection.runPipeline()">▶️ Lancer</button>
                        </div>
                    </div>
                    <div class="card-body">
                        ${this.renderPipelineStatus()}
                    </div>
                </div>

                <!-- Kubernetes Probes -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">☸️ Kubernetes Probes</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.85rem; color: var(--text-secondary);">Readiness</div>
                                <button class="btn btn-sm btn-secondary" style="margin-top: 0.5rem;" onclick="window.devopsSection.checkReadiness()">
                                    🔍 Vérifier
                                </button>
                                <div id="readiness-status" style="margin-top: 0.5rem;"></div>
                            </div>
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.85rem; color: var(--text-secondary);">Liveness</div>
                                <button class="btn btn-sm btn-secondary" style="margin-top: 0.5rem;" onclick="window.devopsSection.checkLiveness()">
                                    ❤️ Vérifier
                                </button>
                                <div id="liveness-status" style="margin-top: 0.5rem;"></div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Configuration -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚙️ Configuration DevOps</div>
                    </div>
                    <div class="card-body">
                        ${this.renderConfigForm()}
                    </div>
                </div>
            </div>
        `;
    }

    renderSystemHealth() {
        const checks = Array.isArray(this.systemHealth) ? this.systemHealth : 
                       Object.entries(this.systemHealth).map(([name, status]) => ({ name, status }));

        if (checks.length === 0) {
            return '<div class="empty-state">Aucune vérification disponible</div>';
        }

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                ${checks.map(check => {
                    const isHealthy = check.status === 'healthy' || check.status === 'ok' || check.status === true || check.healthy;
                    return `
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 1.5rem;">${isHealthy ? '✅' : '❌'}</div>
                            <div style="font-weight: 500; margin-top: 0.5rem;">${this.formatCheckName(check.name)}</div>
                            <div style="font-size: 0.85rem; color: var(--${isHealthy ? 'success' : 'danger'}-color);">
                                ${isHealthy ? 'OK' : 'Erreur'}
                            </div>
                        </div>
                    `;
                }).join('')}
            </div>
        `;
    }

    renderDockerStatus() {
        const status = this.dockerStatus || {};
        
        if (!status.available && !status.running) {
            return `
                <div style="text-align: center; padding: 2rem; color: var(--text-secondary);">
                    <div style="font-size: 2rem;">🐳</div>
                    <div>Docker n'est pas disponible sur ce système</div>
                </div>
            `;
        }

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Version</div>
                    <div style="font-weight: bold;">${this.escapeHtml(status.version || 'N/A')}</div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Conteneurs</div>
                    <div style="font-weight: bold;">${status.containers_running || this.containers.filter(c => c.status === 'running').length} / ${this.containers.length}</div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Images</div>
                    <div style="font-weight: bold;">${this.images.length}</div>
                </div>
            </div>
        `;
    }

    renderContainers() {
        if (this.containers.length === 0) {
            return '<div class="empty-state">Aucun conteneur</div>';
        }

        return this.containers.map(container => {
            const isRunning = container.status === 'running' || container.state === 'running';
            return `
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                    <div>
                        <div style="font-weight: 500;">${this.escapeHtml(container.name || container.id?.substring(0, 12))}</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(container.image || 'N/A')}</div>
                    </div>
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <span style="padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.75rem; background: var(--${isRunning ? 'success' : 'danger'}-color); color: white;">
                            ${isRunning ? 'Running' : 'Stopped'}
                        </span>
                        <button class="btn btn-sm btn-secondary" onclick="window.devopsSection.dockerStop('${this.escapeHtml(container.id || container.name)}')" ${!isRunning ? 'disabled' : ''}>
                            ⏹️
                        </button>
                    </div>
                </div>
            `;
        }).join('');
    }

    renderImages() {
        if (this.images.length === 0) {
            return '<div class="empty-state">Aucune image</div>';
        }

        return this.images.map(image => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                <div>
                    <div style="font-weight: 500;">${this.escapeHtml(image.repository || image.name || 'N/A')}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${this.escapeHtml(image.tag || 'latest')} • ${this.formatSize(image.size)}
                    </div>
                </div>
                <button class="btn btn-sm btn-secondary" onclick="window.devopsSection.dockerRun('${this.escapeHtml(image.id || image.name)}')">
                    ▶️
                </button>
            </div>
        `).join('');
    }

    renderPipelineStatus() {
        const pipeline = this.pipelineStatus;
        
        if (!pipeline) {
            return '<div class="empty-state">Aucun pipeline configuré</div>';
        }

        const stages = pipeline.stages || [];
        const currentStage = pipeline.current_stage || 0;
        const status = pipeline.status || 'idle';

        return `
            <div style="margin-bottom: 1rem;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
                    <span style="font-weight: 500;">Statut: ${status}</span>
                    ${pipeline.last_run ? `<span style="font-size: 0.85rem; color: var(--text-secondary);">Dernier run: ${this.timeAgo(pipeline.last_run)}</span>` : ''}
                </div>
                ${status === 'running' ? `
                    <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                        <div style="height: 100%; width: ${(currentStage / (stages.length || 1)) * 100}%; background: var(--primary-color); transition: width 0.5s;"></div>
                    </div>
                ` : ''}
            </div>
            <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                ${stages.map((stage, i) => {
                    const stageStatus = i < currentStage ? 'completed' : i === currentStage && status === 'running' ? 'running' : 'pending';
                    const stageColor = stageStatus === 'completed' ? 'success' : stageStatus === 'running' ? 'warning' : 'secondary';
                    return `
                        <div style="padding: 0.5rem 1rem; background: var(--${stageColor}-color); color: white; border-radius: 4px; font-size: 0.85rem;">
                            ${stageStatus === 'completed' ? '✅' : stageStatus === 'running' ? '⏳' : '⚪'} ${this.escapeHtml(stage.name || stage)}
                        </div>
                    `;
                }).join('')}
            </div>
            ${pipeline.output ? `
                <pre style="margin-top: 1rem; background: #1e1e1e; color: #d4d4d4; padding: 1rem; border-radius: 8px; max-height: 150px; overflow: auto; font-size: 0.85rem;">${this.escapeHtml(pipeline.output)}</pre>
            ` : ''}
        `;
    }

    renderConfigForm() {
        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                <div class="form-group">
                    <label>Docker Registry</label>
                    <input type="text" id="config-registry" class="form-control" value="${this.escapeHtml(this.config.docker_registry || '')}" placeholder="registry.example.com">
                </div>
                <div class="form-group">
                    <label>Image Name</label>
                    <input type="text" id="config-image-name" class="form-control" value="${this.escapeHtml(this.config.image_name || 'SwiftFox-optimizer')}" placeholder="SwiftFox-optimizer">
                </div>
                <div class="form-group">
                    <label>Tag</label>
                    <input type="text" id="config-tag" class="form-control" value="${this.escapeHtml(this.config.tag || 'latest')}" placeholder="latest">
                </div>
                <div class="form-group">
                    <label>
                        <input type="checkbox" id="config-auto-build" ${this.config.auto_build ? 'checked' : ''}>
                        Auto-build on commit
                    </label>
                </div>
            </div>
            <button class="btn btn-primary" style="margin-top: 1rem;" onclick="window.devopsSection.saveConfig()">
                💾 Sauvegarder
            </button>
        `;
    }

    setupEventListeners() {
        window.devopsSection = this;
    }

    // === Actions ===

    async runPipeline() {
        try {
            this.showInfo('Démarrage du pipeline...');
            const data = await this.apiPost('/api/devops/pipeline/run');
            this.showSuccess('Pipeline démarré');
            
            // Poll for updates
            this.startPipelinePolling();
        } catch (error) {
            console.error('Erreur pipeline:', error);
            this.showToastError('Erreur lors du démarrage du pipeline');
        }
    }

    startPipelinePolling() {
        const pollInterval = setInterval(async () => {
            await this.loadPipelineStatus();
            const pipelineContainer = this.$('.card:nth-child(5) .card-body');
            if (pipelineContainer) {
                pipelineContainer.innerHTML = this.renderPipelineStatus();
            }
            
            if (this.pipelineStatus?.status !== 'running') {
                clearInterval(pollInterval);
                if (this.pipelineStatus?.status === 'success') {
                    this.showSuccess('Pipeline terminé avec succès');
                } else if (this.pipelineStatus?.status === 'failed') {
                    this.showToastError('Pipeline échoué');
                }
            }
        }, 3000);
    }

    async dockerBuild() {
        try {
            this.showInfo('Build en cours...');
            const imageName = this.config.image_name || 'SwiftFox-optimizer';
            const tag = this.config.tag || 'latest';
            
            const data = await this.apiPost('/api/devops/docker/build', { image: imageName, tag });
            this.showSuccess('Build terminé');
            await this.loadImages();
            this.render();
        } catch (error) {
            console.error('Erreur build:', error);
            this.showToastError('Erreur lors du build');
        }
    }

    async dockerPush() {
        try {
            this.showInfo('Push en cours...');
            const imageName = this.config.image_name || 'SwiftFox-optimizer';
            const tag = this.config.tag || 'latest';
            const registry = this.config.docker_registry;
            
            const data = await this.apiPost('/api/devops/docker/push', { image: imageName, tag, registry });
            this.showSuccess('Image poussée');
        } catch (error) {
            console.error('Erreur push:', error);
            this.showToastError('Erreur lors du push');
        }
    }

    async dockerRun(imageId = null) {
        try {
            const image = imageId || this.config.image_name || 'SwiftFox-optimizer';
            const data = await this.apiPost('/api/devops/docker/run', { image });
            this.showSuccess('Conteneur démarré');
            await this.loadContainers();
            this.render();
        } catch (error) {
            console.error('Erreur run:', error);
            this.showToastError('Erreur lors du démarrage');
        }
    }

    async dockerStop(containerId) {
        try {
            await this.apiPost(`/api/devops/docker/containers/${containerId}/stop`);
            this.showSuccess('Conteneur arrêté');
            await this.loadContainers();
            this.render();
        } catch (error) {
            console.error('Erreur stop:', error);
            this.showToastError('Erreur lors de l\'arrêt');
        }
    }

    async loadContainerLogs() {
        const select = this.$('#container-select');
        const containerId = select?.value;
        const logsContainer = this.$('#container-logs');
        
        if (!containerId) {
            if (logsContainer) logsContainer.textContent = '';
            this.stopLogsAutoRefresh();
            return;
        }

        try {
            const data = await this.apiGet(`/api/devops/docker/containers/${containerId}/logs`);
            if (logsContainer) {
                logsContainer.textContent = data.logs || 'Aucun log';
                logsContainer.scrollTop = logsContainer.scrollHeight;
            }
            
            this.startLogsAutoRefresh(containerId);
        } catch (error) {
            console.error('Erreur logs:', error);
            if (logsContainer) logsContainer.textContent = 'Erreur de chargement des logs';
        }
    }

    startLogsAutoRefresh(containerId) {
        this.stopLogsAutoRefresh();
        this.logsRefreshInterval = setInterval(() => {
            this.loadContainerLogs();
        }, 5000);
    }

    stopLogsAutoRefresh() {
        if (this.logsRefreshInterval) {
            clearInterval(this.logsRefreshInterval);
            this.logsRefreshInterval = null;
        }
    }

    async checkReadiness() {
        const statusContainer = this.$('#readiness-status');
        if (statusContainer) statusContainer.innerHTML = '<span style="color: var(--text-secondary);">Vérification...</span>';

        try {
            const data = await this.apiGet('/api/devops/health/readiness');
            const ready = data.ready || data.status === 'ok';
            
            if (statusContainer) {
                statusContainer.innerHTML = `<span style="color: var(--${ready ? 'success' : 'danger'}-color);">${ready ? '✅ Ready' : '❌ Not Ready'}</span>`;
            }
        } catch (error) {
            if (statusContainer) statusContainer.innerHTML = '<span style="color: var(--danger-color);">❌ Erreur</span>';
        }
    }

    async checkLiveness() {
        const statusContainer = this.$('#liveness-status');
        if (statusContainer) statusContainer.innerHTML = '<span style="color: var(--text-secondary);">Vérification...</span>';

        try {
            const data = await this.apiGet('/api/devops/health/liveness');
            const alive = data.alive || data.status === 'ok';
            
            if (statusContainer) {
                statusContainer.innerHTML = `<span style="color: var(--${alive ? 'success' : 'danger'}-color);">${alive ? '✅ Alive' : '❌ Dead'}</span>`;
            }
        } catch (error) {
            if (statusContainer) statusContainer.innerHTML = '<span style="color: var(--danger-color);">❌ Erreur</span>';
        }
    }

    async saveConfig() {
        const config = {
            docker_registry: this.$('#config-registry')?.value.trim() || '',
            image_name: this.$('#config-image-name')?.value.trim() || 'SwiftFox-optimizer',
            tag: this.$('#config-tag')?.value.trim() || 'latest',
            auto_build: this.$('#config-auto-build')?.checked || false
        };

        try {
            await this.apiPost('/api/devops/config', config);
            this.config = config;
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur de sauvegarde');
        }
    }

    async refreshAll() {
        await this.loadData();
        this.render();
        this.showInfo('Données rafraîchies');
    }

    // === Helpers ===

    formatCheckName(name) {
        if (!name) return 'Check';
        return name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    }

    formatSize(bytes) {
        if (!bytes) return 'N/A';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    onDestroy() {
        this.stopLogsAutoRefresh();
        window.devopsSection = null;
    }
}

window.DevOpsSection = DevOpsSection;
