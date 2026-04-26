/**
 * Section Instances - Gestion multi-instances
 * Phase 12 - Multi-Instance & Enterprise
 * 
 * @extends SectionBase
 */

class InstancesSection extends SectionBase {
    constructor(container) {
        super(container, 'instances', {
            autoRefresh: false
        });
        this.instances = [];
        this.selectedInstance = null;
    }

    async init() {
        await this.loadInstances();
        this.renderContent();
        this.setupEventListeners();
    }

    async loadData() {
        await this.loadInstances();
    }

    async loadInstances() {
        try {
            const data = await this.apiGet('/api/instances');
            this.instances = data.instances || [];
            this.renderContent();
        } catch (error) {
            console.error('Erreur chargement instances:', error);
            this.showToastError('Erreur chargement des instances');
        }
    }

    renderContent() {
        if (!this.container) return;

        const t = window.i18n?.t || (k => k);

        this.container.innerHTML = `
            <div class="section-header">
                <h2><i class="fas fa-server"></i> ${t('instances.title') || 'Instances'}</h2>
                <button class="btn btn-primary" id="add-instance-btn">
                    <i class="fas fa-plus"></i> ${t('instances.add') || 'Ajouter Instance'}
                </button>
            </div>

            <div class="instances-grid" id="instances-grid">
                ${this.instances.map(inst => this.renderInstanceCard(inst)).join('')}
            </div>

            <div class="section-divider"></div>

            <h3><i class="fas fa-sync-alt"></i> ${t('instances.sync') || 'Synchronisation'}</h3>
            <div class="sync-actions">
                <button class="btn btn-secondary" id="export-package-btn">
                    <i class="fas fa-download"></i> ${t('instances.export') || 'Exporter Profiles/Configs'}
                </button>
                <button class="btn btn-secondary" id="import-package-btn">
                    <i class="fas fa-upload"></i> ${t('instances.import') || 'Importer Package'}
                </button>
            </div>

            <!-- Modal Ajout Instance -->
            <div id="add-instance-modal" class="modal hidden">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>${t('instances.addTitle') || 'Ajouter une Instance'}</h3>
                        <button class="close-btn modal-close-btn">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>${t('instances.name') || 'Nom'}</label>
                            <input type="text" id="instance-name" placeholder="Serveur Production" />
                        </div>
                        <div class="form-group">
                            <label>${t('instances.url') || 'URL'}</label>
                            <input type="text" id="instance-url" placeholder="http://192.168.1.100:8766" />
                        </div>
                        <div class="form-group">
                            <label>${t('instances.apiKey') || 'Clé API (optionnel)'}</label>
                            <input type="password" id="instance-api-key" placeholder="••••••••" />
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary modal-cancel-btn">
                            ${t('common.cancel') || 'Annuler'}
                        </button>
                        <button class="btn btn-primary" id="confirm-add-instance">
                            ${t('common.add') || 'Ajouter'}
                        </button>
                    </div>
                </div>
            </div>

            <!-- Modal Import -->
            <div id="import-modal" class="modal hidden">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>${t('instances.importTitle') || 'Importer un Package'}</h3>
                        <button class="close-btn modal-close-btn">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>${t('instances.selectFile') || 'Sélectionner le fichier ZIP'}</label>
                            <input type="file" id="import-file" accept=".zip" />
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary modal-cancel-btn">
                            ${t('common.cancel') || 'Annuler'}
                        </button>
                        <button class="btn btn-primary" id="confirm-import">
                            ${t('common.import') || 'Importer'}
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    renderInstanceCard(instance) {
        const t = window.i18n?.t || (k => k);
        const isLocal = instance.is_current;
        const statusClass = instance.status === 'online' ? 'status-online' : 
                           instance.status === 'offline' ? 'status-offline' : 'status-unknown';
        const statusText = instance.status === 'online' ? (t('instances.online') || 'En ligne') :
                          instance.status === 'offline' ? (t('instances.offline') || 'Hors ligne') :
                          (t('instances.unknown') || 'Inconnu');

        return `
            <div class="instance-card ${isLocal ? 'instance-local' : ''}" data-instance-id="${this.escapeHtml(instance.id)}">
                <div class="instance-header">
                    <span class="instance-name">
                        ${isLocal ? '<i class="fas fa-home"></i>' : '<i class="fas fa-server"></i>'}
                        ${this.escapeHtml(instance.name)}
                    </span>
                    <span class="instance-status ${statusClass}">${statusText}</span>
                </div>
                <div class="instance-url">${this.escapeHtml(instance.url)}</div>
                ${instance.last_ping ? `<div class="instance-ping">Ping: ${instance.latency_ms || '?'}ms - ${this.formatDate(instance.last_ping)}</div>` : ''}
                <div class="instance-actions">
                    <button class="btn btn-sm btn-secondary" data-action="ping" title="${t('instances.ping') || 'Ping'}">
                        <i class="fas fa-satellite-dish"></i>
                    </button>
                    <button class="btn btn-sm btn-secondary" data-action="status" title="${t('instances.status') || 'Statut'}">
                        <i class="fas fa-info-circle"></i>
                    </button>
                    ${!isLocal ? `
                        <button class="btn btn-sm btn-primary" data-action="push" title="${t('instances.push') || 'Push'}">
                            <i class="fas fa-arrow-up"></i>
                        </button>
                        <button class="btn btn-sm btn-primary" data-action="pull" title="${t('instances.pull') || 'Pull'}">
                            <i class="fas fa-arrow-down"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" data-action="delete" title="${t('common.delete') || 'Supprimer'}">
                            <i class="fas fa-trash"></i>
                        </button>
                    ` : ''}
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Add instance button
        this.$('#add-instance-btn')?.addEventListener('click', () => {
            this.showAddModal();
        });

        // Export package
        this.$('#export-package-btn')?.addEventListener('click', () => {
            this.exportPackage();
        });

        // Import package
        this.$('#import-package-btn')?.addEventListener('click', () => {
            this.showImportModal();
        });

        // Modal close buttons
        this.$$('.modal-close-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                this.closeAllModals();
            });
        });

        this.$$('.modal-cancel-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                this.closeAllModals();
            });
        });

        // Confirm add instance
        this.$('#confirm-add-instance')?.addEventListener('click', () => {
            this.addInstance();
        });

        // Confirm import
        this.$('#confirm-import')?.addEventListener('click', () => {
            this.importPackage();
        });

        // Instance actions (event delegation)
        this.delegate('click', '[data-action]', (e, target) => {
            const card = target.closest('[data-instance-id]');
            const instanceId = card?.dataset.instanceId;
            if (!instanceId) return;

            switch (target.dataset.action) {
                case 'ping':
                    this.pingInstance(instanceId);
                    break;
                case 'status':
                    this.getStatus(instanceId);
                    break;
                case 'push':
                    this.pushToInstance(instanceId);
                    break;
                case 'pull':
                    this.pullFromInstance(instanceId);
                    break;
                case 'delete':
                    this.deleteInstance(instanceId);
                    break;
            }
        });
    }

    showAddModal() {
        this.$('#add-instance-modal')?.classList.remove('hidden');
    }

    showImportModal() {
        this.$('#import-modal')?.classList.remove('hidden');
    }

    closeAllModals() {
        this.$$('.modal').forEach(modal => {
            modal.classList.add('hidden');
        });
    }

    async addInstance() {
        const name = this.$('#instance-name')?.value.trim();
        const url = this.$('#instance-url')?.value.trim();
        const apiKey = this.$('#instance-api-key')?.value.trim();

        if (!name || !url) {
            this.showToastError('Nom et URL requis');
            return;
        }

        try {
            const data = await this.apiPost('/api/instances', { name, url, api_key: apiKey });

            if (data.success) {
                this.showSuccess('Instance ajoutée');
                this.closeAllModals();
                await this.loadInstances();
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('Erreur ajout instance:', error);
            this.showToastError('Erreur ajout instance');
        }
    }

    async deleteInstance(instanceId) {
        if (!confirm('Supprimer cette instance ?')) return;

        try {
            const data = await this.apiDelete(`/api/instances/${instanceId}`);

            if (data.success) {
                this.showSuccess('Instance supprimée');
                await this.loadInstances();
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('Erreur suppression:', error);
            this.showToastError('Erreur suppression');
        }
    }

    async pingInstance(instanceId) {
        try {
            this.showInfo('Ping en cours...');
            const data = await this.apiPost(`/api/instances/${instanceId}/ping`);

            if (data.success) {
                this.showSuccess(`Instance ${data.status} - ${data.latency_ms}ms`);
                await this.loadInstances();
            } else {
                this.showWarning(data.error || 'Instance hors ligne');
                await this.loadInstances();
            }
        } catch (error) {
            console.error('Erreur ping:', error);
            this.showToastError('Erreur ping');
        }
    }

    async getStatus(instanceId) {
        try {
            const data = await this.apiGet(`/api/instances/${instanceId}/status`);

            if (data.success) {
                const stats = data.stats;
                alert(`Stats Instance:\n\nTotal runs: ${stats.total_runs || 0}\nSuccès: ${stats.success_count || 0}\nTaux: ${stats.success_rate || 0}%`);
            } else {
                this.showToastError(data.error || 'Erreur statut');
            }
        } catch (error) {
            console.error('Erreur statut:', error);
            this.showToastError('Erreur statut');
        }
    }

    async pushToInstance(instanceId) {
        if (!confirm('Pousser les profiles et configs vers cette instance ?')) return;

        try {
            this.showInfo('Push en cours...');
            const data = await this.apiPost(`/api/sync/push/${instanceId}`);

            if (data.success) {
                this.showSuccess('Push réussi !');
            } else {
                this.showToastError(data.error || 'Erreur push');
            }
        } catch (error) {
            console.error('Erreur push:', error);
            this.showToastError('Erreur push');
        }
    }

    async pullFromInstance(instanceId) {
        if (!confirm('Récupérer les profiles et configs depuis cette instance ?')) return;

        try {
            this.showInfo('Pull en cours...');
            const data = await this.apiPost(`/api/sync/pull/${instanceId}`);

            if (data.success) {
                this.showSuccess(`Pull réussi ! ${data.imported_profiles?.length || 0} profiles, ${data.imported_configs?.length || 0} configs`);
            } else {
                this.showToastError(data.error || 'Erreur pull');
            }
        } catch (error) {
            console.error('Erreur pull:', error);
            this.showToastError('Erreur pull');
        }
    }

    async exportPackage() {
        try {
            this.showInfo('Export en cours...');
            const data = await this.apiPost('/api/sync/export');

            if (data.success) {
                // Télécharger le fichier
                const blob = this.base64ToBlob(data.data, 'application/zip');
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = data.filename;
                a.click();
                URL.revokeObjectURL(url);

                this.showSuccess(`Export réussi ! ${data.metadata.profiles_count} profiles, ${data.metadata.configs_count} configs`);
            } else {
                this.showToastError(data.error || 'Erreur export');
            }
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToastError('Erreur export');
        }
    }

    async importPackage() {
        const fileInput = this.$('#import-file');
        const file = fileInput?.files?.[0];

        if (!file) {
            this.showWarning('Sélectionnez un fichier');
            return;
        }

        try {
            this.showInfo('Import en cours...');
            
            const reader = new FileReader();
            reader.onload = async (e) => {
                const base64 = e.target.result.split(',')[1];
                
                try {
                    const data = await this.apiPost('/api/sync/import', { data: base64 });

                    if (data.success) {
                        this.showSuccess(`Import réussi ! ${data.imported_profiles?.length || 0} profiles, ${data.imported_configs?.length || 0} configs`);
                        this.closeAllModals();
                    } else {
                        this.showToastError(data.error || 'Erreur import');
                    }
                } catch (error) {
                    console.error('Erreur import:', error);
                    this.showToastError('Erreur import');
                }
            };
            reader.readAsDataURL(file);
        } catch (error) {
            console.error('Erreur import:', error);
            this.showToastError('Erreur import');
        }
    }

    base64ToBlob(base64, mimeType) {
        const byteCharacters = atob(base64);
        const byteNumbers = new Array(byteCharacters.length);
        for (let i = 0; i < byteCharacters.length; i++) {
            byteNumbers[i] = byteCharacters.charCodeAt(i);
        }
        const byteArray = new Uint8Array(byteNumbers);
        return new Blob([byteArray], { type: mimeType });
    }
}

// Export pour utilisation globale
window.InstancesSection = InstancesSection;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = InstancesSection;
}
