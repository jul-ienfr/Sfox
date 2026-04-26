/**
 * Section Workspaces - Gestion des espaces de travail partagés
 * Phase 12 - Multi-Instance & Enterprise
 * @extends SectionBase
 */

class WorkspacesSection extends SectionBase {
    constructor(container) {
        super(container, 'workspaces', {
            autoRefresh: false
        });
        this.workspaces = [];
        this.selectedWorkspace = null;
        this.profiles = [];
        this.configs = [];
    }

    async loadData() {
        await Promise.all([
            this.loadWorkspaces(),
            this.loadProfilesAndConfigs()
        ]);
    }

    async loadWorkspaces() {
        try {
            const data = await this.apiGet('/api/workspaces');
            this.workspaces = data.workspaces || [];
        } catch (error) {
            console.error('[workspaces] Erreur chargement workspaces:', error);
            this.showToastError('Erreur chargement des workspaces');
        }
    }

    async loadProfilesAndConfigs() {
        try {
            const [profilesData, configsData] = await Promise.all([
                this.apiGet('/api/profiles'),
                this.apiGet('/api/configs')
            ]);
            
            this.profiles = profilesData.profiles || [];
            this.configs = configsData.configs || [];
        } catch (error) {
            console.error('[workspaces] Erreur chargement profiles/configs:', error);
        }
    }

    renderContent() {
        const t = window.i18n?.t || (k => k);

        return `
            <div class="section-header">
                <h2><i class="fas fa-users"></i> ${t('workspaces.title') || 'Workspaces'}</h2>
                <button class="btn btn-primary" id="create-workspace-btn">
                    <i class="fas fa-plus"></i> ${t('workspaces.create') || 'Créer Workspace'}
                </button>
            </div>

            <div class="workspaces-list">
                ${this.workspaces.map(ws => this.renderWorkspaceCard(ws)).join('')}
            </div>

            ${this.renderModals(t)}
        `;
    }

    renderWorkspaceCard(workspace) {
        const t = window.i18n?.t || (k => k);
        const isDefault = workspace.id === 'ws_default';
        const profilesCount = (workspace.shared_profiles || []).length;
        const configsCount = (workspace.shared_configs || []).length;
        const membersCount = (workspace.members || []).length;

        return `
            <div class="workspace-card ${isDefault ? 'workspace-default' : ''}" data-id="${this.escapeHtml(workspace.id)}">
                <div class="workspace-header">
                    <span class="workspace-name">
                        ${isDefault ? '<i class="fas fa-star"></i>' : '<i class="fas fa-folder"></i>'}
                        ${this.escapeHtml(workspace.name)}
                    </span>
                    <span class="workspace-badge">${membersCount} ${t('workspaces.members') || 'membres'}</span>
                </div>
                ${workspace.description ? `<p class="workspace-description">${this.escapeHtml(workspace.description)}</p>` : ''}
                <div class="workspace-stats">
                    <span><i class="fas fa-user-circle"></i> ${profilesCount} ${t('workspaces.profiles') || 'profils'}</span>
                    <span><i class="fas fa-file-code"></i> ${configsCount} ${t('workspaces.configs') || 'configs'}</span>
                </div>
                <div class="workspace-members">
                    ${(workspace.members || []).slice(0, 5).map(m => `<span class="member-chip">${this.escapeHtml(m)}</span>`).join('')}
                    ${(workspace.members || []).length > 5 ? `<span class="member-chip">+${workspace.members.length - 5}</span>` : ''}
                </div>
                <div class="workspace-actions">
                    <button class="btn btn-sm btn-secondary" data-action="view" data-id="${workspace.id}" title="${t('workspaces.view') || 'Voir'}">
                        <i class="fas fa-eye"></i>
                    </button>
                    <button class="btn btn-sm btn-primary" data-action="share" data-id="${workspace.id}" title="${t('workspaces.share') || 'Partager'}">
                        <i class="fas fa-share-alt"></i>
                    </button>
                    ${!isDefault ? `
                        <button class="btn btn-sm btn-danger" data-action="delete" data-id="${workspace.id}" title="${t('common.delete') || 'Supprimer'}">
                            <i class="fas fa-trash"></i>
                        </button>
                    ` : ''}
                </div>
            </div>
        `;
    }

