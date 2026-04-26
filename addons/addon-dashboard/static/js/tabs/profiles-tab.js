/* ========================================
   PROFILES TAB - Gestion des profils v2
   Style similaire à Sites avec filtres et vues
   ======================================== */

class ProfilesTab {
    constructor(app) {
        this.app = app;
        this.profiles = [];
        this.currentProfile = null;
        this.editMode = false;
        this.countries = null;
        
        // État des filtres
        this.viewState = {
            filter: 'all', // all, real, test, favorites
            viewMode: 'grid', // grid, list
            search: ''
        };
        
        // Bulk edit state
        this.bulkMode = false;
        this.selectedProfiles = new Set();
        
        // Charger les favoris depuis localStorage
        this.favorites = this.loadFavorites();
        
        // Charger les pays
        this.loadCountries();
    }

    /**
     * Activer/désactiver le mode bulk edit
     */
    toggleBulkMode() {
        this.bulkMode = !this.bulkMode;
        this.selectedProfiles.clear();
        this.render();
    }

    /**
     * Sélectionner/désélectionner un profil pour le bulk edit
     */
    toggleProfileSelection(profileName) {
        if (this.selectedProfiles.has(profileName)) {
            this.selectedProfiles.delete(profileName);
        } else {
            this.selectedProfiles.add(profileName);
        }
        this.updateBulkToolbar();
    }

    /**
     * Sélectionner tous les profils visibles
     */
    selectAllProfiles() {
        const filtered = this.getFilteredProfiles();
        if (this.selectedProfiles.size === filtered.length) {
            this.selectedProfiles.clear();
        } else {
            filtered.forEach(p => this.selectedProfiles.add(p.name));
        }
        this.render();
    }

    /**
     * Obtenir les profils filtrés
     */
    getFilteredProfiles() {
        let filtered = this.profiles.slice();
        const state = this.viewState;

        if (state.filter === 'real') {
            filtered = filtered.filter(p => this.isRealProfile(p));
        } else if (state.filter === 'test') {
            filtered = filtered.filter(p => !this.isRealProfile(p));
        } else if (state.filter === 'favorites') {
            filtered = filtered.filter(p => this.isFavorite(p.name));
        }

        if (state.search) {
            const q = state.search.toLowerCase();
            filtered = filtered.filter(p => 
                p.name.toLowerCase().includes(q) ||
                (p.email && p.email.toLowerCase().includes(q))
            );
        }

        return filtered;
    }

    /**
     * Mettre à jour la toolbar bulk
     */
    updateBulkToolbar() {
        const toolbar = document.getElementById('bulk-edit-toolbar');
        const countEl = document.getElementById('bulk-selected-count');
        if (countEl) countEl.textContent = this.selectedProfiles.size;
        if (toolbar) {
            toolbar.classList.toggle('hidden', this.selectedProfiles.size === 0);
        }
        
        // Mettre à jour les checkboxes
        document.querySelectorAll('.bulk-select-checkbox').forEach(cb => {
            const name = cb.dataset.profile;
            cb.checked = this.selectedProfiles.has(name);
        });
    }

    /**
     * Bulk actions
     */
    async bulkDelete() {
        if (this.selectedProfiles.size === 0) return;
        
        const count = this.selectedProfiles.size;
        const t = (key) => this.t(key);
        
        if (!confirm(t('profiles.bulk_delete_confirm').replace('{count}', count) || `Supprimer ${count} profil(s) ?`)) {
            return;
        }

        for (const name of this.selectedProfiles) {
            try {
                await fetch(`/api/profile/${encodeURIComponent(name)}`, { method: 'DELETE' });
            } catch (e) {
                console.error(`Erreur suppression ${name}:`, e);
            }
        }

        this.selectedProfiles.clear();
        this.bulkMode = false;
        await this.app.loadAllData();
        this.app.showSuccess(t('profiles.bulk_deleted').replace('{count}', count) || `${count} profil(s) supprimé(s)`);
    }

    async bulkAddTag() {
        if (this.selectedProfiles.size === 0) return;
        
        const tagName = prompt(this.t('profiles.enter_tag_name') || 'Nom du tag:');
        if (!tagName) return;
        
        const tags = this.loadTags();
        for (const name of this.selectedProfiles) {
            if (!tags[name]) tags[name] = [];
            if (!tags[name].find(t => t.name === tagName)) {
                tags[name].push({ name: tagName, color: this.getRandomTagColor() });
            }
        }
        this.saveTags(tags);
        this.render();
        this.app.showSuccess(this.t('profiles.tag_added') || 'Tag ajouté');
    }

    getRandomTagColor() {
        const colors = ['blue', 'green', 'red', 'yellow', 'purple', 'pink', 'indigo'];
        return colors[Math.floor(Math.random() * colors.length)];
    }

    async bulkAddToFavorites() {
        for (const name of this.selectedProfiles) {
            if (!this.favorites.includes(name)) {
                this.favorites.push(name);
            }
        }
        this.saveFavorites();
        this.render();
        this.app.showSuccess(this.t('profiles.added_to_favorites') || 'Ajouté aux favoris');
    }

    async bulkRemoveFromFavorites() {
        this.favorites = this.favorites.filter(f => !this.selectedProfiles.has(f));
        this.saveFavorites();
        this.render();
        this.app.showSuccess(this.t('profiles.removed_from_favorites') || 'Retiré des favoris');
    }

