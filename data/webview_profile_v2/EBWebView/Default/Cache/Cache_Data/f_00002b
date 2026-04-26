/**
 * Section Profiles Manager
 * Gestion complète des profils: CRUD, tags, favoris, import/export, backups
 * @extends SectionBase
 */

class ProfilesManagerSection extends SectionBase {
    constructor(container) {
        super(container, 'profiles-manager', {
            autoRefresh: false
        });
        this.profiles = [];
        this.filteredProfiles = [];
        this.selectedProfiles = new Set();
        this.currentProfile = null;
        this.tags = [];
        this.stats = {};
        this.filters = {
            search: '',
            tag: '',
            favorite: false,
            status: 'all'
        };
        this.sortBy = 'name';
        this.sortOrder = 'asc';
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadProfiles(),
            this.loadTags(),
            this.loadStats()
        ]);
    }

    renderContent() {
        return `
            <div class="profiles-manager-section">
                
                <!-- Header -->
                <div class="pm-header">
                    <div class="pm-title">
                        <h2>👤 Gestionnaire de Profils</h2>
                        <span class="badge badge-info" id="profiles-count">0</span>
                    </div>
                    <div class="pm-actions">
                        <button class="btn btn-primary" id="btn-create-profile">+ Nouveau</button>
                        <button class="btn btn-secondary" id="btn-import-profiles">📥 Importer</button>
                        <button class="btn btn-secondary" id="btn-export-profiles">📤 Exporter</button>
                        <button class="btn btn-secondary" id="btn-backup">💾 Backup</button>
                    </div>
                </div>

                <!-- Stats -->
                <div class="pm-stats">
                    <div class="stat-card">
                        <span class="stat-value" id="stat-total">0</span>
                        <span class="stat-label">Total</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-active">0</span>
                        <span class="stat-label">Actifs</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-favorites">0</span>
                        <span class="stat-label">Favoris</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-sessions">0</span>
                        <span class="stat-label">Sessions</span>
                    </div>
                </div>

                <!-- Filters -->
                <div class="pm-filters">
                    <div class="search-box">
                        <input type="text" id="search-profiles" class="form-control" placeholder="Rechercher...">
                    </div>
                    <select id="filter-tag" class="form-control">
                        <option value="">Tous les tags</option>
                    </select>
                    <select id="filter-status" class="form-control">
                        <option value="all">Tous les statuts</option>
                        <option value="active">Actifs</option>
                        <option value="inactive">Inactifs</option>
                        <option value="error">En erreur</option>
                    </select>
                    <label class="checkbox-label">
                        <input type="checkbox" id="filter-favorites">
                        ⭐ Favoris uniquement
                    </label>
                    <select id="sort-profiles" class="form-control">
                        <option value="name-asc">Nom A-Z</option>
                        <option value="name-desc">Nom Z-A</option>
                        <option value="created-desc">Plus récent</option>
                        <option value="created-asc">Plus ancien</option>
                        <option value="sessions-desc">Plus utilisé</option>
                    </select>
                </div>

                <!-- Bulk Actions -->
                <div class="pm-bulk-actions" id="bulk-actions" style="display: none;">
                    <span id="selected-count">0 sélectionné(s)</span>
                    <button class="btn btn-sm btn-secondary" id="btn-bulk-tag">🏷️ Ajouter tag</button>
                    <button class="btn btn-sm btn-secondary" id="btn-bulk-favorite">⭐ Favoris</button>
                    <button class="btn btn-sm btn-danger" id="btn-bulk-delete">🗑️ Supprimer</button>
                    <button class="btn btn-sm" id="btn-clear-selection">✕ Annuler</button>
                </div>

                <!-- Profiles Grid -->
                <div class="pm-grid" id="profiles-grid">
                    <p class="text-secondary text-center" style="grid-column: 1/-1;">Chargement...</p>
                </div>

                <!-- Profile Editor Modal -->
                <div id="profile-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 600px;">
                        <div class="modal-header">
                            <h3 id="profile-modal-title">Profil</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-row">
                                <div class="form-group">
                                    <label>Nom *</label>
                                    <input type="text" id="profile-name" class="form-control" placeholder="Nom du profil">
                                </div>
                                <div class="form-group">
                                    <label>Email</label>
                                    <input type="email" id="profile-email" class="form-control" placeholder="email@example.com">
                                </div>
                            </div>
                            <div class="form-row">
                                <div class="form-group">
                                    <label>Prénom</label>
                                    <input type="text" id="profile-firstname" class="form-control">
                                </div>
                                <div class="form-group">
                                    <label>Nom de famille</label>
                                    <input type="text" id="profile-lastname" class="form-control">
                                </div>
                            </div>
                            <div class="form-row">
                                <div class="form-group">
                                    <label>Téléphone</label>
                                    <input type="tel" id="profile-phone" class="form-control">
                                </div>
                                <div class="form-group">
                                    <label>Date de naissance</label>
                                    <input type="date" id="profile-birthdate" class="form-control">
                                </div>
                            </div>
                            <div class="form-group">
                                <label>Adresse</label>
                                <input type="text" id="profile-address" class="form-control" placeholder="Rue...">
                            </div>
                            <div class="form-row">
                                <div class="form-group">
                                    <label>Ville</label>
                                    <input type="text" id="profile-city" class="form-control">
                                </div>
                                <div class="form-group">
                                    <label>Code postal</label>
                                    <input type="text" id="profile-zipcode" class="form-control">
                                </div>
                                <div class="form-group">
                                    <label>Pays</label>
                                    <select id="profile-country" class="form-control">
                                        <option value="FR">France</option>
                                        <option value="BE">Belgique</option>
                                        <option value="CH">Suisse</option>
                                        <option value="CA">Canada</option>
                                        <option value="DE">Allemagne</option>
                                        <option value="ES">Espagne</option>
                                        <option value="IT">Italie</option>
                                        <option value="GB">Royaume-Uni</option>
                                        <option value="US">États-Unis</option>
                                    </select>
                                </div>
                            </div>
                            <div class="form-group">
                                <label>Tags</label>
                                <input type="text" id="profile-tags" class="form-control" placeholder="tag1, tag2, ...">
                            </div>
                            <div class="form-group">
                                <label>Notes</label>
                                <textarea id="profile-notes" class="form-control" rows="3" placeholder="Notes..."></textarea>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="btn-save-profile">Enregistrer</button>
                        </div>
                    </div>
                </div>

                <!-- Import Modal -->
                <div id="import-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 500px;">
                        <div class="modal-header">
                            <h3>📥 Importer des profils</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Format</label>
                                <select id="import-format" class="form-control">
                                    <option value="json">JSON</option>
                                    <option value="csv">CSV</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Fichier</label>
                                <input type="file" id="import-file" class="form-control" accept=".json,.csv">
                            </div>
                            <div class="form-group">
                                <label>
                                    <input type="checkbox" id="import-overwrite">
                                    Écraser les profils existants (par email)
                                </label>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="btn-confirm-import">Importer</button>
                        </div>
                    </div>
                </div>

                <!-- Tag Modal -->
                <div id="tag-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3>🏷️ Ajouter un tag</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Tag</label>
                                <input type="text" id="new-tag" class="form-control" placeholder="Nouveau tag...">
                            </div>
                            <div class="existing-tags" id="existing-tags">
                                <!-- Tags existants -->
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="btn-confirm-tag">Ajouter</button>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .profiles-manager-section { display: flex; flex-direction: column; gap: 1rem; }
                .pm-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
                .pm-title { display: flex; align-items: center; gap: 0.5rem; }
                .pm-title h2 { margin: 0; }
                .pm-actions { display: flex; gap: 0.5rem; flex-wrap: wrap; }
                .pm-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(100px, 1fr)); gap: 1rem; }
                .pm-stats .stat-card { padding: 1rem; background: var(--bg-secondary); border-radius: 8px; text-align: center; }
                .pm-stats .stat-value { display: block; font-size: 1.5rem; font-weight: bold; color: var(--primary); }
                .pm-stats .stat-label { font-size: 0.85rem; color: var(--text-secondary); }
                .pm-filters { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }
                .pm-filters .search-box { flex: 1; min-width: 200px; }
                .pm-filters .form-control { width: auto; }
                .checkbox-label { display: flex; align-items: center; gap: 0.5rem; cursor: pointer; }
                .pm-bulk-actions { display: flex; gap: 0.5rem; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; }
                .pm-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem; }
                .profile-card { padding: 1rem; background: var(--bg-secondary); border-radius: 12px; transition: transform 0.2s, box-shadow 0.2s; position: relative; }
                .profile-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
                .profile-card.selected { border: 2px solid var(--primary); }
                .profile-card .profile-checkbox { position: absolute; top: 0.75rem; left: 0.75rem; }
                .profile-card .profile-favorite { position: absolute; top: 0.75rem; right: 0.75rem; cursor: pointer; font-size: 1.2rem; }
                .profile-card .profile-favorite.active { color: #fbbf24; }
                .profile-card .profile-header { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem; padding-left: 1.5rem; }
                .profile-card .profile-avatar { width: 48px; height: 48px; border-radius: 50%; background: var(--primary); color: white; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 1.2rem; }
                .profile-card .profile-info { flex: 1; min-width: 0; }
                .profile-card .profile-name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
                .profile-card .profile-email { font-size: 0.85rem; color: var(--text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
                .profile-card .profile-tags { display: flex; gap: 0.25rem; flex-wrap: wrap; margin-bottom: 0.5rem; }
                .profile-card .profile-tags .tag { font-size: 0.75rem; padding: 0.125rem 0.5rem; background: var(--bg-tertiary); border-radius: 12px; }
                .profile-card .profile-meta { font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 0.75rem; }
                .profile-card .profile-actions { display: flex; gap: 0.5rem; }
                .form-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; }
                .existing-tags { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 1rem; }
                .existing-tags .tag { padding: 0.25rem 0.75rem; background: var(--bg-tertiary); border-radius: 12px; cursor: pointer; transition: background 0.2s; }
                .existing-tags .tag:hover { background: var(--primary); color: white; }
                @media (max-width: 768px) {
                    .pm-grid { grid-template-columns: 1fr; }
                    .pm-filters { flex-direction: column; align-items: stretch; }
                    .pm-filters .search-box { min-width: 100%; }
                }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadProfiles() {
        try {
            const data = await this.apiGet('/api/profiles');
            this.profiles = Array.isArray(data) ? data : [];
            this.applyFiltersAndSort();
        } catch (error) {
            console.error('[ProfilesManager] Erreur chargement profils:', error);
            this.showToastError('Erreur chargement des profils');
        }
    }

    async loadTags() {
        try {
            const data = await this.apiGet('/api/profiles/tags');
            this.tags = Array.isArray(data) ? data : [];
            this.renderTagFilter();
        } catch (error) {
            console.error('[ProfilesManager] Erreur chargement tags:', error);
        }
    }

    async loadStats() {
        try {
            const data = await this.apiGet('/api/profiles/stats');
            this.stats = data || {};
            this.renderStats();
        } catch (error) {
            console.error('[ProfilesManager] Erreur chargement stats:', error);
        }
    }

    async createProfile(profileData) {
        try {
            const result = await this.apiPost('/api/profiles', profileData);
            if (result.error) {
                this.showToastError(`Erreur: ${result.error}`);
                return null;
            }
            this.showSuccess('Profil créé');
            await this.loadData();
            return result;
        } catch (error) {
            console.error('[ProfilesManager] Erreur création profil:', error);
            this.showToastError('Erreur création profil');
            return null;
        }
    }

    async updateProfile(profileId, profileData) {
        try {
            await this.apiPut(`/api/profiles/${profileId}`, profileData);
            this.showSuccess('Profil mis à jour');
            await this.loadData();
        } catch (error) {
            console.error('[ProfilesManager] Erreur mise à jour profil:', error);
            this.showToastError('Erreur mise à jour');
        }
    }

    async deleteProfile(profileId) {
        try {
            await this.apiDelete(`/api/profiles/${profileId}`);
            this.showSuccess('Profil supprimé');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur suppression');
        }
    }

    async toggleFavorite(profileId) {
        try {
            await this.apiPost(`/api/profiles/${profileId}/favorite`);
            await this.loadProfiles();
        } catch (error) {
            this.showToastError('Erreur');
        }
    }

    async addTagToProfiles(profileIds, tag) {
        try {
            await this.apiPost('/api/profiles/bulk/tag', { profile_ids: profileIds, tag });
            this.showSuccess(`Tag "${tag}" ajouté`);
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur ajout tag');
        }
    }

    async deleteProfiles(profileIds) {
        try {
            await this.apiPost('/api/profiles/bulk/delete', { profile_ids: profileIds });
            this.showSuccess(`${profileIds.length} profil(s) supprimé(s)`);
            this.selectedProfiles.clear();
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur suppression');
        }
    }

    async importProfiles(file, format, overwrite) {
        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('format', format);
            formData.append('overwrite', overwrite);
            
            const result = await this.apiPost('/api/profiles/import', formData, {
                headers: {} // Let browser set Content-Type for FormData
            });
            
            this.showSuccess(`${result.imported || 0} profil(s) importé(s)`);
            await this.loadData();
        } catch (error) {
            console.error('[ProfilesManager] Erreur import:', error);
            this.showToastError('Erreur import');
        }
    }

    async exportProfiles(profileIds = null) {
        try {
            const params = profileIds ? `?ids=${profileIds.join(',')}` : '';
            window.open(`/api/profiles/export${params}`, '_blank');
        } catch (error) {
            this.showToastError('Erreur export');
        }
    }

    async createBackup() {
        try {
            this.showInfo('Création du backup...');
            await this.apiPost('/api/profiles/backup');
            this.showSuccess('Backup créé');
        } catch (error) {
            this.showToastError('Erreur backup');
        }
    }

    // ========== RENDERING ==========

    renderStats() {
        const totalEl = this.$('#stat-total');
        const activeEl = this.$('#stat-active');
        const favoritesEl = this.$('#stat-favorites');
        const sessionsEl = this.$('#stat-sessions');
        const countEl = this.$('#profiles-count');
        
        if (totalEl) totalEl.textContent = this.stats.total || 0;
        if (activeEl) activeEl.textContent = this.stats.active || 0;
        if (favoritesEl) favoritesEl.textContent = this.stats.favorites || 0;
        if (sessionsEl) sessionsEl.textContent = this.stats.total_sessions || 0;
        if (countEl) countEl.textContent = this.profiles.length;
    }

    renderTagFilter() {
        const select = this.$('#filter-tag');
        if (!select) return;
        
        const current = select.value;
        select.innerHTML = '<option value="">Tous les tags</option>';
        this.tags.forEach(tag => {
            select.innerHTML += `<option value="${this.escapeHtml(tag)}" ${tag === current ? 'selected' : ''}>${this.escapeHtml(tag)}</option>`;
        });
        
        // Existing tags in modal
        const tagsContainer = this.$('#existing-tags');
        if (tagsContainer) {
            tagsContainer.innerHTML = this.tags.map(tag => 
                `<span class="tag" data-tag="${this.escapeHtml(tag)}">${this.escapeHtml(tag)}</span>`
            ).join('');
        }
    }

    renderProfiles() {
        const container = this.$('#profiles-grid');
        if (!container) return;
        
        if (this.filteredProfiles.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center" style="grid-column: 1/-1;">Aucun profil trouvé</p>';
            return;
        }
        
        container.innerHTML = this.filteredProfiles.map(profile => {
            const initials = this.getInitials(profile.name || profile.email || '?');
            const isSelected = this.selectedProfiles.has(profile.id);
            
            return `
                <div class="profile-card ${isSelected ? 'selected' : ''}" data-id="${profile.id}">
                    <input type="checkbox" class="profile-checkbox" ${isSelected ? 'checked' : ''}>
                    <span class="profile-favorite ${profile.is_favorite ? 'active' : ''}" data-action="favorite">
                        ${profile.is_favorite ? '⭐' : '☆'}
                    </span>
                    <div class="profile-header">
                        <div class="profile-avatar">${initials}</div>
                        <div class="profile-info">
                            <div class="profile-name">${this.escapeHtml(profile.name || 'Sans nom')}</div>
                            <div class="profile-email">${this.escapeHtml(profile.email || '-')}</div>
                        </div>
                    </div>
                    ${profile.tags?.length ? `
                        <div class="profile-tags">
                            ${profile.tags.slice(0, 3).map(t => `<span class="tag">${this.escapeHtml(t)}</span>`).join('')}
                            ${profile.tags.length > 3 ? `<span class="tag">+${profile.tags.length - 3}</span>` : ''}
                        </div>
                    ` : ''}
                    <div class="profile-meta">
                        ${profile.city ? `📍 ${this.escapeHtml(profile.city)}` : ''}
                        ${profile.sessions_count ? ` • ${profile.sessions_count} sessions` : ''}
                        ${profile.last_used ? ` • ${this.timeAgo(profile.last_used)}` : ''}
                    </div>
                    <div class="profile-actions">
                        <button class="btn btn-sm btn-primary" data-action="edit">✏️ Modifier</button>
                        <button class="btn btn-sm btn-secondary" data-action="duplicate">📋</button>
                        <button class="btn btn-sm btn-danger" data-action="delete">🗑️</button>
                    </div>
                </div>
            `;
        }).join('');
    }

    updateBulkActionsVisibility() {
        const bulkActions = this.$('#bulk-actions');
        const selectedCount = this.$('#selected-count');
        
        if (bulkActions) {
            bulkActions.style.display = this.selectedProfiles.size > 0 ? 'flex' : 'none';
        }
        if (selectedCount) {
            selectedCount.textContent = `${this.selectedProfiles.size} sélectionné(s)`;
        }
    }

    // ========== FILTERING & SORTING ==========

    applyFiltersAndSort() {
        let filtered = [...this.profiles];
        
        // Search
        if (this.filters.search) {
            const search = this.filters.search.toLowerCase();
            filtered = filtered.filter(p => 
                (p.name || '').toLowerCase().includes(search) ||
                (p.email || '').toLowerCase().includes(search) ||
                (p.city || '').toLowerCase().includes(search)
            );
        }
        
        // Tag
        if (this.filters.tag) {
            filtered = filtered.filter(p => p.tags?.includes(this.filters.tag));
        }
        
        // Status
        if (this.filters.status !== 'all') {
            filtered = filtered.filter(p => p.status === this.filters.status);
        }
        
        // Favorites
        if (this.filters.favorite) {
            filtered = filtered.filter(p => p.is_favorite);
        }
        
        // Sort
        filtered.sort((a, b) => {
            let compare = 0;
            switch (this.sortBy) {
                case 'name':
                    compare = (a.name || '').localeCompare(b.name || '');
                    break;
                case 'created':
                    compare = new Date(a.created_at || 0) - new Date(b.created_at || 0);
                    break;
                case 'sessions':
                    compare = (a.sessions_count || 0) - (b.sessions_count || 0);
                    break;
            }
            return this.sortOrder === 'desc' ? -compare : compare;
        });
        
        this.filteredProfiles = filtered;
        this.renderProfiles();
    }

    // ========== HELPERS ==========

    getInitials(name) {
        return name.split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase() || '?';
    }

    // ========== MODAL MANAGEMENT ==========

    openProfileModal(profile = null) {
        this.currentProfile = profile;
        
        const modal = this.$('#profile-modal');
        const title = this.$('#profile-modal-title');
        
        if (title) title.textContent = profile ? 'Modifier le profil' : 'Nouveau profil';
        
        // Fill form
        const fields = ['name', 'email', 'firstname', 'lastname', 'phone', 'birthdate', 
                       'address', 'city', 'zipcode', 'country', 'tags', 'notes'];
        
        fields.forEach(field => {
            const el = this.$(`#profile-${field}`);
            if (!el) return;
            
            if (profile) {
                if (field === 'tags') {
                    el.value = (profile.tags || []).join(', ');
                } else {
                    el.value = profile[field] || '';
                }
            } else {
                el.value = field === 'country' ? 'FR' : '';
            }
        });
        
        modal?.classList.remove('hidden');
    }

    closeProfileModal() {
        this.$('#profile-modal')?.classList.add('hidden');
        this.currentProfile = null;
    }

    async saveProfile() {
        const name = this.$('#profile-name')?.value;
        
        if (!name) {
            this.showWarning('Le nom est requis');
            return;
        }
        
        const profileData = {
            name,
            email: this.$('#profile-email')?.value || '',
            firstname: this.$('#profile-firstname')?.value || '',
            lastname: this.$('#profile-lastname')?.value || '',
            phone: this.$('#profile-phone')?.value || '',
            birthdate: this.$('#profile-birthdate')?.value || '',
            address: this.$('#profile-address')?.value || '',
            city: this.$('#profile-city')?.value || '',
            zipcode: this.$('#profile-zipcode')?.value || '',
            country: this.$('#profile-country')?.value || 'FR',
            tags: (this.$('#profile-tags')?.value || '').split(',').map(t => t.trim()).filter(Boolean),
            notes: this.$('#profile-notes')?.value || ''
        };
        
        if (this.currentProfile) {
            await this.updateProfile(this.currentProfile.id, profileData);
        } else {
            await this.createProfile(profileData);
        }
        
        this.closeProfileModal();
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        // Header actions
        this.delegate('click', '#btn-create-profile', () => this.openProfileModal());
        this.delegate('click', '#btn-import-profiles', () => this.$('#import-modal')?.classList.remove('hidden'));
        this.delegate('click', '#btn-export-profiles', () => this.exportProfiles());
        this.delegate('click', '#btn-backup', () => this.createBackup());
        
        // Filters
        this.delegate('input', '#search-profiles', (e) => {
            this.filters.search = e.target.value;
            this.applyFiltersAndSort();
        });
        
        this.delegate('change', '#filter-tag', (e) => {
            this.filters.tag = e.target.value;
            this.applyFiltersAndSort();
        });
        
        this.delegate('change', '#filter-status', (e) => {
            this.filters.status = e.target.value;
            this.applyFiltersAndSort();
        });
        
        this.delegate('change', '#filter-favorites', (e) => {
            this.filters.favorite = e.target.checked;
            this.applyFiltersAndSort();
        });
        
        this.delegate('change', '#sort-profiles', (e) => {
            const [sortBy, sortOrder] = e.target.value.split('-');
            this.sortBy = sortBy;
            this.sortOrder = sortOrder;
            this.applyFiltersAndSort();
        });
        
        // Bulk actions
        this.delegate('click', '#btn-bulk-tag', () => this.$('#tag-modal')?.classList.remove('hidden'));
        this.delegate('click', '#btn-bulk-favorite', () => this.bulkToggleFavorite());
        this.delegate('click', '#btn-bulk-delete', () => this.confirmBulkDelete());
        this.delegate('click', '#btn-clear-selection', () => this.clearSelection());
        
        // Profile card actions
        this.delegate('change', '.profile-checkbox', (e, target) => {
            const card = target.closest('.profile-card');
            const id = card?.dataset.id;
            if (!id) return;
            
            if (target.checked) {
                this.selectedProfiles.add(id);
                card.classList.add('selected');
            } else {
                this.selectedProfiles.delete(id);
                card.classList.remove('selected');
            }
            this.updateBulkActionsVisibility();
        });
        
        this.delegate('click', '[data-action]', (e, target) => {
            const card = target.closest('.profile-card');
            const id = card?.dataset.id;
            const action = target.dataset.action;
            
            switch (action) {
                case 'favorite':
                    e.stopPropagation();
                    if (id) this.toggleFavorite(id);
                    break;
                case 'edit':
                    const profile = this.profiles.find(p => p.id === id);
                    if (profile) this.openProfileModal(profile);
                    break;
                case 'duplicate':
                    this.duplicateProfile(id);
                    break;
                case 'delete':
                    if (confirm('Supprimer ce profil ?')) {
                        this.deleteProfile(id);
                    }
                    break;
            }
        });
        
        // Modals
        this.delegate('click', '.modal-close, .modal-backdrop', () => {
            this.closeProfileModal();
            this.$('#import-modal')?.classList.add('hidden');
            this.$('#tag-modal')?.classList.add('hidden');
        });
        
        this.delegate('click', '#btn-save-profile', () => this.saveProfile());
        this.delegate('click', '#btn-confirm-import', () => this.confirmImport());
        this.delegate('click', '#btn-confirm-tag', () => this.confirmAddTag());
        
        // Existing tag click
        this.delegate('click', '#existing-tags .tag', (e, target) => {
            const tagInput = this.$('#new-tag');
            if (tagInput) tagInput.value = target.dataset.tag;
        });
    }

    async duplicateProfile(id) {
        const profile = this.profiles.find(p => p.id === id);
        if (!profile) return;
        
        const newProfile = { ...profile };
        delete newProfile.id;
        newProfile.name = `${profile.name} (copie)`;
        
        await this.createProfile(newProfile);
    }

    async bulkToggleFavorite() {
        const ids = Array.from(this.selectedProfiles);
        try {
            await this.apiPost('/api/profiles/bulk/favorite', { profile_ids: ids });
            await this.loadProfiles();
        } catch (error) {
            this.showToastError('Erreur');
        }
    }

    confirmBulkDelete() {
        const count = this.selectedProfiles.size;
        if (confirm(`Supprimer ${count} profil(s) ?`)) {
            this.deleteProfiles(Array.from(this.selectedProfiles));
        }
    }

    clearSelection() {
        this.selectedProfiles.clear();
        this.$$('.profile-card').forEach(card => card.classList.remove('selected'));
        this.$$('.profile-checkbox').forEach(cb => cb.checked = false);
        this.updateBulkActionsVisibility();
    }

    confirmImport() {
        const file = this.$('#import-file')?.files[0];
        const format = this.$('#import-format')?.value || 'json';
        const overwrite = this.$('#import-overwrite')?.checked || false;
        
        if (!file) {
            this.showWarning('Sélectionnez un fichier');
            return;
        }
        
        this.importProfiles(file, format, overwrite);
        this.$('#import-modal')?.classList.add('hidden');
    }

    confirmAddTag() {
        const tag = this.$('#new-tag')?.value?.trim();
        if (!tag) {
            this.showWarning('Entrez un tag');
            return;
        }
        
        const ids = Array.from(this.selectedProfiles);
        this.addTagToProfiles(ids, tag);
        this.$('#tag-modal')?.classList.add('hidden');
        this.$('#new-tag').value = '';
    }
}

// Export
window.ProfilesManagerSection = ProfilesManagerSection;
window.profilesManagerSection = null;