    renderModals(t) {
        return `
            <!-- Modal Création Workspace -->
            <div id="create-workspace-modal" class="modal hidden">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>${t('workspaces.createTitle') || 'Créer un Workspace'}</h3>
                        <button class="close-btn" data-modal-close="create-workspace-modal">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>${t('workspaces.name') || 'Nom'}</label>
                            <input type="text" id="workspace-name" placeholder="Team Sneakers" />
                        </div>
                        <div class="form-group">
                            <label>${t('workspaces.description') || 'Description'}</label>
                            <textarea id="workspace-description" placeholder="Description du workspace..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>${t('workspaces.members') || 'Membres (séparés par virgule)'}</label>
                            <input type="text" id="workspace-members" placeholder="admin, user1, user2" value="admin" />
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="create-workspace-modal">
                            ${t('common.cancel') || 'Annuler'}
                        </button>
                        <button class="btn btn-primary" id="save-workspace-btn">
                            ${t('common.create') || 'Créer'}
                        </button>
                    </div>
                </div>
            </div>

            <!-- Modal Partage -->
            <div id="share-modal" class="modal hidden">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>${t('workspaces.shareTitle') || 'Partager dans le Workspace'}</h3>
                        <button class="close-btn" data-modal-close="share-modal">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>${t('workspaces.itemType') || 'Type'}</label>
                            <select id="share-type">
                                <option value="profile">${t('workspaces.profile') || 'Profil'}</option>
                                <option value="config">${t('workspaces.config') || 'Configuration'}</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>${t('workspaces.item') || 'Item'}</label>
                            <select id="share-item">
                                ${this.profiles.map(p => `<option value="${this.escapeHtml(p.name)}" data-type="profile">${this.escapeHtml(p.name)}</option>`).join('')}
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="share-modal">
                            ${t('common.cancel') || 'Annuler'}
                        </button>
                        <button class="btn btn-primary" id="share-item-btn">
                            ${t('common.share') || 'Partager'}
                        </button>
                    </div>
                </div>
            </div>

            <!-- Modal Détails Workspace -->
            <div id="workspace-details-modal" class="modal hidden">
                <div class="modal-content modal-lg">
                    <div class="modal-header">
                        <h3 id="workspace-details-title">${t('workspaces.details') || 'Détails'}</h3>
                        <button class="close-btn" data-modal-close="workspace-details-modal">&times;</button>
                    </div>
                    <div class="modal-body" id="workspace-details-content">
                        <!-- Contenu dynamique -->
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="workspace-details-modal">
                            ${t('common.close') || 'Fermer'}
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Bouton création
        this.delegate('click', '#create-workspace-btn', () => this.showCreateModal());
        this.delegate('click', '#save-workspace-btn', () => this.createWorkspace());
        
        // Fermeture modals
        this.delegate('click', '[data-modal-close]', (e, target) => {
            this.closeModal(target.dataset.modalClose);
        });

        // Actions workspace
        this.delegate('click', '[data-action="view"]', (e, target) => {
            this.viewDetails(target.dataset.id);
        });
        this.delegate('click', '[data-action="share"]', (e, target) => {
            this.showShareModal(target.dataset.id);
        });
        this.delegate('click', '[data-action="delete"]', (e, target) => {
            this.deleteWorkspace(target.dataset.id);
        });

        // Share type change
        this.delegate('change', '#share-type', () => this.updateShareItems());
        
        // Share item button
        this.delegate('click', '#share-item-btn', () => this.shareItem());
    }

    updateShareItems() {
        const type = this.$('#share-type')?.value;
        const itemSelect = this.$('#share-item');
        if (!itemSelect) return;
        
        if (type === 'profile') {
            itemSelect.innerHTML = this.profiles.map(p => 
                `<option value="${this.escapeHtml(p.name)}">${this.escapeHtml(p.name)}</option>`
            ).join('');
        } else {
            itemSelect.innerHTML = this.configs.map(c => {
                const name = c.name || c;
                return `<option value="${this.escapeHtml(name)}">${this.escapeHtml(name)}</option>`;
            }).join('');
        }
    }

    showCreateModal() {
        this.$('#create-workspace-modal')?.classList.remove('hidden');
    }

    showShareModal(workspaceId) {
        this.selectedWorkspace = workspaceId;
        this.updateShareItems();
        this.$('#share-modal')?.classList.remove('hidden');
    }

    closeModal(modalId) {
        this.$(`#${modalId}`)?.classList.add('hidden');
    }

