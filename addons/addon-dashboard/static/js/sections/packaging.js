/**
 * Build & Packaging Section - Dashboard Integration
 * Gestion des builds et de l'empaquetage de l'application
 */

export class PackagingSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.builds = [];
        this.currentBuild = null;
        this.refreshInterval = null;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadBuilds();
        await this.loadCurrentBuild();
        this.setupEventListeners();
        this.startBuildStatusPolling();
    }

    async render() {
        this.container.innerHTML = `
            <div class="packaging-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📦 Build & Packaging</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="start-build">
                                <i class="icon-build"></i> Nouveau Build
                            </button>
                        </div>
                    </div>

                    <!-- Build Status -->
                    <div class="build-status-panel" id="build-status-panel">
                        <div class="status-indicator" id="status-indicator">
                            <div class="status-icon">⏳</div>
                            <div class="status-content">
                                <div class="status-label">Statut Build</div>
                                <div class="status-value" id="build-status-value">Aucun build en cours</div>
                            </div>
                        </div>
                        <div class="build-progress hidden" id="build-progress">
                            <div class="progress-bar">
                                <div class="progress-fill" id="progress-fill"></div>
                            </div>
                            <div class="progress-info">
                                <span class="progress-step" id="progress-step">Étape 1/5</span>
                                <span class="progress-percent" id="progress-percent">0%</span>
                            </div>
                            <div class="progress-log" id="progress-log"></div>
                        </div>
                    </div>

                    <!-- Build Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration du Build</h4>
                        </div>
                        <form id="build-form" class="form-grid">
                            <div class="form-group">
                                <label>Type de build</label>
                                <select name="build_type">
                                    <option value="development">Développement</option>
                                    <option value="staging">Staging</option>
                                    <option value="production">Production</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Plateforme cible</label>
                                <select name="target_platform">
                                    <option value="windows">Windows</option>
                                    <option value="linux">Linux</option>
                                    <option value="macos">macOS</option>
                                    <option value="all">Toutes les plateformes</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Architecture</label>
                                <select name="architecture">
                                    <option value="x64">x64</option>
                                    <option value="x86">x86</option>
                                    <option value="arm64">ARM64</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Format de sortie</label>
                                <select name="output_format">
                                    <option value="exe">EXE (Executable)</option>
                                    <option value="msi">MSI (Windows Installer)</option>
                                    <option value="zip">ZIP Archive</option>
                                    <option value="portable">Portable</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Version</label>
                                <input type="text" name="version" placeholder="1.0.0" id="version-input">
                                <button type="button" class="btn-sm btn-secondary" id="auto-version">Auto</button>
                            </div>

                            <div class="form-group">
                                <label>Répertoire de sortie</label>
                                <input type="text" name="output_dir" value="./dist" placeholder="./dist">
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="include_addons" checked>
                                    Inclure les add-ons
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="include_configs">
                                    Inclure les configurations
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="minify" checked>
                                    Minifier le code
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="obfuscate">
                                    Obfusquer le code
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="sign_code">
                                    Signer le code
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="create_installer">
                                    Créer un installeur
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder Configuration</button>
                        </form>
                    </div>

                    <!-- Add-ons Selection -->
                    <div class="addons-panel">
                        <div class="subsection-header">
                            <h4>🧩 Add-ons à inclure</h4>
                            <button class="btn-secondary" id="select-all-addons">Tout sélectionner</button>
                        </div>
                        <div class="addons-grid" id="addons-grid">
                            <div class="loading">Chargement des add-ons...</div>
                        </div>
                    </div>

                    <!-- Build Options -->
                    <div class="options-panel">
                        <div class="subsection-header">
                            <h4>🔧 Options Avancées</h4>
                        </div>
                        <div class="options-form">
                            <div class="form-group">
                                <label>PyInstaller Arguments</label>
                                <input type="text" name="pyinstaller_args" placeholder="--onefile --windowed" id="pyinstaller-args">
                            </div>

                            <div class="form-group">
                                <label>Fichiers à exclure (un par ligne)</label>
                                <textarea name="exclude_files" rows="3" placeholder="*.log
tests/
__pycache__/" id="exclude-files"></textarea>
                            </div>

                            <div class="form-group">
                                <label>Variables d'environnement</label>
                                <textarea name="env_vars" rows="3" placeholder="KEY=value
ANOTHER_KEY=another_value" id="env-vars"></textarea>
                            </div>

                            <div class="form-group">
                                <label>Script pré-build</label>
                                <input type="text" name="pre_build_script" placeholder="./scripts/pre-build.py">
                            </div>

                            <div class="form-group">
                                <label>Script post-build</label>
                                <input type="text" name="post_build_script" placeholder="./scripts/post-build.py">
                            </div>
                        </div>
                    </div>

                    <!-- Build History -->
                    <div class="history-panel">
                        <div class="subsection-header">
                            <h4>📜 Historique des Builds</h4>
                            <button class="btn-secondary" id="refresh-builds">🔄</button>
                        </div>
                        <div class="builds-list" id="builds-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Artifacts -->
                    <div class="artifacts-panel">
                        <div class="subsection-header">
                            <h4>📂 Artefacts Disponibles</h4>
                            <button class="btn-secondary" id="refresh-artifacts">🔄</button>
                        </div>
                        <div class="artifacts-list" id="artifacts-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Build Profiles -->
                    <div class="profiles-panel">
                        <div class="subsection-header">
                            <h4>📋 Profils de Build</h4>
                            <button class="btn-primary" id="save-profile-btn">💾 Sauvegarder Profil</button>
                        </div>
                        <div class="profiles-list" id="profiles-list">
                            <div class="empty-state">Aucun profil sauvegardé</div>
                        </div>
                    </div>

                    <!-- Profile Modal -->
                    <div id="profile-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Sauvegarder le Profil</h4>
                                <button class="modal-close" id="close-profile-modal">&times;</button>
                            </div>
                            <form id="profile-form">
                                <div class="form-group">
                                    <label>Nom du profil</label>
                                    <input type="text" name="profile_name" required placeholder="Ex: Production Windows">
                                </div>
                                <div class="form-group">
                                    <label>Description</label>
                                    <textarea name="profile_description" rows="2" placeholder="Description optionnelle"></textarea>
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-profile">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Sauvegarder</button>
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
            const response = await fetch('/api/packaging/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
        } catch (error) {
            console.error('Erreur chargement config packaging:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('build-form');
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

        // Populate advanced options
        if (this.config.pyinstaller_args) {
            document.getElementById('pyinstaller-args').value = this.config.pyinstaller_args;
        }
        if (this.config.exclude_files) {
            document.getElementById('exclude-files').value = this.config.exclude_files.join('\n');
        }
        if (this.config.env_vars) {
            document.getElementById('env-vars').value = Object.entries(this.config.env_vars)
                .map(([k, v]) => `${k}=${v}`).join('\n');
        }
    }

    async loadBuilds() {
        try {
            const response = await fetch('/api/packaging/builds');
            const data = await response.json();
            this.builds = data.builds || [];
            this.renderBuilds();
        } catch (error) {
            console.error('Erreur chargement builds:', error);
        }
    }

    renderBuilds() {
        const list = document.getElementById('builds-list');

        if (this.builds.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun build dans l\'historique</div>';
            return;
        }

        list.innerHTML = this.builds.map(build => `
            <div class="build-item ${build.status}" data-build-id="${build.id}">
                <div class="build-icon">${this.getBuildIcon(build.status)}</div>
                <div class="build-content">
                    <div class="build-header">
                        <span class="build-version">v${build.version}</span>
                        <span class="build-type">${build.type}</span>
                        <span class="build-platform">${build.platform}</span>
                    </div>
                    <div class="build-meta">
                        <span class="build-date">${new Date(build.date).toLocaleString('fr-FR')}</span>
                        <span class="build-duration">Durée: ${this.formatDuration(build.duration)}</span>
                    </div>
                </div>
                <div class="build-status">
                    <span class="status-badge ${build.status}">
                        ${this.getStatusLabel(build.status)}
                    </span>
                </div>
                <div class="build-actions">
                    ${build.status === 'success' ? `
                        <button class="btn-secondary btn-sm" data-action="download" data-artifact="${build.artifact}">
                            📥 Télécharger
                        </button>
                    ` : ''}
                    <button class="btn-secondary btn-sm" data-action="view-log">📋 Log</button>
                    <button class="btn-danger btn-sm" data-action="delete-build">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    getBuildIcon(status) {
        const icons = {
            'pending': '⏳',
            'running': '🔄',
            'success': '✅',
            'failed': '❌',
            'cancelled': '⏹️'
        };
        return icons[status] || '📦';
    }

    getStatusLabel(status) {
        const labels = {
            'pending': 'En attente',
            'running': 'En cours',
            'success': 'Réussi',
            'failed': 'Échec',
            'cancelled': 'Annulé'
        };
        return labels[status] || status;
    }

    formatDuration(seconds) {
        if (!seconds) return 'N/A';
        if (seconds < 60) return seconds + 's';
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}m ${secs}s`;
    }

    async loadCurrentBuild() {
        try {
            const response = await fetch('/api/packaging/current');
            const data = await response.json();
            this.currentBuild = data.build;
            this.updateBuildStatus();
        } catch (error) {
            console.error('Erreur chargement build courant:', error);
        }
    }

    updateBuildStatus() {
        const panel = document.getElementById('build-progress');
        const indicator = document.getElementById('status-indicator');
        const statusValue = document.getElementById('build-status-value');

        if (!this.currentBuild || this.currentBuild.status === 'completed') {
            panel.classList.add('hidden');
            statusValue.textContent = 'Aucun build en cours';
            indicator.querySelector('.status-icon').textContent = '⏳';
            return;
        }

        panel.classList.remove('hidden');
        
        const progress = this.currentBuild.progress || 0;
        const step = this.currentBuild.step || 1;
        const totalSteps = this.currentBuild.totalSteps || 5;

        statusValue.textContent = this.currentBuild.message || 'Build en cours...';
        indicator.querySelector('.status-icon').textContent = '🔄';

        document.getElementById('progress-fill').style.width = progress + '%';
        document.getElementById('progress-step').textContent = `Étape ${step}/${totalSteps}`;
        document.getElementById('progress-percent').textContent = progress + '%';

        if (this.currentBuild.log) {
            document.getElementById('progress-log').innerHTML = this.currentBuild.log
                .slice(-5)
                .map(line => `<div class="log-line">${line}</div>`)
                .join('');
        }
    }

    async loadAddons() {
        try {
            const response = await fetch('/api/addons');
            const data = await response.json();
            this.renderAddons(data.addons || []);
        } catch (error) {
            console.error('Erreur chargement addons:', error);
        }
    }

    renderAddons(addons) {
        const grid = document.getElementById('addons-grid');

        if (addons.length === 0) {
            grid.innerHTML = '<div class="empty-state">Aucun add-on disponible</div>';
            return;
        }

        grid.innerHTML = addons.map(addon => `
            <div class="addon-card" data-addon-id="${addon.id}">
                <label class="addon-checkbox">
                    <input type="checkbox" name="addon_${addon.id}" checked>
                    <span class="addon-icon">${addon.icon || '🧩'}</span>
                    <span class="addon-name">${addon.name}</span>
                </label>
                <div class="addon-size">${this.formatSize(addon.size)}</div>
            </div>
        `).join('');
    }

    formatSize(bytes) {
        if (!bytes) return 'N/A';
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1024 / 1024).toFixed(1) + ' MB';
    }

    async loadArtifacts() {
        try {
            const response = await fetch('/api/packaging/artifacts');
            const data = await response.json();
            this.renderArtifacts(data.artifacts || []);
        } catch (error) {
            console.error('Erreur chargement artifacts:', error);
        }
    }

    renderArtifacts(artifacts) {
        const list = document.getElementById('artifacts-list');

        if (artifacts.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun artefact disponible</div>';
            return;
        }

        list.innerHTML = artifacts.map(artifact => `
            <div class="artifact-item" data-artifact-id="${artifact.id}">
                <div class="artifact-icon">📦</div>
                <div class="artifact-content">
                    <div class="artifact-name">${artifact.name}</div>
                    <div class="artifact-meta">
                        <span class="artifact-size">${this.formatSize(artifact.size)}</span>
                        <span class="artifact-date">${new Date(artifact.date).toLocaleDateString('fr-FR')}</span>
                    </div>
                </div>
                <div class="artifact-actions">
                    <button class="btn-primary btn-sm" data-action="download-artifact" data-artifact="${artifact.path}">
                        📥 Télécharger
                    </button>
                    <button class="btn-danger btn-sm" data-action="delete-artifact">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    async loadProfiles() {
        try {
            const response = await fetch('/api/packaging/profiles');
            const data = await response.json();
            this.renderProfiles(data.profiles || []);
        } catch (error) {
            console.error('Erreur chargement profiles:', error);
        }
    }

    renderProfiles(profiles) {
        const list = document.getElementById('profiles-list');

        if (profiles.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun profil sauvegardé</div>';
            return;
        }

        list.innerHTML = profiles.map(profile => `
            <div class="profile-item" data-profile-id="${profile.id}">
                <div class="profile-info">
                    <div class="profile-name">${profile.name}</div>
                    <div class="profile-description">${profile.description || ''}</div>
                </div>
                <div class="profile-actions">
                    <button class="btn-primary btn-sm" data-action="load-profile">📋 Charger</button>
                    <button class="btn-danger btn-sm" data-action="delete-profile">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Start build
        document.getElementById('start-build')?.addEventListener('click', () => {
            this.startBuild();
        });

        // Save config
        document.getElementById('build-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Auto version
        document.getElementById('auto-version')?.addEventListener('click', () => {
            this.autoVersion();
        });

        // Select all addons
        document.getElementById('select-all-addons')?.addEventListener('click', () => {
            this.toggleAllAddons();
        });

        // Refresh buttons
        document.getElementById('refresh-builds')?.addEventListener('click', () => {
            this.loadBuilds();
        });

        document.getElementById('refresh-artifacts')?.addEventListener('click', () => {
            this.loadArtifacts();
        });

        // Save profile
        document.getElementById('save-profile-btn')?.addEventListener('click', () => {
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

        // Container actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;

            const buildItem = action.closest('[data-build-id]');
            const artifactItem = action.closest('[data-artifact-id]');
            const profileItem = action.closest('[data-profile-id]');

            switch (action.dataset.action) {
                case 'download':
                    this.downloadArtifact(action.dataset.artifact);
                    break;
                case 'download-artifact':
                    this.downloadArtifact(action.dataset.artifact);
                    break;
                case 'view-log':
                    this.viewBuildLog(buildItem?.dataset.buildId);
                    break;
                case 'delete-build':
                    this.deleteBuild(buildItem?.dataset.buildId);
                    break;
                case 'delete-artifact':
                    this.deleteArtifact(artifactItem?.dataset.artifactId);
                    break;
                case 'load-profile':
                    this.loadProfile(profileItem?.dataset.profileId);
                    break;
                case 'delete-profile':
                    this.deleteProfile(profileItem?.dataset.profileId);
                    break;
            }
        });

        // Initial loads
        this.loadAddons();
        this.loadArtifacts();
        this.loadProfiles();
    }

    async startBuild() {
        const form = document.getElementById('build-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['include_addons', 'include_configs', 'minify', 'obfuscate', 'sign_code', 'create_installer'].forEach(key => {
            config[key] = form.elements[key].checked;
        });

        // Get selected addons
        const selectedAddons = [];
        this.container.querySelectorAll('[name^="addon_"]:checked').forEach(cb => {
            selectedAddons.push(cb.name.replace('addon_', ''));
        });
        config.addons = selectedAddons;

        // Advanced options
        config.pyinstaller_args = document.getElementById('pyinstaller-args').value;
        config.exclude_files = document.getElementById('exclude-files').value.split('\n').filter(f => f.trim());
        
        const envVars = {};
        document.getElementById('env-vars').value.split('\n').forEach(line => {
            const [key, value] = line.split('=');
            if (key && value) envVars[key.trim()] = value.trim();
        });
        config.env_vars = envVars;

        try {
            const response = await fetch('/api/packaging/build', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.showToast('Build démarré', 'success');
                await this.loadCurrentBuild();
            } else {
                this.showToast('Erreur démarrage build', 'error');
            }
        } catch (error) {
            console.error('Erreur démarrage build:', error);
            this.showToast('Erreur démarrage build', 'error');
        }
    }

    async saveConfig() {
        const form = document.getElementById('build-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        try {
            const response = await fetch('/api/packaging/config', {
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

    async autoVersion() {
        try {
            const response = await fetch('/api/packaging/version');
            const data = await response.json();
            document.getElementById('version-input').value = data.next_version || '1.0.0';
        } catch (error) {
            console.error('Erreur auto version:', error);
        }
    }

    toggleAllAddons() {
        const checkboxes = this.container.querySelectorAll('[name^="addon_"]');
        const allChecked = Array.from(checkboxes).every(cb => cb.checked);
        checkboxes.forEach(cb => cb.checked = !allChecked);
    }

    async downloadArtifact(path) {
        try {
            const response = await fetch(`/api/packaging/download?path=${encodeURIComponent(path)}`);
            const blob = await response.blob();
            
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = path.split('/').pop();
            a.click();
            window.URL.revokeObjectURL(url);
        } catch (error) {
            console.error('Erreur téléchargement:', error);
            this.showToast('Erreur téléchargement', 'error');
        }
    }

    async viewBuildLog(buildId) {
        try {
            const response = await fetch(`/api/packaging/builds/${buildId}/log`);
            const data = await response.json();
            
            // Show log in a modal or panel
            alert('Log du build:\n\n' + (data.log || []).join('\n'));
        } catch (error) {
            console.error('Erreur chargement log:', error);
        }
    }

    async deleteBuild(buildId) {
        if (!confirm('Supprimer ce build ?')) return;

        try {
            const response = await fetch(`/api/packaging/builds/${buildId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadBuilds();
                this.showToast('Build supprimé', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression build:', error);
        }
    }

    async deleteArtifact(artifactId) {
        if (!confirm('Supprimer cet artefact ?')) return;

        try {
            const response = await fetch(`/api/packaging/artifacts/${artifactId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadArtifacts();
                this.showToast('Artefact supprimé', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression artefact:', error);
        }
    }

    showProfileModal() {
        document.getElementById('profile-modal').classList.remove('hidden');
    }

    hideProfileModal() {
        document.getElementById('profile-modal').classList.add('hidden');
        document.getElementById('profile-form').reset();
    }

    async saveProfile() {
        const form = document.getElementById('profile-form');
        const buildForm = document.getElementById('build-form');
        
        const profile = {
            name: form.elements.profile_name.value,
            description: form.elements.profile_description.value,
            config: Object.fromEntries(new FormData(buildForm))
        };

        try {
            const response = await fetch('/api/packaging/profiles', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(profile)
            });

            if (response.ok) {
                this.hideProfileModal();
                await this.loadProfiles();
                this.showToast('Profil sauvegardé', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde profil:', error);
        }
    }

    async loadProfile(profileId) {
        try {
            const response = await fetch(`/api/packaging/profiles/${profileId}`);
            const data = await response.json();
            
            if (data.config) {
                this.config = data.config;
                this.populateForm();
                this.showToast('Profil chargé', 'success');
            }
        } catch (error) {
            console.error('Erreur chargement profil:', error);
        }
    }

    async deleteProfile(profileId) {
        if (!confirm('Supprimer ce profil ?')) return;

        try {
            const response = await fetch(`/api/packaging/profiles/${profileId}`, {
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

    startBuildStatusPolling() {
        this.refreshInterval = setInterval(() => {
            if (this.currentBuild && ['pending', 'running'].includes(this.currentBuild.status)) {
                this.loadCurrentBuild();
            }
        }, 2000);
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

window.PackagingSection = PackagingSection;
