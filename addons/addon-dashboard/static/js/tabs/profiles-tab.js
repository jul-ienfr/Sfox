/* ========================================
   PROFILES TAB - Gestion des profils
   ======================================== */

class ProfilesTab {
    constructor(app) {
        this.app = app;
        this.profiles = [];
        this.currentProfile = null;
        this.editMode = false;
    }

    /**
     * Rendre l'onglet Profils
     */
    render() {
        const container = document.querySelector('#tab-profiles .tab-body');
        if (!container) return;

        this.profiles = this.app.data.profiles || [];

        container.innerHTML = `
            <div class="profiles-container">
                <!-- Actions bar -->
                <div class="actions-bar">
                    <button class="btn btn-primary" onclick="profilesTab.showCreateModal()">
                        ➕ Nouveau Profil
                    </button>
                    <button class="btn btn-secondary" onclick="profilesTab.refreshProfiles()">
                        🔄 Rafraîchir
                    </button>
                    <div class="search-box">
                        <input type="text" id="profile-search" placeholder="🔍 Rechercher un profil..." 
                               onkeyup="profilesTab.filterProfiles(this.value)">
                    </div>
                </div>

                <!-- Profiles list -->
                <div class="profiles-grid" id="profiles-list">
                    ${this.renderProfilesList()}
                </div>
            </div>

            <!-- Modal pour créer/éditer profil -->
            <div id="profile-modal" class="modal" style="display: none;">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3 id="modal-title">Nouveau Profil</h3>
                        <button class="btn-close" onclick="profilesTab.closeModal()">✖</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label for="profile-name">Nom du profil *</label>
                            <input type="text" id="profile-name" class="form-input" 
                                   placeholder="Ex: profil-principal" required>
                        </div>
                        <div class="form-group">
                            <label for="profile-email">Email</label>
                            <input type="email" id="profile-email" class="form-input" 
                                   placeholder="email@example.com">
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label for="profile-firstname">Prénom</label>
                                <input type="text" id="profile-firstname" class="form-input">
                            </div>
                            <div class="form-group">
                                <label for="profile-lastname">Nom</label>
                                <input type="text" id="profile-lastname" class="form-input">
                            </div>
                        </div>
                        <div class="form-group">
                            <label for="profile-phone">Téléphone</label>
                            <input type="tel" id="profile-phone" class="form-input" 
                                   placeholder="+33 6 12 34 56 78">
                        </div>
                        <div class="form-group">
                            <label for="profile-address">Adresse</label>
                            <input type="text" id="profile-address" class="form-input">
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label for="profile-city">Ville</label>
                                <input type="text" id="profile-city" class="form-input">
                            </div>
                            <div class="form-group">
                                <label for="profile-zip">Code postal</label>
                                <input type="text" id="profile-zip" class="form-input">
                            </div>
                        </div>
                        <div class="form-group">
                            <label for="profile-country">Pays</label>
                            <input type="text" id="profile-country" class="form-input" value="France">
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="profilesTab.closeModal()">
                            Annuler
                        </button>
                        <button class="btn btn-primary" onclick="profilesTab.saveProfile()">
                            💾 Enregistrer
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Rendre la liste des profils
     */
    renderProfilesList() {
        if (this.profiles.length === 0) {
            return `
                <div class="empty-state">
                    <div class="empty-icon">👤</div>
                    <h3>Aucun profil</h3>
                    <p>Créez votre premier profil pour commencer</p>
                    <button class="btn btn-primary mt-2" onclick="profilesTab.showCreateModal()">
                        ➕ Créer un profil
                    </button>
                </div>
            `;
        }

        return this.profiles.map(profile => `
            <div class="profile-card" data-profile="${profile.name}">
                <div class="profile-card-header">
                    <div class="profile-avatar">${this.getInitials(profile)}</div>
                    <div class="profile-info">
                        <h4>${profile.name}</h4>
                        <p class="text-muted">${profile.email || 'Pas d\'email'}</p>
                    </div>
                </div>
                <div class="profile-card-body">
                    ${profile.identity ? `
                        <div class="profile-details">
                            <p><strong>Nom:</strong> ${profile.first_name || ''} ${profile.last_name || ''}</p>
                            <p><strong>Email:</strong> ${profile.email || 'N/A'}</p>
                        </div>
                    ` : '<p class="text-muted">Identity non configurée</p>'}
                </div>
                <div class="profile-card-actions">
                    <button class="btn btn-small btn-secondary" 
                            onclick="profilesTab.viewProfile('${profile.name}')">
                        👁️ Voir
                    </button>
                    <button class="btn btn-small btn-secondary" 
                            onclick="profilesTab.editProfile('${profile.name}')">
                        ✏️ Éditer
                    </button>
                    <button class="btn btn-small btn-secondary" 
                            onclick="profilesTab.duplicateProfile('${profile.name}')">
                        📋 Dupliquer
                    </button>
                    <button class="btn btn-small btn-danger" 
                            onclick="profilesTab.deleteProfile('${profile.name}')">
                        🗑️ Supprimer
                    </button>
                </div>
            </div>
        `).join('');
    }

    /**
     * Obtenir les initiales d'un profil
     */
    getInitials(profile) {
        if (profile.first_name && profile.last_name) {
            return (profile.first_name[0] + profile.last_name[0]).toUpperCase();
        } else if (profile.name) {
            return profile.name.substring(0, 2).toUpperCase();
        }
        return '👤';
    }

    /**
     * Afficher le modal de création
     */
    showCreateModal() {
        this.editMode = false;
        this.currentProfile = null;
        document.getElementById('modal-title').textContent = 'Nouveau Profil';
        this.clearForm();
        document.getElementById('profile-modal').style.display = 'flex';
    }

    /**
     * Voir les détails d'un profil
     */
    async viewProfile(profileName) {
        try {
            const response = await fetch(`/api/profile/${encodeURIComponent(profileName)}`);
            const data = await response.json();
            
            if (data.error) {
                this.app.showError(data.error);
                return;
            }

            // Afficher dans un modal ou alert
            alert(`Profil: ${data.name}\n\nIdentity:\n${JSON.stringify(data.identity, null, 2)}\n\nFingerprint:\n${JSON.stringify(data.fingerprint, null, 2)}`);
        } catch (error) {
            this.app.showError('Erreur lors du chargement du profil');
        }
    }

    /**
     * Éditer un profil
     */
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
            document.getElementById('modal-title').textContent = `Éditer: ${profileName}`;
            
            // Remplir le formulaire
            const identity = data.identity || {};
            document.getElementById('profile-name').value = data.name;
            document.getElementById('profile-name').disabled = true; // Ne pas modifier le nom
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
            this.app.showError('Erreur lors du chargement du profil');
        }
    }

    /**
     * Dupliquer un profil
     */
    async duplicateProfile(profileName) {
        const newName = prompt(`Nouveau nom pour la copie de "${profileName}":`, `${profileName}-copie`);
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
                this.app.showSuccess(`Profil dupliqué: ${newName}`);
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la duplication');
        }
    }

    /**
     * Supprimer un profil
     */
    async deleteProfile(profileName) {
        if (!confirm(`Êtes-vous sûr de vouloir supprimer le profil "${profileName}" ?\n\nCette action est irréversible.`)) {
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
                this.app.showSuccess(`Profil supprimé: ${profileName}`);
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la suppression');
        }
    }

    /**
     * Sauvegarder un profil (créer ou éditer)
     */
    async saveProfile() {
        const name = document.getElementById('profile-name').value.trim();
        if (!name) {
            alert('Le nom du profil est requis');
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
                // Éditer
                response = await fetch(`/api/profile/${encodeURIComponent(this.currentProfile)}`, {
                    method: 'PUT',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({identity})
                });
            } else {
                // Créer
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
                this.app.showSuccess(this.editMode ? 'Profil mis à jour' : 'Profil créé');
                this.closeModal();
                await this.refreshProfiles();
            }
        } catch (error) {
            this.app.showError('Erreur lors de la sauvegarde');
        }
    }

    /**
     * Fermer le modal
     */
    closeModal() {
        document.getElementById('profile-modal').style.display = 'none';
        this.clearForm();
        this.editMode = false;
        this.currentProfile = null;
    }

    /**
     * Vider le formulaire
     */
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

    /**
     * Filtrer les profils par recherche
     */
    filterProfiles(query) {
        query = query.toLowerCase();
        const cards = document.querySelectorAll('.profile-card');
        
        cards.forEach(card => {
            const name = card.getAttribute('data-profile').toLowerCase();
            const text = card.textContent.toLowerCase();
            
            if (name.includes(query) || text.includes(query)) {
                card.style.display = 'block';
            } else {
                card.style.display = 'none';
            }
        });
    }

    /**
     * Rafraîchir la liste des profils
     */
    async refreshProfiles() {
        try {
            const response = await fetch('/api/profiles');
            const data = await response.json();
            this.app.data.profiles = data.profiles || [];
            this.render();
            this.app.showSuccess('Profils rafraîchis');
        } catch (error) {
            this.app.showError('Erreur lors du rafraîchissement');
        }
    }
}

// Instance globale
let profilesTab = null;