    async createWorkspace() {
        const name = this.$('#workspace-name')?.value?.trim();
        const description = this.$('#workspace-description')?.value?.trim();
        const membersStr = this.$('#workspace-members')?.value?.trim();
        const members = membersStr.split(',').map(m => m.trim()).filter(m => m);

        if (!name) {
            this.showToastError('Nom requis');
            return;
        }

        try {
            const data = await this.apiPost('/api/workspaces', { name, description, members });

            if (data.success) {
                this.showSuccess('Workspace créé');
                this.closeModal('create-workspace-modal');
                await this.loadWorkspaces();
                await this.render();
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('[workspaces] Erreur création workspace:', error);
            this.showToastError('Erreur création');
        }
    }

    async deleteWorkspace(workspaceId) {
        if (!confirm('Supprimer ce workspace ?')) return;

        try {
            const data = await this.apiDelete(`/api/workspaces/${workspaceId}`);

            if (data.success) {
                this.showSuccess('Workspace supprimé');
                await this.loadWorkspaces();
                await this.render();
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('[workspaces] Erreur suppression:', error);
            this.showToastError('Erreur suppression');
        }
    }

    async shareItem() {
        const type = this.$('#share-type')?.value;
        const name = this.$('#share-item')?.value;

        if (!this.selectedWorkspace || !name) {
            this.showToastError('Sélectionnez un item');
            return;
        }

        try {
            const data = await this.apiPost(`/api/workspaces/${this.selectedWorkspace}/share`, { type, name });

            if (data.success) {
                this.showSuccess('Item partagé !');
                this.closeModal('share-modal');
                await this.loadWorkspaces();
                await this.render();
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('[workspaces] Erreur partage:', error);
            this.showToastError('Erreur partage');
        }
    }

    async viewDetails(workspaceId) {
        try {
            const [wsData, itemsData] = await Promise.all([
                this.apiGet('/api/workspaces'),
                this.apiGet(`/api/workspaces/${workspaceId}/items`)
            ]);

            const workspace = wsData.workspaces.find(w => w.id === workspaceId);
            if (!workspace) {
                this.showToastError('Workspace non trouvé');
                return;
            }

            const t = window.i18n?.t || (k => k);
            const profiles = itemsData.profiles || [];
            const configs = itemsData.configs || [];

            this.$('#workspace-details-title').textContent = workspace.name;
            this.$('#workspace-details-content').innerHTML = `
                <div class="workspace-details">
                    <div class="detail-section">
                        <h4><i class="fas fa-info-circle"></i> ${t('workspaces.info') || 'Informations'}</h4>
                        <p><strong>ID:</strong> ${this.escapeHtml(workspace.id)}</p>
                        <p><strong>Créé:</strong> ${this.formatDate(workspace.created_at)}</p>
                        <p><strong>Modifié:</strong> ${this.formatDate(workspace.updated_at)}</p>
                        ${workspace.description ? `<p><strong>Description:</strong> ${this.escapeHtml(workspace.description)}</p>` : ''}
                    </div>

                    <div class="detail-section">
                        <h4><i class="fas fa-users"></i> ${t('workspaces.membersList') || 'Membres'}</h4>
                        <div class="members-grid">
                            ${(workspace.members || []).map(m => `<span class="member-chip">${this.escapeHtml(m)}</span>`).join('')}
                        </div>
                    </div>

                    <div class="detail-section">
                        <h4><i class="fas fa-user-circle"></i> ${t('workspaces.sharedProfiles') || 'Profils partagés'}</h4>
                        ${profiles.length > 0 ? `
                            <ul class="shared-items-list">
                                ${profiles.map(p => `
                                    <li class="${p.exists ? '' : 'item-missing'}">
                                        <i class="fas ${p.exists ? 'fa-check-circle text-success' : 'fa-exclamation-circle text-warning'}"></i>
                                        ${this.escapeHtml(p.name)}
                                    </li>
                                `).join('')}
                            </ul>
                        ` : `<p class="text-muted">${t('workspaces.noProfiles') || 'Aucun profil partagé'}</p>`}
                    </div>

                    <div class="detail-section">
                        <h4><i class="fas fa-file-code"></i> ${t('workspaces.sharedConfigs') || 'Configs partagées'}</h4>
                        ${configs.length > 0 ? `
                            <ul class="shared-items-list">
                                ${configs.map(c => `
                                    <li class="${c.exists ? '' : 'item-missing'}">
                                        <i class="fas ${c.exists ? 'fa-check-circle text-success' : 'fa-exclamation-circle text-warning'}"></i>
                                        ${this.escapeHtml(c.name)}
                                    </li>
                                `).join('')}
                            </ul>
                        ` : `<p class="text-muted">${t('workspaces.noConfigs') || 'Aucune config partagée'}</p>`}
                    </div>
                </div>
            `;

            this.$('#workspace-details-modal')?.classList.remove('hidden');
        } catch (error) {
            console.error('[workspaces] Erreur chargement détails:', error);
            this.showToastError('Erreur chargement détails');
        }
    }
}

// Export pour utilisation globale
window.WorkspacesSection = WorkspacesSection;
