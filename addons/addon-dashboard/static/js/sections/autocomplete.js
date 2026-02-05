/**
 * Autocomplete Settings Section - Dashboard Integration
 * Configuration de l'autocomplétion pour les formulaires
 */

export class AutocompleteSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.profiles = [];
        this.stats = {};
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadProfiles();
        await this.loadStats();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="autocomplete-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>✍️ Autocomplétion des Formulaires</h3>
                        <button class="btn-primary" id="toggle-autocomplete">
                            <i class="icon-power"></i> <span id="autocomplete-status">Désactivé</span>
                        </button>
                    </div>

                    <!-- Stats Overview -->
                    <div class="autocomplete-stats">
                        <div class="stat-card">
                            <div class="stat-label">Champs Auto-Remplis</div>
                            <div class="stat-value" id="filled-fields">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Profils Actifs</div>
                            <div class="stat-value" id="active-profiles">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Taux de Succès</div>
                            <div class="stat-value" id="success-rate">--%</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Temps Gagné</div>
                            <div class="stat-value" id="time-saved">0min</div>
                        </div>
                    </div>

                    <!-- Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration Générale</h4>
                        </div>
                        <form id="autocomplete-form" class="form-grid">
                            <div class="form-group">
                                <label>Mode de remplissage</label>
                                <select name="fill_mode">
                                    <option value="auto">Automatique</option>
                                    <option value="semi-auto">Semi-automatique</option>
                                    <option value="manual">Manuel</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Délai de frappe (ms)</label>
                                <input type="number" name="typing_delay" value="50" min="0" max="500">
                            </div>

                            <div class="form-group">
                                <label>Variation délai (ms)</label>
                                <input type="number" name="delay_variation" value="20" min="0" max="200">
                            </div>

                            <div class="form-group">
                                <label>Profil par défaut</label>
                                <select name="default_profile" id="default-profile-select">
                                    <option value="">Aucun</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_smart_detection" checked>
                                    Détection intelligente des champs
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="preserve_case" checked>
                                    Préserver la casse
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_field_validation">
                                    Validation automatique des champs
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="fill_hidden_fields">
                                    Remplir les champs cachés
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Field Mappings -->
                    <div class="mappings-panel">
                        <div class="subsection-header">
                            <h4>🗺️ Mappages de Champs</h4>
                            <button class="btn-primary" id="add-mapping-btn">➕ Ajouter</button>
                        </div>
                        <div class="mappings-list" id="mappings-list">
                            <div class="mappings-table">
                                <table>
                                    <thead>
                                        <tr>
                                            <th>Sélecteur</th>
                                            <th>Type de champ</th>
                                            <th>Valeur par défaut</th>
                                            <th>Actions</th>
                                        </tr>
                                    </thead>
                                    <tbody id="mappings-tbody">
                                        <tr>
                                            <td colspan="4" class="empty-state">Aucun mappage défini</td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>

                    <!-- Profiles Management -->
                    <div class="profiles-panel">
                        <div class="subsection-header">
                            <h4>👤 Profils d'Autocomplétion</h4>
                            <button class="btn-primary" id="add-profile-btn">➕ Nouveau Profil</button>
                        </div>
                        <div class="profiles-grid" id="profiles-grid">
                            <div class="loading">Chargement des profils...</div>
                        </div>
                    </div>

                    <!-- Field Templates -->
                    <div class="templates-panel">
                        <div class="subsection-header">
                            <h4>📝 Templates de Champs</h4>
                        </div>
                        <div class="templates-list">
                            <div class="template-item">
                                <div class="template-name">Nom Complet</div>
                                <div class="template-pattern">{{first_name}} {{last_name}}</div>
                                <div class="template-actions">
                                    <button class="btn-secondary btn-sm">✏️ Modifier</button>
                                </div>
                            </div>
                            <div class="template-item">
                                <div class="template-name">Adresse Complète</div>
                                <div class="template-pattern">{{address}}, {{postal_code}} {{city}}</div>
                                <div class="template-actions">
                                    <button class="btn-secondary btn-sm">✏️ Modifier</button>
                                </div>
                            </div>
                            <div class="template-item">
                                <div class="template-name">Email Professionnel</div>
                                <div class="template-pattern">{{first_name}}.{{last_name}}@{{company}}.com</div>
                                <div class="template-actions">
                                    <button class="btn-secondary btn-sm">✏️ Modifier</button>
                                </div>
                            </div>
                        </div>
                        <button class="btn-secondary" id="add-template-btn">➕ Ajouter Template</button>
                    </div>

                    <!-- Test Section -->
                    <div class="test-panel">
                        <div class="subsection-header">
                            <h4>🧪 Test d'Autocomplétion</h4>
                        </div>
                        <div class="test-form">
                            <form id="test-form">
                                <div class="form-row">
                                    <div class="form-group">
                                        <label>Prénom</label>
                                        <input type="text" name="first_name" data-autocomplete="first_name">
                                    </div>
                                    <div class="form-group">
                                        <label>Nom</label>
                                        <input type="text" name="last_name" data-autocomplete="last_name">
                                    </div>
                                </div>
                                <div class="form-row">
                                    <div class="form-group">
                                        <label>Email</label>
                                        <input type="email" name="email" data-autocomplete="email">
                                    </div>
                                    <div class="form-group">
                                        <label>Téléphone</label>
                                        <input type="tel" name="phone" data-autocomplete="phone">
                                    </div>
                                </div>
                                <div class="form-group">
                                    <label>Adresse</label>
                                    <input type="text" name="address" data-autocomplete="address">
                                </div>
                                <div class="test-actions">
                                    <select id="test-profile-select" class="profile-select">
                                        <option value="">Sélectionner un profil</option>
                                    </select>
                                    <button type="button" class="btn-primary" id="test-autofill">
                                        ✍️ Tester l'Autocomplétion
                                    </button>
                                    <button type="button" class="btn-secondary" id="clear-test">
                                        🗑️ Vider
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <!-- Profile Modal -->
                    <div id="profile-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4 id="profile-modal-title">Nouveau Profil</h4>
                                <button class="modal-close" id="close-profile-modal">&times;</button>
                            </div>
                            <form id="profile-form">
                                <div class="form-group">
                                    <label>Nom du profil</label>
                                    <input type="text" name="name" required placeholder="Ex: Profil Personnel">
                                </div>
                                <div class="form-group">
                                    <label>Description</label>
                                    <textarea name="description" rows="2" placeholder="Description optionnelle"></textarea>
                                </div>
                                <div class="form-group">
                                    <label>Données du profil (JSON)</label>
                                    <textarea name="data" rows="10" required placeholder='{
  "first_name": "Jean",
  "last_name": "Dupont",
  "email": "jean.dupont@example.com",
  "phone": "0612345678",
  "address": "123 Rue de la Paix",
  "postal_code": "75001",
  "city": "Paris"
}'></textarea>
                                </div>
                                <div class="form-group">
                                    <label>
                                        <input type="checkbox" name="is_default">
                                        Définir comme profil par défaut
                                    </label>
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-profile">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <!-- Mapping Modal -->
                    <div id="mapping-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Ajouter un Mappage</h4>
                                <button class="modal-close" id="close-mapping-modal">&times;</button>
                            </div>
                            <form id="mapping-form">
                                <div class="form-group">
                                    <label>Sélecteur CSS</label>
                                    <input type="text" name="selector" required placeholder="#email, input[name='email']">
                                </div>
                                <div class="form-group">
                                    <label>Type de champ</label>
                                    <select name="field_type" required>
                                        <option value="text">Texte</option>
                                        <option value="email">Email</option>
                                        <option value="phone">Téléphone</option>
                                        <option value="address">Adresse</option>
                                        <option value="postal_code">Code postal</option>
                                        <option value="city">Ville</option>
                                        <option value="country">Pays</option>
                                        <option value="date">Date</option>
                                        <option value="custom">Personnalisé</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Valeur par défaut</label>
                                    <input type="text" name="default_value" placeholder="Optionnel">
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-mapping">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Ajouter</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/autocomplete/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            this.updateAutocompleteStatus();
            this.loadMappings();
        } catch (error) {
            console.error('Erreur chargement config autocomplete:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('autocomplete-form');
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    updateAutocompleteStatus() {
        const status = document.getElementById('autocomplete-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadProfiles() {
        try {
            const response = await fetch('/api/autocomplete/profiles');
            const data = await response.json();
            this.profiles = data.profiles || [];
            this.renderProfiles();
            this.populateProfileSelects();
        } catch (error) {
            console.error('Erreur chargement profils:', error);
        }
    }

    renderProfiles() {
        const grid = document.getElementById('profiles-grid');

        if (this.profiles.length === 0) {
            grid.innerHTML = '<div class="empty-state">Aucun profil créé</div>';
            return;
        }

        grid.innerHTML = this.profiles.map(profile => `
            <div class="profile-card ${profile.is_default ? 'default' : ''}" data-profile-id="${profile.id}">
                <div class="profile-header">
                    <div class="profile-name">${profile.name}</div>
                    ${profile.is_default ? '<span class="default-badge">Par défaut</span>' : ''}
                </div>
                <div class="profile-description">${profile.description || 'Aucune description'}</div>
                <div class="profile-fields">
                    ${Object.keys(profile.data || {}).length} champs configurés
                </div>
                <div class="profile-actions">
                    <button class="btn-secondary btn-sm" data-action="edit-profile">✏️ Modifier</button>
                    <button class="btn-secondary btn-sm" data-action="duplicate-profile">📋 Dupliquer</button>
                    <button class="btn-danger btn-sm" data-action="delete-profile">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    populateProfileSelects() {
        const selects = [
            document.getElementById('default-profile-select'),
            document.getElementById('test-profile-select')
        ];

        selects.forEach(select => {
            if (!select) return;
            
            // Clear existing options (except first)
            while (select.options.length > 1) {
                select.remove(1);
            }

            this.profiles.forEach(profile => {
                const option = document.createElement('option');
                option.value = profile.id;
                option.textContent = profile.name;
                if (profile.is_default && select.id === 'default-profile-select') {
                    option.selected = true;
                }
                select.appendChild(option);
            });
        });
    }

    async loadStats() {
        try {
            const response = await fetch('/api/autocomplete/stats');
            const data = await response.json();
            this.stats = data;
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement stats:', error);
        }
    }

    updateStats() {
        document.getElementById('filled-fields').textContent = this.stats.filled_fields || 0;
        document.getElementById('active-profiles').textContent = this.stats.active_profiles || 0;
        document.getElementById('success-rate').textContent = (this.stats.success_rate || 0) + '%';
        document.getElementById('time-saved').textContent = 
            Math.round((this.stats.time_saved || 0) / 60) + 'min';
    }

    loadMappings() {
        const mappings = this.config.field_mappings || [];
        const tbody = document.getElementById('mappings-tbody');

        if (mappings.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="empty-state">Aucun mappage défini</td></tr>';
            return;
        }

        tbody.innerHTML = mappings.map((mapping, index) => `
            <tr data-mapping-index="${index}">
                <td><code>${mapping.selector}</code></td>
                <td>${mapping.field_type}</td>
                <td>${mapping.default_value || '-'}</td>
                <td>
                    <button class="btn-danger btn-sm" data-action="delete-mapping" data-index="${index}">
                        🗑️
                    </button>
                </td>
            </tr>
        `).join('');
    }

    setupEventListeners() {
        // Toggle autocomplete
        document.getElementById('toggle-autocomplete')?.addEventListener('click', () => {
            this.toggleAutocomplete();
        });

        // Save config
        document.getElementById('autocomplete-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Add profile
        document.getElementById('add-profile-btn')?.addEventListener('click', () => {
            this.showProfileModal();
        });

        // Close profile modal
        document.getElementById('close-profile-modal')?.addEventListener('click', () => {
            this.hideProfileModal();
        });

        document.getElementById('cancel-profile')?.addEventListener('click', () => {
            this.hideProfileModal();
        });

        // Profile form
        document.getElementById('profile-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveProfile();
        });

        // Add mapping
        document.getElementById('add-mapping-btn')?.addEventListener('click', () => {
            this.showMappingModal();
        });

        // Close mapping modal
        document.getElementById('close-mapping-modal')?.addEventListener('click', () => {
            this.hideMappingModal();
        });

        document.getElementById('cancel-mapping')?.addEventListener('click', () => {
            this.hideMappingModal();
        });

        // Mapping form
        document.getElementById('mapping-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveMapping();
        });

        // Test autofill
        document.getElementById('test-autofill')?.addEventListener('click', () => {
            this.testAutofill();
        });

        document.getElementById('clear-test')?.addEventListener('click', () => {
            document.getElementById('test-form').reset();
        });

        // Profile and mapping actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;

            const card = action.closest('[data-profile-id]');
            const profileId = card?.dataset.profileId;
            const mappingIndex = action.dataset.index;

            switch (action.dataset.action) {
                case 'edit-profile':
                    this.editProfile(profileId);
                    break;
                case 'duplicate-profile':
                    this.duplicateProfile(profileId);
                    break;
                case 'delete-profile':
                    this.deleteProfile(profileId);
                    break;
                case 'delete-mapping':
                    this.deleteMapping(mappingIndex);
                    break;
            }
        });
    }

    showProfileModal(profile = null) {
        const modal = document.getElementById('profile-modal');
        const form = document.getElementById('profile-form');
        const title = document.getElementById('profile-modal-title');

        form.reset();
        
        if (profile) {
            title.textContent = 'Modifier le Profil';
            form.dataset.profileId = profile.id;
            form.elements.name.value = profile.name;
            form.elements.description.value = profile.description || '';
            form.elements.data.value = JSON.stringify(profile.data, null, 2);
            form.elements.is_default.checked = profile.is_default;
        } else {
            title.textContent = 'Nouveau Profil';
            delete form.dataset.profileId;
        }

        modal.classList.remove('hidden');
    }

    hideProfileModal() {
        document.getElementById('profile-modal').classList.add('hidden');
    }

    showMappingModal() {
        document.getElementById('mapping-modal').classList.remove('hidden');
    }

    hideMappingModal() {
        document.getElementById('mapping-modal').classList.add('hidden');
        document.getElementById('mapping-form').reset();
    }

    async toggleAutocomplete() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/autocomplete/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateAutocompleteStatus();
                this.showToast(`Autocomplétion ${isActive ? 'désactivée' : 'activée'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle autocomplete:', error);
        }
    }

    async saveConfig() {
        const form = document.getElementById('autocomplete-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['enable_smart_detection', 'preserve_case', 'enable_field_validation', 'fill_hidden_fields'].forEach(key => {
            config[key] = form.elements[key].checked;
        });

        // Keep existing mappings
        config.field_mappings = this.config.field_mappings || [];

        try {
            const response = await fetch('/api/autocomplete/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.config = config;
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async saveProfile() {
        const form = document.getElementById('profile-form');
        const formData = new FormData(form);
        const profileId = form.dataset.profileId;

        const profile = {
            name: formData.get('name'),
            description: formData.get('description'),
            is_default: form.elements.is_default.checked
        };

        try {
            profile.data = JSON.parse(formData.get('data'));
        } catch (e) {
            this.showToast('Données JSON invalides', 'error');
            return;
        }

        try {
            const url = profileId ? `/api/autocomplete/profiles/${profileId}` : '/api/autocomplete/profiles';
            const method = profileId ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(profile)
            });

            if (response.ok) {
                this.hideProfileModal();
                await this.loadProfiles();
                this.showToast(profileId ? 'Profil modifié' : 'Profil créé', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde profil:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async editProfile(profileId) {
        const profile = this.profiles.find(p => p.id === profileId);
        if (profile) {
            this.showProfileModal(profile);
        }
    }

    async duplicateProfile(profileId) {
        const profile = this.profiles.find(p => p.id === profileId);
        if (profile) {
            const duplicate = { ...profile, name: profile.name + ' (copie)', is_default: false };
            delete duplicate.id;
            this.showProfileModal(duplicate);
        }
    }

    async deleteProfile(profileId) {
        if (!confirm('Supprimer ce profil ?')) return;

        try {
            const response = await fetch(`/api/autocomplete/profiles/${profileId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadProfiles();
                this.showToast('Profil supprimé', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression profil:', error);
        }
    }

    async saveMapping() {
        const form = document.getElementById('mapping-form');
        const formData = new FormData(form);
        const mapping = Object.fromEntries(formData);

        const mappings = this.config.field_mappings || [];
        mappings.push(mapping);
        this.config.field_mappings = mappings;

        try {
            const response = await fetch('/api/autocomplete/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(this.config)
            });

            if (response.ok) {
                this.hideMappingModal();
                this.loadMappings();
                this.showToast('Mappage ajouté', 'success');
            }
        } catch (error) {
            console.error('Erreur ajout mappage:', error);
        }
    }

    async deleteMapping(index) {
        const mappings = this.config.field_mappings || [];
        mappings.splice(index, 1);
        this.config.field_mappings = mappings;

        try {
            const response = await fetch('/api/autocomplete/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(this.config)
            });

            if (response.ok) {
                this.loadMappings();
                this.showToast('Mappage supprimé', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression mappage:', error);
        }
    }

    async testAutofill() {
        const profileId = document.getElementById('test-profile-select')?.value;
        if (!profileId) {
            this.showToast('Sélectionnez un profil', 'warning');
            return;
        }

        const profile = this.profiles.find(p => p.id === profileId);
        if (!profile) return;

        const form = document.getElementById('test-form');
        const fields = form.querySelectorAll('[data-autocomplete]');

        for (const field of fields) {
            const fieldType = field.dataset.autocomplete;
            const value = profile.data[fieldType];
            
            if (value) {
                await this.simulateTyping(field, value);
                await new Promise(resolve => setTimeout(resolve, 100));
            }
        }

        this.showToast('Test terminé', 'success');
    }

    async simulateTyping(field, text) {
        field.value = '';
        const delay = this.config.typing_delay || 50;
        const variation = this.config.delay_variation || 20;

        for (let i = 0; i < text.length; i++) {
            field.value += text[i];
            const randomDelay = delay + Math.random() * variation;
            await new Promise(resolve => setTimeout(resolve, randomDelay));
        }
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }
}

window.AutocompleteSection = AutocompleteSection;