    async bulkExport() {
        if (this.selectedProfiles.size === 0) return;
        
        const profilesToExport = this.profiles.filter(p => this.selectedProfiles.has(p.name));
        const blob = new Blob([JSON.stringify(profilesToExport, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `profiles_export_${this.selectedProfiles.size}.json`;
        a.click();
        URL.revokeObjectURL(url);
        
        this.app.showSuccess(this.t('profiles.exported').replace('{count}', this.selectedProfiles.size) || `${this.selectedProfiles.size} profil(s) exporté(s)`);
    }

    /**
     * Charger les favoris depuis localStorage
     */
    loadFavorites() {
        try {
            return JSON.parse(localStorage.getItem('profile-favorites') || '[]');
        } catch {
            return [];
        }
    }

    /**
     * Sauvegarder les favoris dans localStorage
     */
    saveFavorites() {
        localStorage.setItem('profile-favorites', JSON.stringify(this.favorites));
    }

    /**
     * Toggle favori pour un profil
     */
    toggleFavorite(profileName) {
        const index = this.favorites.indexOf(profileName);
        if (index >= 0) {
            this.favorites.splice(index, 1);
        } else {
            this.favorites.push(profileName);
        }
        this.saveFavorites();
        this.updateContent();
    }

    /**
     * Vérifier si un profil est favori
     */
    isFavorite(profileName) {
        return this.favorites.includes(profileName);
    }

    // ========== TAGS / LABELS ==========

    /**
     * Charger les tags depuis localStorage
     */
    loadTags() {
        try {
            return JSON.parse(localStorage.getItem('profile-tags') || '{}');
        } catch {
            return {};
        }
    }

    /**
     * Sauvegarder les tags
     */
    saveTags(tags) {
        localStorage.setItem('profile-tags', JSON.stringify(tags));
    }

    /**
     * Obtenir les tags d'un profil
     */
    getProfileTags(profileName) {
        const allTags = this.loadTags();
        return allTags[profileName] || [];
    }

    /**
     * Ajouter un tag à un profil
     */
    addTag(profileName, tagName, tagColor = 'blue') {
        const allTags = this.loadTags();
        if (!allTags[profileName]) {
            allTags[profileName] = [];
        }
        // Éviter les doublons
        if (!allTags[profileName].find(t => t.name === tagName)) {
            allTags[profileName].push({ name: tagName, color: tagColor });
            this.saveTags(allTags);
        }
        this.updateContent();
    }

    /**
     * Supprimer un tag d'un profil
     */
    removeTag(profileName, tagName) {
        const allTags = this.loadTags();
        if (allTags[profileName]) {
            allTags[profileName] = allTags[profileName].filter(t => t.name !== tagName);
            if (allTags[profileName].length === 0) {
                delete allTags[profileName];
            }
            this.saveTags(allTags);
        }
        this.updateContent();
    }

    /**
     * Afficher le modal d'ajout de tag
     */
    showAddTagModal(profileName) {
        const colors = ['blue', 'green', 'yellow', 'red', 'purple', 'pink', 'gray', 'cyan'];
        const currentTags = this.getProfileTags(profileName);
        
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'tag-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.profilesTab.closeTagModal()"></div>
            <div class="modal-content" style="max-width: 400px;">
                <div class="modal-header">
                    <h3>🏷️ ${this.t('profiles.manage_tags')}: ${profileName}</h3>
                    <button class="btn-icon" onclick="window.profilesTab.closeTagModal()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="tags-container" style="margin-bottom: 1rem;">
                        ${currentTags.map(tag => `
                            <span class="tag tag-${tag.color} tag-removable" onclick="window.profilesTab.removeTag('${profileName}', '${tag.name}')">
                                ${tag.name}
                                <span class="tag-remove">×</span>
                            </span>
                        `).join('')}
                        ${currentTags.length === 0 ? `<span style="color: var(--text-tertiary); font-size: 0.85rem;">${this.t('profiles.no_tags')}</span>` : ''}
                    </div>
                    <div class="tag-input">
                        <input type="text" id="new-tag-name" placeholder="${this.t('profiles.new_tag')}" maxlength="20">
                        <select id="new-tag-color" style="width: 80px;">
                            ${colors.map(c => `<option value="${c}">${c}</option>`).join('')}
                        </select>
                        <button class="btn btn-primary btn-small" onclick="window.profilesTab.addTagFromModal('${profileName}')">+</button>
                    </div>
                    <div style="margin-top: 1rem;">
                        <p style="font-size: 0.8rem; color: var(--text-secondary);">${this.t('profiles.common_tags')}:</p>
                        <div class="tags-container" style="margin-top: 0.5rem;">
                            ${['VIP', 'Test', 'EU', 'US', 'Main', 'Backup'].map(tag => `
                                <span class="tag tag-gray" style="cursor: pointer;" onclick="document.getElementById('new-tag-name').value='${tag}'">${tag}</span>
                            `).join('')}
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="window.profilesTab.closeTagModal()">${this.t('action.close') || 'Fermer'}</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        document.getElementById('new-tag-name').focus();
    }

    addTagFromModal(profileName) {
        const nameInput = document.getElementById('new-tag-name');
        const colorSelect = document.getElementById('new-tag-color');
        const name = nameInput?.value.trim();
        const color = colorSelect?.value || 'blue';
        
        if (name) {
            this.addTag(profileName, name, color);
            this.closeTagModal();
            this.showAddTagModal(profileName); // Rouvrir avec les nouveaux tags
        }
    }

    closeTagModal() {
        const modal = document.getElementById('tag-modal');
        if (modal) modal.remove();
    }

    /**
     * Rendre les tags HTML pour un profil
     */
    renderTags(profileName) {
        const tags = this.getProfileTags(profileName);
        if (tags.length === 0) return '';
        
        return `
            <div class="tags-container">
                ${tags.slice(0, 3).map(tag => `
                    <span class="tag tag-${tag.color}">${tag.name}</span>
                `).join('')}
                ${tags.length > 3 ? `<span class="tag tag-gray">+${tags.length - 3}</span>` : ''}
            </div>
        `;
    }
    
    /**
     * Charger la liste des pays depuis l'API
     */
    async loadCountries() {
        try {
            const response = await fetch('/api/countries');
            const data = await response.json();
            if (data.countries) {
                this.countries = data.countries;
            }
        } catch (error) {
            console.error('Erreur chargement pays:', error);
        }
    }
    
    /**
     * Générer les options du select pays avec drapeaux
     */
    getCountryOptions(selectedCode = 'FR') {
        // Pays prioritaires en haut de liste
        const priorityCountries = ['FR', 'BE', 'CH', 'LU', 'MC', 'DE', 'AT', 'ES', 'PT', 'IT', 'NL', 'GB', 'US', 'CA'];
        
        // Fonction pour générer le drapeau emoji à partir du code ISO
        const getFlag = (code) => {
            const offset = 127397;
            return String.fromCodePoint(...[...code.toUpperCase()].map(c => c.charCodeAt(0) + offset));
        };
        
        if (!this.countries) {
            // Fallback si pas encore chargé
            return priorityCountries.map(code => 
                `<option value="${code}" ${code === selectedCode ? 'selected' : ''}>${getFlag(code)} ${code}</option>`
            ).join('');
        }
        
        let options = [];
        
        // D'abord les pays prioritaires
        for (const code of priorityCountries) {
            if (this.countries[code]) {
                const selected = code === selectedCode ? 'selected' : '';
                options.push(`<option value="${code}" ${selected}>${getFlag(code)} ${this.countries[code].name}</option>`);
            }
        }
        
        // Séparateur
        options.push('<option disabled>──────────</option>');
        
        // Ensuite tous les autres pays triés par nom
        const otherCountries = Object.entries(this.countries)
            .filter(([code]) => !priorityCountries.includes(code))
            .sort((a, b) => a[1].name.localeCompare(b[1].name));
        
        for (const [code, info] of otherCountries) {
            const selected = code === selectedCode ? 'selected' : '';
            options.push(`<option value="${code}" ${selected}>${getFlag(code)} ${info.name}</option>`);
        }
        
        return options.join('');
    }

    /**
     * Obtenir la traduction
     */
    t(key) {
        return i18n?.t(key) || key;
    }

    /**
     * Rendre l'onglet Profils
     */
    render(targetContainer = null) {
        // Utiliser le conteneur passe en parametre (sous-section #profiles-list)
        // ou fallback sur le conteneur #profiles-list directement
        const container = targetContainer || document.getElementById('profiles-list') || document.querySelector('#tab-profiles .tab-body');
        if (!container) return;

        this.profiles = this.app.data.profiles || [];
        const state = this.viewState;

        // Compter par catégorie
        const realCount = this.profiles.filter(p => this.isRealProfile(p)).length;
        const testCount = this.profiles.length - realCount;

        container.innerHTML = `
            <!-- Toolbar -->
            <div class="profiles-toolbar">
                <div class="toolbar-left">
                    <!-- Filtre type -->
                    <select id="profile-filter" class="toolbar-select" onchange="window.profilesTab.setFilter(this.value)">
                        <option value="all" ${state.filter === 'all' ? 'selected' : ''}>📦 ${this.t('profiles.all')} (${this.profiles.length})</option>
                        <option value="favorites" ${state.filter === 'favorites' ? 'selected' : ''}>⭐ ${this.t('profiles.favorites')} (${this.favorites.length})</option>
                        <option value="real" ${state.filter === 'real' ? 'selected' : ''}>✅ ${this.t('profiles.real')} (${realCount})</option>
                        <option value="test" ${state.filter === 'test' ? 'selected' : ''}>🧪 ${this.t('profiles.test')} (${testCount})</option>
                    </select>

                    <!-- Recherche -->
                    <div class="search-box">
                        <input type="text" id="profile-search" placeholder="🔍 ${this.t('profiles.search')}" 
                               value="${state.search}"
                               onkeyup="window.profilesTab.search(this.value)">
                    </div>
                </div>

                <div class="toolbar-right">
                    <!-- Actions -->
                    <button class="btn btn-primary btn-small" onclick="window.profilesTab.showCreateModal()" data-tooltip="${this.t('profiles.new')}">
                        ➕ ${this.t('profiles.new')}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.profilesTab.exportProfiles()" data-tooltip="${this.t('profiles.export_all')}">
                        📤 ${this.t('profiles.export')}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.profilesTab.importProfiles()" data-tooltip="${this.t('profiles.import_hint')}">
                        📥 ${this.t('profiles.import')}
                    </button>
                    <button class="btn btn-secondary btn-small ${this.bulkMode ? 'active' : ''}" 
                            onclick="window.profilesTab.toggleBulkMode()" 
                            data-tooltip="${this.t('profiles.bulk_edit') || 'Édition multiple'}">
                        ✅ ${this.t('profiles.bulk') || 'Bulk'}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.profilesTab.refreshProfiles()" data-tooltip="${this.t('profiles.refresh')}">
                        🔄
                    </button>
                    
                    <!-- Vue toggle -->
                    <div class="view-toggle">
                        <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                onclick="window.profilesTab.setViewMode('grid')" data-tooltip="${this.t('profiles.grid_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="window.profilesTab.setViewMode('list')" data-tooltip="${this.t('profiles.list_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="2" width="14" height="3" rx="1"/>
                                <rect x="1" y="7" width="14" height="3" rx="1"/>
                                <rect x="1" y="12" width="14" height="3" rx="1"/>
                            </svg>
                        </button>
                    </div>
                </div>
            </div>

            <!-- Bulk Edit Toolbar -->
            <div id="bulk-edit-toolbar" class="bulk-edit-toolbar ${this.bulkMode && this.selectedProfiles.size > 0 ? '' : 'hidden'}">
                <input type="checkbox" class="bulk-select-checkbox" 
                       onchange="window.profilesTab.selectAllProfiles()"
                       ${this.selectedProfiles.size === this.getFilteredProfiles().length ? 'checked' : ''}>
                <span id="bulk-selected-count">${this.selectedProfiles.size}</span> ${this.t('profiles.selected') || 'sélectionné(s)'}
                <div style="flex: 1;"></div>
                <button class="btn btn-small btn-secondary" onclick="window.profilesTab.bulkAddTag()">🏷️ ${this.t('profiles.add_tag') || 'Ajouter tag'}</button>
                <button class="btn btn-small btn-secondary" onclick="window.profilesTab.bulkAddToFavorites()">⭐ ${this.t('profiles.add_favorites') || 'Favoris'}</button>
                <button class="btn btn-small btn-secondary" onclick="window.profilesTab.bulkExport()">📤 ${this.t('profiles.export') || 'Exporter'}</button>
                <button class="btn btn-small btn-danger" onclick="window.profilesTab.bulkDelete()">🗑️ ${this.t('action.delete') || 'Supprimer'}</button>
            </div>

            <!-- Container des profils -->
            <div id="profiles-container" class="profiles-container ${state.viewMode}-view">
                ${this.renderProfilesContent()}
            </div>

            ${this.renderModal()}
        `;
    }

    /**
     * Détecter si c'est un profil réel ou test
     */
    isRealProfile(profile) {
        const name = profile.name.toLowerCase();
        // Profil test si contient "test", "random", "fake", "demo"
        return !name.includes('test') && !name.includes('random') && !name.includes('fake') && !name.includes('demo');
    }

    /**
     * Valider un profil et retourner les résultats détaillés
     */
    validateProfile(profile) {
        const checks = {
            hasFirstName: !!(profile.first_name || profile.identity?.first_name),
            hasLastName: !!(profile.last_name || profile.identity?.last_name),
            hasEmail: !!(profile.email || profile.identity?.email),
            hasPhone: !!(profile.phone || profile.identity?.phone),
            hasAddress: !!(profile.address || profile.identity?.address || profile.identity?.street),
            hasCity: !!(profile.city || profile.identity?.city),
            hasPostalCode: !!(profile.postal_code || profile.identity?.postal_code || profile.identity?.zip),
            hasCountry: !!(profile.country || profile.identity?.country),
        };

        const total = Object.keys(checks).length;
        const valid = Object.values(checks).filter(Boolean).length;
        const percentage = Math.round((valid / total) * 100);

        let status = 'incomplete';
        if (percentage === 100) status = 'complete';
        else if (percentage >= 60) status = 'warning';

        return { checks, valid, total, percentage, status };
    }

    /**
     * Rendre le badge de validation
     */
    renderValidationBadge(profile) {
        const validation = this.validateProfile(profile);
        const t = (key) => this.t(key);
        
        const labels = {
            complete: t('validation.complete') || 'Complet',
            warning: t('validation.partial') || 'Partiel',
            incomplete: t('validation.incomplete') || 'Incomplet',
        };

        const icons = { complete: '✅', warning: '⚠️', incomplete: '❌' };

        return `
            <span class="profile-validation-badge ${validation.status}" 
                  onclick="event.stopPropagation(); window.profilesTab.showValidationDetails('${profile.name}')"
                  data-tooltip="${validation.percentage}% - Cliquer pour détails">
                ${icons[validation.status]} ${validation.percentage}%
            </span>
        `;
    }

    /**
     * Afficher les détails de validation d'un profil
     */
    showValidationDetails(profileName) {
        const profile = this.profiles.find(p => p.name === profileName);
        if (!profile) return;

        const validation = this.validateProfile(profile);
        const t = (key) => this.t(key);

        const checkLabels = {
            hasFirstName: t('validation.first_name') || 'Prénom',
            hasLastName: t('validation.last_name') || 'Nom',
            hasEmail: t('validation.email') || 'Email',
            hasPhone: t('validation.phone') || 'Téléphone',
            hasAddress: t('validation.address') || 'Adresse',
            hasCity: t('validation.city') || 'Ville',
            hasPostalCode: t('validation.postal_code') || 'Code postal',
            hasCountry: t('validation.country') || 'Pays',
        };

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'validation-details-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="modal-content" style="max-width: 400px;">
                <div class="modal-header">
                    <h3>📋 ${t('validation.title') || 'Validation du profil'}</h3>
                    <button class="btn-icon" onclick="this.closest('.modal').remove()">✕</button>
                </div>
                <div class="modal-body">
                    <div style="text-align: center; margin-bottom: 1rem;">
                        <div style="font-size: 3rem; margin-bottom: 0.5rem;">
                            ${validation.percentage === 100 ? '🎉' : validation.percentage >= 60 ? '📝' : '⚠️'}
                        </div>
                        <h4 style="margin: 0;">${profile.name}</h4>
                        <span class="profile-validation-badge ${validation.status}" style="margin-top: 0.5rem; display: inline-block;">
                            ${validation.percentage}% ${validation.status === 'complete' ? 'Complet' : validation.status === 'warning' ? 'Partiel' : 'Incomplet'}
                        </span>
                    </div>
                    <div class="validation-checklist">
                        ${Object.entries(validation.checks).map(([key, value]) => `
                            <div class="validation-item ${value ? 'valid' : 'invalid'}">
                                ${value ? '✅' : '❌'} ${checkLabels[key]}
                            </div>
                        `).join('')}
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; justify-content: space-between;">
                    <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">
                        ${t('action.close') || 'Fermer'}
                    </button>
                    <button class="btn btn-primary" onclick="this.closest('.modal').remove(); window.profilesTab.editProfile('${profile.name}')">
                        ✏️ ${t('profiles.edit') || 'Modifier'}
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    /**
     * Vérifier si le profil a une identity complète
     * Bug fix: vérifier aussi les champs au niveau racine (pas seulement dans profile.identity)
     */
    hasIdentity(profile) {
        // Vérifier email au niveau racine ou dans identity
        const email = (profile.email || profile.identity?.email || '').trim();
        // Vérifier prénom/nom au niveau racine ou dans identity
        const firstName = (profile.first_name || profile.identity?.first_name || '').trim();
        const lastName = (profile.last_name || profile.identity?.last_name || '').trim();
        // Vérifier adresse/ville/téléphone aussi (un profil minimal peut avoir juste ces infos)
        const address = (profile.address || profile.identity?.address || '').trim();
        const phone = (profile.phone || profile.identity?.phone || '').trim();
        
        // Identity valide si: email OU (prénom ET nom) OU adresse OU téléphone
        return email || (firstName && lastName) || address || phone;
    }

    /**
     * Rendre le contenu filtré
     */
    renderProfilesContent() {
        let filtered = this.profiles.slice();
        const state = this.viewState;

        // Filtre par type
        if (state.filter === 'real') {
            filtered = filtered.filter(p => this.isRealProfile(p));
        } else if (state.filter === 'test') {
            filtered = filtered.filter(p => !this.isRealProfile(p));
        } else if (state.filter === 'favorites') {
            filtered = filtered.filter(p => this.isFavorite(p.name));
        }

        // Filtre par recherche
        if (state.search) {
            const q = state.search.toLowerCase();
            filtered = filtered.filter(p => 
                p.name.toLowerCase().includes(q) ||
                (p.email && p.email.toLowerCase().includes(q)) ||
                (p.first_name && p.first_name.toLowerCase().includes(q)) ||
                (p.last_name && p.last_name.toLowerCase().includes(q))
            );
        }

        // Trier par nom
        filtered.sort((a, b) => a.name.localeCompare(b.name));

        if (filtered.length === 0) {
            return `
                <div class="empty-state" style="grid-column: 1 / -1;">
                    <div class="empty-icon">👤</div>
                    <h3>${this.t('profiles.empty')}</h3>
                    <p>${this.t('profiles.empty_hint')}</p>
                    <button class="btn btn-primary mt-2" onclick="window.profilesTab.showCreateModal()">
                        ➕ ${this.t('profiles.new')}
                    </button>
                </div>
            `;
        }

        return filtered.map(profile => this.renderProfileCard(profile)).join('');
    }

    /**
     * Rendre une carte profil
     */
    renderProfileCard(profile) {
        const isReal = this.isRealProfile(profile);
        const hasId = this.hasIdentity(profile);
        const initials = this.getInitials(profile);
        const email = profile.email || profile.identity?.email || '';
        const fullName = this.getFullName(profile);
        const state = this.viewState;
        const isFav = this.isFavorite(profile.name);

        const isSelected = this.selectedProfiles.has(profile.name);

        if (state.viewMode === 'list') {
            return `
                <div class="profile-list-item ${isReal ? 'real' : 'test'} ${isSelected ? 'selected' : ''}" data-profile="${profile.name}">
                    ${this.bulkMode ? `
                        <input type="checkbox" class="bulk-select-checkbox" 
                               data-profile="${profile.name}"
                               ${isSelected ? 'checked' : ''}
                               onchange="window.profilesTab.toggleProfileSelection('${profile.name}')">
                    ` : ''}
                    <button class="btn-icon btn-favorite ${isFav ? 'active' : ''}" 
                            onclick="window.profilesTab.toggleFavorite('${profile.name}')" 
                            data-tooltip="${isFav ? this.t('profiles.unfavorite') : this.t('profiles.favorite')}"
                            style="color: ${isFav ? '#f59e0b' : 'inherit'};">
                        ${isFav ? '⭐' : '☆'}
                    </button>
                    <div class="profile-list-avatar ${isReal ? 'real' : 'test'}">${initials}</div>
                    <div class="profile-list-name">${profile.name}</div>
                    <div class="profile-list-email">${email || '—'}</div>
                    <div class="profile-list-fullname">${fullName || '—'}</div>
                    <div class="profile-list-status">
                        ${this.renderValidationBadge(profile)}
                    </div>
                    <div class="profile-list-actions">
                        <button class="btn-icon" onclick="window.profilesTab.viewProfile('${profile.name}')" data-tooltip="${this.t('profiles.view')}">👁️</button>
                        <button class="btn-icon" onclick="window.profilesTab.editProfile('${profile.name}')" data-tooltip="${this.t('profiles.edit')}">✏️</button>
                        <button class="btn-icon" onclick="window.profilesTab.duplicateProfile('${profile.name}')" data-tooltip="${this.t('profiles.duplicate')}">📋</button>
                        <button class="btn-icon btn-danger" onclick="window.profilesTab.deleteProfile('${profile.name}')" data-tooltip="${this.t('profiles.delete')}">🗑️</button>
                    </div>
                </div>
            `;
        }

        // Vue grille
        return `
            <div class="profile-card ${isReal ? 'real' : 'test'} ${isSelected ? 'selected' : ''}" data-profile="${profile.name}">
                ${this.bulkMode ? `
                    <div class="select-overlay">
                        <input type="checkbox" class="bulk-select-checkbox" 
                               data-profile="${profile.name}"
                               ${isSelected ? 'checked' : ''}
                               onchange="window.profilesTab.toggleProfileSelection('${profile.name}')">
                    </div>
                ` : ''}
                <button class="btn-favorite-card ${isFav ? 'active' : ''}" 
                        onclick="event.stopPropagation(); window.profilesTab.toggleFavorite('${profile.name}')" 
                        data-tooltip="${isFav ? this.t('profiles.unfavorite') : this.t('profiles.favorite')}"
                        style="position: absolute; top: 8px; right: ${this.bulkMode ? '40px' : '8px'}; background: none; border: none; cursor: pointer; font-size: 1.2rem; color: ${isFav ? '#f59e0b' : 'var(--text-tertiary)'};">
                    ${isFav ? '⭐' : '☆'}
                </button>
                <div class="profile-card-header">
                    <div class="profile-avatar ${isReal ? 'real' : 'test'}">${initials}</div>
                    <div class="profile-info">
                        <h4 class="profile-name">${profile.name}</h4>
                        <span class="profile-badge ${isReal ? 'badge-success' : 'badge-info'}">
                            ${isReal ? '✅ Réel' : '🧪 Test'}
                        </span>
                    </div>
                </div>
                <div class="profile-card-body">
                    ${hasId ? `
                        <div class="profile-detail"><span class="label">👤</span> ${fullName || '—'}</div>
                        <div class="profile-detail"><span class="label">📧</span> ${email || '—'}</div>
                        ${profile.identity?.phone ? `<div class="profile-detail"><span class="label">📱</span> ${profile.identity.phone}</div>` : ''}
                        ${profile.identity?.city ? `<div class="profile-detail"><span class="label">📍</span> ${profile.identity.city}${profile.identity.country ? ', ' + profile.identity.country : ''}</div>` : ''}
                    ` : `
                        <div class="profile-incomplete">
                            <span class="icon">⚠️</span>
                            <span>${this.t('profiles.incomplete')}</span>
                        </div>
                    `}
                    ${this.renderTags(profile.name)}
                </div>
                <div class="profile-card-footer">
                    <button class="btn btn-small btn-secondary" onclick="window.profilesTab.showAddTagModal('${profile.name}')" data-tooltip="${this.t('profiles.manage_tags')}">🏷️</button>
                    <button class="btn btn-small btn-secondary" onclick="window.profilesTab.viewProfile('${profile.name}')" data-tooltip="${this.t('profiles.view')}">👁️</button>
                    <button class="btn btn-small btn-primary" onclick="window.profilesTab.editProfile('${profile.name}')" data-tooltip="${this.t('profiles.edit')}">✏️</button>
                    <button class="btn btn-small btn-secondary" onclick="window.profilesTab.duplicateProfile('${profile.name}')" data-tooltip="${this.t('profiles.duplicate')}">📋</button>
                    <button class="btn btn-small btn-danger" onclick="window.profilesTab.deleteProfile('${profile.name}')" data-tooltip="${this.t('profiles.delete')}">🗑️</button>
                </div>
            </div>
        `;
    }

    /**
     * Obtenir le nom complet
     */
    getFullName(profile) {
        const fn = profile.first_name || profile.identity?.first_name || '';
        const ln = profile.last_name || profile.identity?.last_name || '';
        return [fn, ln].filter(Boolean).join(' ');
    }

    /**
     * Obtenir les initiales
     */
    getInitials(profile) {
        const fn = profile.first_name || profile.identity?.first_name || '';
        const ln = profile.last_name || profile.identity?.last_name || '';
        
        if (fn && ln) {
            return (fn[0] + ln[0]).toUpperCase();
        } else if (profile.name) {
            // Prendre les 2 premières lettres du nom
            const parts = profile.name.replace(/[_-]/g, ' ').split(' ');
            if (parts.length >= 2) {
                return (parts[0][0] + parts[1][0]).toUpperCase();
            }
            return profile.name.substring(0, 2).toUpperCase();
        }
        return '??';
    }

    /**
     * Rendre le modal d'édition complet - Design Premium
     */
    renderModal() {
        return `
            <div id="profile-modal" class="modal" style="display: none;">
                <div class="modal-backdrop" onclick="window.profilesTab.closeModal()"></div>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3 id="modal-title">✨ ${this.t('profiles.new')}</h3>
                        <button class="btn-icon" onclick="window.profilesTab.closeModal()">✕</button>
                    </div>
                    <div class="modal-body">
                        <!-- Section Identité -->
                        <div class="form-section">
                            <h4 class="form-section-title">Identité</h4>
                            <div class="form-section-content">
                                <div class="form-group">
                                    <label for="profile-name">Nom du profil *</label>
                                    <input type="text" id="profile-name" class="form-input" placeholder="Ex: Mon_Profil_Principal">
                                </div>
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-firstname">Prénom</label>
                                        <input type="text" id="profile-firstname" class="form-input" placeholder="Jean">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-lastname">Nom</label>
                                        <input type="text" id="profile-lastname" class="form-input" placeholder="Dupont">
                                    </div>
                                </div>
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-email">Email</label>
                                        <input type="email" id="profile-email" class="form-input" placeholder="email@example.com">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-phone">Téléphone</label>
                                        <input type="tel" id="profile-phone" class="form-input" placeholder="+33 6 12 34 56 78">
                                    </div>
                                </div>
                                <div class="form-group">
                                    <label for="profile-address">Adresse</label>
                                    <input type="text" id="profile-address" class="form-input" placeholder="123 Rue de la Paix">
                                </div>
                                <div class="form-row form-row-3">
                                    <div class="form-group">
                                        <label for="profile-zip">Code postal</label>
                                        <input type="text" id="profile-zip" class="form-input" placeholder="75001">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-city">Ville</label>
                                        <input type="text" id="profile-city" class="form-input" placeholder="Paris">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-country">Pays</label>
                                        <select id="profile-country" class="form-input">
                                            ${this.getCountryOptions('FR')}
                                        </select>
                                    </div>
                                </div>
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-promo">Code promo</label>
                                        <input type="text" id="profile-promo" class="form-input" placeholder="SAVE20">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-comment">Notes</label>
                                        <input type="text" id="profile-comment" class="form-input" placeholder="Notes personnelles...">
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Section Livraison -->
                        <div class="form-section">
                            <h4 class="form-section-title">Livraison</h4>
                            <div class="form-section-content">
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-delivery-type">Mode de livraison</label>
                                        <select id="profile-delivery-type" class="form-input" onchange="window.profilesTab.toggleDeliveryOptions()">
                                            <option value="domicile">📦 À domicile</option>
                                            <option value="point_relais">📍 Point relais</option>
                                        </select>
                                    </div>
                                    <div class="form-group" id="delivery-carrier-group">
                                        <label for="profile-carrier">Transporteur</label>
                                        <select id="profile-carrier" class="form-input">
                                            <option value="">— Choisir —</option>
                                            <option value="chronopost">🚀 Chronopost</option>
                                            <option value="colissimo">📬 Colissimo</option>
                                            <option value="mondial_relay">🌍 Mondial Relay</option>
                                            <option value="relais_colis">📦 Relais Colis</option>
                                            <option value="ups">🟤 UPS</option>
                                            <option value="dhl">🟡 DHL</option>
                                        </select>
                                    </div>
                                </div>
                                <div class="form-group" id="delivery-points-group">
                                    <label for="profile-preferred-points">Points relais préférés <small>(un par ligne)</small></label>
                                    <textarea id="profile-preferred-points" class="form-input form-textarea" rows="2" placeholder="Tabac Presse Centre&#10;Carrefour City"></textarea>
                                </div>
                            </div>
                        </div>

                        <!-- Section Paiement -->
                        <div class="form-section">
                            <h4 class="form-section-title">Paiement</h4>
                            <div class="form-section-content">
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-card-name">Nom de la carte</label>
                                        <input type="text" id="profile-card-name" class="form-input" placeholder="REVOLUT Principal">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-card-holder">Titulaire</label>
                                        <input type="text" id="profile-card-holder" class="form-input" placeholder="JEAN DUPONT">
                                    </div>
                                </div>
                                <div class="form-group">
                                    <label for="profile-card-number">Numéro de carte</label>
                                    <input type="text" id="profile-card-number" class="form-input" placeholder="4111 1111 1111 1111" maxlength="19">
                                </div>
                                <div class="form-row">
                                    <div class="form-group">
                                        <label for="profile-card-expiry">Expiration</label>
                                        <input type="text" id="profile-card-expiry" class="form-input" placeholder="MM/YY" maxlength="5">
                                    </div>
                                    <div class="form-group">
                                        <label for="profile-card-cvv">CVV</label>
                                        <input type="text" id="profile-card-cvv" class="form-input" placeholder="•••" maxlength="4">
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Section Mots de passe -->
                        <div class="form-section">
                            <h4 class="form-section-title">Mots de passe</h4>
                            <div class="form-section-content">
                                <div id="site-passwords-container">
                                    <!-- Dynamically filled -->
                                </div>
                                <button type="button" class="btn-add-site" onclick="window.profilesTab.addSitePassword()">
                                    <span>➕</span> Ajouter un site
                                </button>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.profilesTab.closeModal()">Annuler</button>
                        <button class="btn btn-primary" onclick="window.profilesTab.saveProfile()">💾 Sauvegarder</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Toggle options livraison selon le type
     */
    toggleDeliveryOptions() {
        const type = document.getElementById('profile-delivery-type').value;
        const carrierGroup = document.getElementById('delivery-carrier-group');
        const pointsGroup = document.getElementById('delivery-points-group');
        
        if (type === 'point_relais') {
            carrierGroup.style.display = 'block';
            pointsGroup.style.display = 'block';
        } else {
            carrierGroup.style.display = 'none';
            pointsGroup.style.display = 'none';
        }
    }

    /**
     * Ajouter un champ mot de passe site
     */
    /**
     * Générer un mot de passe sécurisé
     */
    generatePassword(length = 16) {
        const uppercase = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
        const lowercase = 'abcdefghijklmnopqrstuvwxyz';
        const numbers = '0123456789';
        const symbols = '@#$%&*!?';
        const allChars = uppercase + lowercase + numbers + symbols;
        
        // S'assurer qu'on a au moins un de chaque type
        let password = '';
        password += uppercase[Math.floor(Math.random() * uppercase.length)];
        password += lowercase[Math.floor(Math.random() * lowercase.length)];
        password += numbers[Math.floor(Math.random() * numbers.length)];
        password += symbols[Math.floor(Math.random() * symbols.length)];
        
        // Compléter avec des caractères aléatoires
        for (let i = password.length; i < length; i++) {
            password += allChars[Math.floor(Math.random() * allChars.length)];
        }
        
        // Mélanger le mot de passe
        return password.split('').sort(() => Math.random() - 0.5).join('');
    }

    addSitePassword(site = '', password = '') {
        const container = document.getElementById('site-passwords-container');
        const id = Date.now();
        
        // Générer un mot de passe si non fourni
        const pwd = password || this.generatePassword(16);
        
        // Traductions
        const tooltipRegen = this.t('profiles.regenerate');
        const tooltipDelete = this.t('profiles.delete');
        
        const row = document.createElement('div');
        row.className = 'site-password-row';
        row.id = `site-pwd-${id}`;
        row.innerHTML = `
            <div class="form-group">
                <input type="text" class="form-input site-domain" placeholder="exemple.com" value="${site}">
            </div>
            <div class="form-group" style="position: relative;">
                <input type="text" class="form-input site-password" value="${pwd}">
                <button type="button" class="btn-regenerate" onclick="this.previousElementSibling.value = window.profilesTab.generatePassword(16)" data-tooltip="${tooltipRegen}">🔄</button>
            </div>
            <button type="button" class="btn-icon-small" onclick="document.getElementById('site-pwd-${id}').remove()" data-tooltip="${tooltipDelete}">🗑️</button>
        `;
        container.appendChild(row);
    }

    // === Actions ===

    setFilter(filter) {
        this.viewState.filter = filter;
        this.updateContent();
    }

    setViewMode(mode) {
        this.viewState.viewMode = mode;
        this.render();
    }

    search(query) {
        this.viewState.search = query;
        clearTimeout(this._searchTimeout);
        this._searchTimeout = setTimeout(() => {
            this.updateContent();
        }, 200);
    }

    updateContent() {
        const container = document.getElementById('profiles-container');
        if (container) {
            container.innerHTML = this.renderProfilesContent();
        }
    }

    showCreateModal() {
        this.editMode = false;
        this.currentProfile = null;
        document.getElementById('modal-title').textContent = this.t('profiles.new');
        this.clearForm();
        document.getElementById('profile-modal').style.display = 'flex';
    }

    async viewProfile(profileName) {
        try {
            const response = await fetch(`/api/profile/${encodeURIComponent(profileName)}`);
            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
                return;
            }

            const identity = data.identity || {};
            const payment = data.payment || {};
            
            // Créer un modal de visualisation
            const viewModal = document.createElement('div');
            viewModal.className = 'modal';
            viewModal.id = 'profile-view-modal';
            viewModal.innerHTML = `
                <div class="modal-backdrop" onclick="document.getElementById('profile-view-modal').remove()"></div>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>👤 ${data.name}</h3>
                        <button class="btn-icon" onclick="document.getElementById('profile-view-modal').remove()">✕</button>
                    </div>
                    <div class="modal-body">
                        <div class="profile-view-section">
                            <h4>📋 Identité</h4>
                            <div class="profile-view-grid">
                                <div class="profile-view-item">
                                    <span class="label">Prénom</span>
                                    <span class="value">${identity.first_name || '—'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Nom</span>
                                    <span class="value">${identity.last_name || '—'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Email</span>
                                    <span class="value">${identity.email || '—'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Téléphone</span>
                                    <span class="value">${identity.phone || '—'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Adresse</span>
                                    <span class="value">${identity.address || '—'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Ville</span>
                                    <span class="value">${identity.city || '—'} ${identity.zip_code || identity.zip || ''}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Pays</span>
                                    <span class="value">${identity.country || '—'}</span>
                                </div>
                            </div>
                        </div>
                        ${payment.card_number ? `
                        <div class="profile-view-section">
                            <h4>💳 Paiement</h4>
                            <div class="profile-view-grid">
                                <div class="profile-view-item">
                                    <span class="label">Carte</span>
                                    <span class="value">•••• ${payment.card_number.slice(-4)}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Expiration</span>
                                    <span class="value">${payment.card_expiry || '—'}</span>
                                </div>
                            </div>
                        </div>
                        ` : ''}
                        <div class="profile-view-section">
                            <h4>🔧 Configuration</h4>
                            <div class="profile-view-grid">
                                <div class="profile-view-item">
                                    <span class="label">Fingerprint</span>
                                    <span class="value">${data.fingerprint ? '✅ Configuré' : '❌ Non configuré'}</span>
                                </div>
                                <div class="profile-view-item">
                                    <span class="label">Devices</span>
                                    <span class="value">${data.devices ? Object.keys(data.devices).join(', ') : '—'}</span>
                                </div>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="document.getElementById('profile-view-modal').remove()">Fermer</button>
                        <button class="btn btn-primary" onclick="document.getElementById('profile-view-modal').remove(); window.profilesTab.editProfile('${data.name}')">✏️ Éditer</button>
                    </div>
                </div>
            `;
            
            // Supprimer l'ancien modal s'il existe
            const oldModal = document.getElementById('profile-view-modal');
            if (oldModal) oldModal.remove();
            
            document.body.appendChild(viewModal);
        } catch (error) {
            this.app.showError('Erreur lors du chargement');
        }
    }

    async editProfile(profileName) {
        try {
            const response = await fetch(`/api/profile/${encodeURIComponent(profileName)}`);
            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
                return;
            }

            this.editMode = true;
            this.currentProfile = profileName;
            this.clearForm();
            document.getElementById('modal-title').textContent = `✏️ ${profileName}`;
            
            const identity = data.identity || {};
            const payment = data.payment || {};
            const livraison = identity.livraison || {};
            const sitePasswords = identity.site_passwords || {};
            
            // Identité
            document.getElementById('profile-name').value = data.name;
            document.getElementById('profile-name').disabled = true;
            document.getElementById('profile-email').value = identity.email || '';
            document.getElementById('profile-firstname').value = identity.first_name || '';
            document.getElementById('profile-lastname').value = identity.last_name || '';
            document.getElementById('profile-phone').value = identity.phone || '';
            document.getElementById('profile-address').value = identity.address || '';
            document.getElementById('profile-city').value = identity.city || '';
            document.getElementById('profile-zip').value = identity.zip_code || identity.zip || '';
            document.getElementById('profile-country').value = identity.country || 'FR';
            document.getElementById('profile-promo').value = identity.promo_code || '';
            document.getElementById('profile-comment').value = identity.commentaire || '';
            
            // Livraison
            const deliveryType = livraison.type || 'domicile';
            document.getElementById('profile-delivery-type').value = deliveryType;
            document.getElementById('profile-carrier').value = livraison.transporteur || '';
            const preferredPoints = livraison.preferred_points || [];
            document.getElementById('profile-preferred-points').value = preferredPoints.join('\n');
            this.toggleDeliveryOptions();
            
            // Paiement
            document.getElementById('profile-card-name').value = payment.card_titre || '';
            document.getElementById('profile-card-number').value = payment.card_number || '';
            document.getElementById('profile-card-expiry').value = payment.card_expiry || '';
            document.getElementById('profile-card-cvv').value = payment.cvv || '';
            document.getElementById('profile-card-holder').value = payment.card_holder || '';
            
            // Mots de passe sites
            const pwdContainer = document.getElementById('site-passwords-container');
            pwdContainer.innerHTML = '';
            for (const [site, pwd] of Object.entries(sitePasswords)) {
                this.addSitePassword(site, pwd);
            }
            
            document.getElementById('profile-modal').style.display = 'flex';
        } catch (error) {
            this.app.showError('Erreur lors du chargement');
            console.error(error);
        }
    }

    async duplicateProfile(profileName) {
        const newName = prompt(`Nouveau nom pour la copie de "${profileName}":`, `${profileName}_copie`);
        if (!newName) return;

        try {
            const response = await fetch(`/api/profile/${encodeURIComponent(profileName)}/duplicate`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({new_name: newName})
            });
            
            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
            } else {
                this.app.showSuccess(`✓ Profil dupliqué: ${newName}`);
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la duplication');
        }
    }

    async deleteProfile(profileName) {
        if (!confirm(`Supprimer le profil "${profileName}" ?\n\nCette action est irréversible.`)) {
            return;
        }

        try {
            const response = await fetch(`/api/profile/${encodeURIComponent(profileName)}`, {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
            } else {
                this.app.showSuccess(`✓ Profil supprimé`);
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la suppression');
        }
    }

    async saveProfile() {
        const name = document.getElementById('profile-name').value.trim();
        if (!name) {
            this.app.showError('Le nom du profil est requis');
            return;
        }

        // Collecter les mots de passe sites
        const sitePasswords = {};
        document.querySelectorAll('.site-password-row').forEach(row => {
            const site = row.querySelector('.site-domain').value.trim();
            const pwd = row.querySelector('.site-password').value;
            if (site) {
                sitePasswords[site] = pwd;
            }
        });

        // Collecter les points relais préférés
        const preferredPointsText = document.getElementById('profile-preferred-points').value.trim();
        const preferredPoints = preferredPointsText ? preferredPointsText.split('\n').filter(p => p.trim()) : [];

        const identity = {
            email: document.getElementById('profile-email').value.trim(),
            first_name: document.getElementById('profile-firstname').value.trim(),
            last_name: document.getElementById('profile-lastname').value.trim(),
            phone: document.getElementById('profile-phone').value.trim(),
            address: document.getElementById('profile-address').value.trim(),
            city: document.getElementById('profile-city').value.trim(),
            zip_code: document.getElementById('profile-zip').value.trim(),
            country: document.getElementById('profile-country').value.trim(),
            promo_code: document.getElementById('profile-promo').value.trim(),
            commentaire: document.getElementById('profile-comment').value.trim(),
            livraison: {
                type: document.getElementById('profile-delivery-type').value,
                transporteur: document.getElementById('profile-carrier').value,
                strategy: 'preferred_list',
                preferred_points: preferredPoints,
                fallback_to_first: true
            },
            site_passwords: sitePasswords
        };

        const payment = {
            card_titre: document.getElementById('profile-card-name').value.trim(),
            card_number: document.getElementById('profile-card-number').value.trim().replace(/\s/g, ''),
            card_expiry: document.getElementById('profile-card-expiry').value.trim(),
            cvv: document.getElementById('profile-card-cvv').value.trim(),
            card_holder: document.getElementById('profile-card-holder').value.trim()
        };

        try {
            let response;
            if (this.editMode && this.currentProfile) {
                response = await fetch(`/api/profile/${encodeURIComponent(this.currentProfile)}`, {
                    method: 'PUT',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({identity, payment})
                });
            } else {
                response = await fetch('/api/profiles/create', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({name, identity})
                });
            }

            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
            } else {
                this.app.showSuccess(this.editMode ? '✓ Profil mis à jour' : '✓ Profil créé');
                this.closeModal();
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la sauvegarde');
        }
    }

    closeModal() {
        document.getElementById('profile-modal').style.display = 'none';
        this.clearForm();
        this.editMode = false;
        this.currentProfile = null;
    }

    clearForm() {
        // Identité
        document.getElementById('profile-name').value = '';
        document.getElementById('profile-name').disabled = false;
        document.getElementById('profile-email').value = '';
        document.getElementById('profile-firstname').value = '';
        document.getElementById('profile-lastname').value = '';
        document.getElementById('profile-phone').value = '';
        document.getElementById('profile-address').value = '';
        document.getElementById('profile-city').value = '';
        document.getElementById('profile-zip').value = '';
        document.getElementById('profile-country').value = 'FR';
        document.getElementById('profile-promo').value = '';
        document.getElementById('profile-comment').value = '';
        
        // Livraison
        document.getElementById('profile-delivery-type').value = 'domicile';
        document.getElementById('profile-carrier').value = '';
        document.getElementById('profile-preferred-points').value = '';
        this.toggleDeliveryOptions();
        
        // Paiement
        document.getElementById('profile-card-name').value = '';
        document.getElementById('profile-card-number').value = '';
        document.getElementById('profile-card-expiry').value = '';
        document.getElementById('profile-card-cvv').value = '';
        document.getElementById('profile-card-holder').value = '';
        
        // Mots de passe
        document.getElementById('site-passwords-container').innerHTML = '';
    }

    async refreshProfiles() {
        try {
            const response = await fetch('/api/profiles');
            const data = await response.json();
            this.app.data.profiles = data.profiles || [];
            this.profiles = this.app.data.profiles;
            this.render();
        } catch (error) {
            this.app.showError('Erreur lors du rafraîchissement');
        }
    }

    /**
     * Exporter tous les profils sélectionnés ou tous si aucun sélectionné
     */
    async exportProfiles() {
        try {
            // Récupérer tous les noms de profils
            const profileNames = this.profiles.map(p => p.name);
            
            if (profileNames.length === 0) {
                this.app.showError(this.t('profiles.no_profiles'));
                return;
            }

            const response = await fetch('/api/profiles/export', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profiles: profileNames })
            });
            
            const data = await response.json();
            
            if (data.success) {
                // Créer un fichier JSON à télécharger
                const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `SwiftFox_profiles_${new Date().toISOString().split('T')[0]}.json`;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
                
                this.app.showSuccess(`✓ ${data.profiles.length} ${this.t('profiles.exported')}`);
            } else {
                this.app.showError(data.error || this.t('profiles.export_error'));
            }
        } catch (error) {
            this.app.showError(this.t('profiles.export_error'));
            console.error(error);
        }
    }

    /**
     * Importer des profils depuis un fichier JSON
     */
    async importProfiles() {
        // Créer un input file invisible
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.json';
        
        input.onchange = async (e) => {
            const file = e.target.files[0];
            if (!file) return;
            
            try {
                const text = await file.text();
                const data = JSON.parse(text);
                
                // Vérifier le format
                if (!data.profiles || !Array.isArray(data.profiles)) {
                    this.app.showError(this.t('profiles.invalid_format'));
                    return;
                }
                
                // Confirmation
                if (!confirm(`${this.t('profiles.import_confirm')} ${data.profiles.length} ${this.t('profiles.profiles_plural')}?`)) {
                    return;
                }
                
                // Envoyer au serveur
                const response = await fetch('/api/profiles/import', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ profiles: data.profiles })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    this.app.showSuccess(`✓ ${result.count} ${this.t('profiles.imported')}`);
                    if (result.errors && result.errors.length > 0) {
                        console.warn('Import warnings:', result.errors);
                    }
                    await this.refreshProfiles();
                } else {
                    this.app.showError(result.error || this.t('profiles.import_error'));
                }
            } catch (error) {
                this.app.showError(this.t('profiles.invalid_json'));
                console.error(error);
            }
        };
        
        input.click();
    }
}

// Note: profilesTab est initialisé par app.js via window.profilesTab


// Export pour le navigateur
window.ProfilesTab = ProfilesTab;
