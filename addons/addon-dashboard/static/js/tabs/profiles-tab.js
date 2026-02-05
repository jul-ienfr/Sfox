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
        
        // État des filtres
        this.viewState = {
            filter: 'all', // all, real, test
            viewMode: 'grid', // grid, list
            search: ''
        };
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
    render() {
        const container = document.querySelector('#tab-profiles .tab-body');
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
                    <select id="profile-filter" class="toolbar-select" onchange="profilesTab.setFilter(this.value)">
                        <option value="all" ${state.filter === 'all' ? 'selected' : ''}>📦 ${this.t('profiles.all')} (${this.profiles.length})</option>
                        <option value="real" ${state.filter === 'real' ? 'selected' : ''}>✅ ${this.t('profiles.real')} (${realCount})</option>
                        <option value="test" ${state.filter === 'test' ? 'selected' : ''}>🧪 ${this.t('profiles.test')} (${testCount})</option>
                    </select>

                    <!-- Recherche -->
                    <div class="search-box">
                        <input type="text" id="profile-search" placeholder="🔍 ${this.t('profiles.search')}" 
                               value="${state.search}"
                               onkeyup="profilesTab.search(this.value)">
                    </div>
                </div>

                <div class="toolbar-right">
                    <!-- Actions -->
                    <button class="btn btn-primary btn-small" onclick="profilesTab.showCreateModal()">
                        ➕ ${this.t('profiles.new')}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="profilesTab.refreshProfiles()">
                        🔄
                    </button>
                    
                    <!-- Vue toggle -->
                    <div class="view-toggle">
                        <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                onclick="profilesTab.setViewMode('grid')" title="${this.t('profiles.grid_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="profilesTab.setViewMode('list')" title="${this.t('profiles.list_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="2" width="14" height="3" rx="1"/>
                                <rect x="1" y="7" width="14" height="3" rx="1"/>
                                <rect x="1" y="12" width="14" height="3" rx="1"/>
                            </svg>
                        </button>
                    </div>
                </div>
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
     * Vérifier si le profil a une identity complète
     */
    hasIdentity(profile) {
        if (!profile.identity) return false;
        const id = profile.identity;
        // Au moins email ou prénom+nom
        return (id.email && id.email.trim()) || 
               ((id.first_name && id.first_name.trim()) && (id.last_name && id.last_name.trim()));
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
                    <button class="btn btn-primary mt-2" onclick="profilesTab.showCreateModal()">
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

        if (state.viewMode === 'list') {
            return `
                <div class="profile-list-item ${isReal ? 'real' : 'test'}" data-profile="${profile.name}">
                    <div class="profile-list-avatar ${isReal ? 'real' : 'test'}">${initials}</div>
                    <div class="profile-list-name">${profile.name}</div>
                    <div class="profile-list-email">${email || '—'}</div>
                    <div class="profile-list-fullname">${fullName || '—'}</div>
                    <div class="profile-list-status">
                        ${hasId ? '<span class="badge badge-success">✓</span>' : '<span class="badge badge-warning">⚠</span>'}
                    </div>
                    <div class="profile-list-actions">
                        <button class="btn-icon" onclick="profilesTab.viewProfile('${profile.name}')" title="Voir">👁️</button>
                        <button class="btn-icon" onclick="profilesTab.editProfile('${profile.name}')" title="Éditer">✏️</button>
                        <button class="btn-icon" onclick="profilesTab.duplicateProfile('${profile.name}')" title="Dupliquer">📋</button>
                        <button class="btn-icon btn-danger" onclick="profilesTab.deleteProfile('${profile.name}')" title="Supprimer">🗑️</button>
                    </div>
                </div>
            `;
        }

        // Vue grille
        return `
            <div class="profile-card ${isReal ? 'real' : 'test'}" data-profile="${profile.name}">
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
                </div>
                <div class="profile-card-footer">
                    <button class="btn btn-small btn-secondary" onclick="profilesTab.viewProfile('${profile.name}')">👁️</button>
                    <button class="btn btn-small btn-primary" onclick="profilesTab.editProfile('${profile.name}')">✏️</button>
                    <button class="btn btn-small btn-secondary" onclick="profilesTab.duplicateProfile('${profile.name}')">📋</button>
                    <button class="btn btn-small btn-danger" onclick="profilesTab.deleteProfile('${profile.name}')">🗑️</button>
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
     * Rendre le modal
     */
    renderModal() {
        return `
            <div id="profile-modal" class="modal" style="display: none;">
                <div class="modal-backdrop" onclick="profilesTab.closeModal()"></div>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3 id="modal-title">${this.t('profiles.new')}</h3>
                        <button class="btn-icon" onclick="profilesTab.closeModal()">✕</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label for="profile-name">${this.t('profiles.name')} *</label>
                            <input type="text" id="profile-name" class="form-input" placeholder="Ex: Mon_Profil_Principal">
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label for="profile-firstname">${this.t('profiles.firstname')}</label>
                                <input type="text" id="profile-firstname" class="form-input">
                            </div>
                            <div class="form-group">
                                <label for="profile-lastname">${this.t('profiles.lastname')}</label>
                                <input type="text" id="profile-lastname" class="form-input">
                            </div>
                        </div>
                        <div class="form-group">
                            <label for="profile-email">${this.t('profiles.email')}</label>
                            <input type="email" id="profile-email" class="form-input" placeholder="email@example.com">
                        </div>
                        <div class="form-group">
                            <label for="profile-phone">${this.t('profiles.phone')}</label>
                            <input type="tel" id="profile-phone" class="form-input" placeholder="+33 6 12 34 56 78">
                        </div>
                        <div class="form-group">
                            <label for="profile-address">${this.t('profiles.address')}</label>
                            <input type="text" id="profile-address" class="form-input">
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label for="profile-city">${this.t('profiles.city')}</label>
                                <input type="text" id="profile-city" class="form-input">
                            </div>
                            <div class="form-group">
                                <label for="profile-zip">${this.t('profiles.zip')}</label>
                                <input type="text" id="profile-zip" class="form-input">
                            </div>
                        </div>
                        <div class="form-group">
                            <label for="profile-country">${this.t('profiles.country')}</label>
                            <input type="text" id="profile-country" class="form-input" value="France">
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="profilesTab.closeModal()">${this.t('profiles.cancel')}</button>
                        <button class="btn btn-primary" onclick="profilesTab.saveProfile()">💾 ${this.t('profiles.save')}</button>
                    </div>
                </div>
            </div>
        `;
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

            // Afficher dans une alerte formatée
            const identity = data.identity || {};
            const info = [
                `📁 Profil: ${data.name}`,
                '',
                '👤 Identité:',
                `   Prénom: ${identity.first_name || '—'}`,
                `   Nom: ${identity.last_name || '—'}`,
                `   Email: ${identity.email || '—'}`,
                `   Téléphone: ${identity.phone || '—'}`,
                `   Adresse: ${identity.address || '—'}`,
                `   Ville: ${identity.city || '—'} ${identity.zip || ''}`,
                `   Pays: ${identity.country || '—'}`,
                '',
                `🔑 Fingerprint: ${data.fingerprint ? '✓ Configuré' : '✗ Non configuré'}`
            ].join('\n');
            
            alert(info);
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
            document.getElementById('modal-title').textContent = `✏️ ${profileName}`;
            
            const identity = data.identity || {};
            document.getElementById('profile-name').value = data.name;
            document.getElementById('profile-name').disabled = true;
            document.getElementById('profile-email').value = identity.email || '';
            document.getElementById('profile-firstname').value = identity.first_name || '';
            document.getElementById('profile-lastname').value = identity.last_name || '';
            document.getElementById('profile-phone').value = identity.phone || '';
            document.getElementById('profile-address').value = identity.address || '';
            document.getElementById('profile-city').value = identity.city || '';
            document.getElementById('profile-zip').value = identity.zip || '';
            document.getElementById('profile-country').value = identity.country || 'France';
            
            document.getElementById('profile-modal').style.display = 'flex';
        } catch (error) {
            this.app.showError('Erreur lors du chargement');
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

        const identity = {
            email: document.getElementById('profile-email').value.trim(),
            first_name: document.getElementById('profile-firstname').value.trim(),
            last_name: document.getElementById('profile-lastname').value.trim(),
            phone: document.getElementById('profile-phone').value.trim(),
            address: document.getElementById('profile-address').value.trim(),
            city: document.getElementById('profile-city').value.trim(),
            zip: document.getElementById('profile-zip').value.trim(),
            country: document.getElementById('profile-country').value.trim()
        };

        try {
            let response;
            if (this.editMode && this.currentProfile) {
                response = await fetch(`/api/profile/${encodeURIComponent(this.currentProfile)}`, {
                    method: 'PUT',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({identity})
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
        document.getElementById('profile-name').value = '';
        document.getElementById('profile-name').disabled = false;
        document.getElementById('profile-email').value = '';
        document.getElementById('profile-firstname').value = '';
        document.getElementById('profile-lastname').value = '';
        document.getElementById('profile-phone').value = '';
        document.getElementById('profile-address').value = '';
        document.getElementById('profile-city').value = '';
        document.getElementById('profile-zip').value = '';
        document.getElementById('profile-country').value = 'France';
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
}

// Instance globale
let profilesTab = null;
