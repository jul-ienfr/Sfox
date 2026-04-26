/**
 * Build & Packaging Section - Dashboard Integration
 * Gestion des builds et de l'empaquetage de l'application
 * 
 * @extends SectionBase
 */

class PackagingSection extends SectionBase {
    constructor(container) {
        super(container, 'packaging', {
            autoRefresh: false
        });
        this.config = {};
        this.builds = [];
        this.currentBuild = null;
        this.buildPollingInterval = null;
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
            const data = await this.apiGet('/api/packaging/config');
            this.config = data.config || {};
            this.populateForm();
        } catch (error) {
            console.error('Erreur chargement config packaging:', error);
        }
    }

    populateForm() {
        const form = this.$('#build-form');
        if (!form) return;
        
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
        const pyinstallerArgs = this.$('#pyinstaller-args');
        const excludeFiles = this.$('#exclude-files');
        const envVars = this.$('#env-vars');
        
        if (pyinstallerArgs && this.config.pyinstaller_args) {
            pyinstallerArgs.value = this.config.pyinstaller_args;
        }
        if (excludeFiles && this.config.exclude_files) {
            excludeFiles.value = this.config.exclude_files.join('\n');
        }
        if (envVars && this.config.env_vars) {
            envVars.value = Object.entries(this.config.env_vars)
                .map(([k, v]) => `${k}=${v}`).join('\n');
        }
    }

    async loadBuilds() {
        try {
            const data = await this.apiGet('/api/packaging/builds');
            this.builds = data.builds || [];
            this.renderBuilds();
        } catch (error) {
            console.error('Erreur chargement builds:', error);
        }
    }

    renderBuilds() {
        const list = this.$('#builds-list');
        if (!list) return;

        if (this.builds.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun build dans l\'historique</div>';
            return;
        }

        list.innerHTML = this.builds.map(build => `
            <div class="build-item ${build.status}" data-build-id="${this.escapeHtml(build.id)}">
                <div class="build-icon">${this.getBuildIcon(build.status)}</div>
                <div class="build-content">
                    <div class="build-header">
                        <span class="build-version">v${this.escapeHtml(build.version)}</span>
                        <span class="build-type">${this.escapeHtml(build.type)}</span>
                        <span class="build-platform">${this.escapeHtml(build.platform)}</span>
                    </div>
                    <div class="build-meta">
                        <span class="build-date">${this.formatDate(build.date)}</span>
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
                        <button class="btn-secondary btn-sm" data-action="download" data-artifact="${this.escapeHtml(build.artifact || '')}">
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
            const data = await this.apiGet('/api/packaging/current');
            this.currentBuild = data.build;
            this.updateBuildStatus();
        } catch (error) {
            console.error('Erreur chargement build courant:', error);
        }
    }

    updateBuildStatus() {
        const panel = this.$('#build-progress');
        const indicator = this.$('#status-indicator');
        const statusValue = this.$('#build-status-value');

        if (!this.currentBuild || this.currentBuild.status === 'completed') {
            if (panel) panel.classList.add('hidden');
            if (statusValue) statusValue.textContent = 'Aucun build en cours';
            if (indicator) {
                const icon = indicator.querySelector('.status-icon');
                if (icon) icon.textContent = '⏳';
            }
            return;
        }

        if (panel) panel.classList.remove('hidden');
        
        const progress = this.currentBuild.progress || 0;
        const step = this.currentBuild.step || 1;
        const totalSteps = this.currentBuild.totalSteps || 5;

        if (statusValue) statusValue.textContent = this.currentBuild.message || 'Build en cours...';
        if (indicator) {
            const icon = indicator.querySelector('.status-icon');
            if (icon) icon.textContent = '🔄';
        }

        const progressFill = this.$('#progress-fill');
        const progressStep = this.$('#progress-step');
        const progressPercent = this.$('#progress-percent');
        const progressLog = this.$('#progress-log');
        
        if (progressFill) progressFill.style.width = progress + '%';
        if (progressStep) progressStep.textContent = `Étape ${step}/${totalSteps}`;
        if (progressPercent) progressPercent.textContent = progress + '%';

        if (progressLog && this.currentBuild.log) {
            progressLog.innerHTML = this.currentBuild.log
                .slice(-5)
                .map(line => `<div class="log-line">${this.escapeHtml(line)}</div>`)
                .join('');
        }
    }

    async loadAddons() {
        try {
            const data = await this.apiGet('/api/addons');
            this.renderAddons(data.addons || []);
        } catch (error) {
            console.error('Erreur chargement addons:', error);
        }
    }

    renderAddons(addons) {
        const grid = this.$('#addons-grid');
        if (!grid) return;

        if (addons.length === 0) {
            grid.innerHTML = '<div class="empty-state">Aucun add-on disponible</div>';
            return;
        }

        grid.innerHTML = addons.map(addon => `
            <div class="addon-card" data-addon-id="${this.escapeHtml(addon.id)}">
                <label class="addon-checkbox">
                    <input type="checkbox" name="addon_${this.escapeHtml(addon.id)}" checked>
                    <span class="addon-icon">${addon.icon || '🧩'}</span>
                    <span class="addon-name">${this.escapeHtml(addon.name)}</span>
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
            const data = await this.apiGet('/api/packaging/artifacts');
            this.renderArtifacts(data.artifacts || []);
        } catch (error) {
            console.error('Erreur chargement artifacts:', error);
        }
    }

    renderArtifacts(artifacts) {
        const list = this.$('#artifacts-list');
        if (!list) return;

        if (artifacts.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun artefact disponible</div>';
            return;
        }

        list.innerHTML = artifacts.map(artifact => `
            <div class="artifact-item" data-artifact-id="${this.escapeHtml(artifact.id)}">
                <div class="artifact-icon">📦</div>
                <div class="artifact-content">
                    <div class="artifact-name">${this.escapeHtml(artifact.name)}</div>
                    <div class="artifact-meta">
                        <span class="artifact-size">${this.formatSize(artifact.size)}</span>
                        <span class="artifact-date">${this.formatDate(artifact.date)}</span>
                    </div>
                </div>
                <div class="artifact-actions">
                    <button class="btn-primary btn-sm" data-action="download-artifact" data-artifact="${this.escapeHtml(artifact.path)}">
                        📥 Télécharger
                    </button>
                    <button class="btn-danger btn-sm" data-action="delete-artifact">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    async loadProfiles() {
        try {
            const data = await this.apiGet('/api/packaging/profiles');
            this.renderProfiles(data.profiles || []);
        } catch (error) {
            console.error('Erreur chargement profiles:', error);
        }
    }

    renderProfiles(profiles) {
        const list = this.$('#profiles-list');
        if (!list) return;

        if (profiles.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun profil sauvegardé</div>';
            return;
        }

        list.innerHTML = profiles.map(profile => `
            <div class="profile-item" data-profile-id="${this.escapeHtml(profile.id)}">
                <div class="profile-info">
                    <div class="profile-name">${this.escapeHtml(profile.name)}</div>
                    <div class="profile-description">${this.escapeHtml(profile.description || '')}</div>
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
        this.$('#start-build')?.addEventListener('click', () => {
            this.startBuild();
        });

        // Save config
        this.$('#build-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Auto version
        this.$('#auto-version')?.addEventListener('click', () => {
            this.autoVersion();
        });

        // Select all addons
        this.$('#select-all-addons')?.addEventListener('click', () => {
            this.toggleAllAddons();
        });

        // Refresh buttons
        this.$('#refresh-builds')?.addEventListener('click', () => {
            this.loadBuilds();
        });

        this.$('#refresh-artifacts')?.addEventListener('click', () => {
            this.loadArtifacts();
        });

        // Save profile
        this.$('#save-profile-btn')?.addEventListener('click', () => {
            this.showProfileModal();
        });

        // Close profile modal
        this.$('#close-profile-modal')?.addEventListener('click', () => {
            this.hideProfileModal();
        });

        this.$('#cancel-profile')?.addEventListener('click', () => {
            this.hideProfileModal();
        });

        // Profile form
        this.$('#profile-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveProfile();
        });

        // Container actions (event delegation)
        this.delegate('click', '[data-action]', (e, target) => {
            const buildItem = target.closest('[data-build-id]');
            const artifactItem = target.closest('[data-artifact-id]');
            const profileItem = target.closest('[data-profile-id]');

            switch (target.dataset.action) {
                case 'download':
                    this.downloadArtifact(target.dataset.artifact);
                    break;
                case 'download-artifact':
                    this.downloadArtifact(target.dataset.artifact);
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
        const form = this.$('#build-form');
        if (!form) return;
        
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['include_addons', 'include_configs', 'minify', 'obfuscate', 'sign_code', 'create_installer'].forEach(key => {
            config[key] = form.elements[key]?.checked || false;
        });

        // Get selected addons
        const selectedAddons = [];
        this.$$('[name^="addon_"]:checked').forEach(cb => {
            selectedAddons.push(cb.name.replace('addon_', ''));
        });
        config.addons = selectedAddons;

        // Advanced options
        const pyinstallerArgs = this.$('#pyinstaller-args');
        const excludeFiles = this.$('#exclude-files');
        const envVars = this.$('#env-vars');
        
        if (pyinstallerArgs) config.pyinstaller_args = pyinstallerArgs.value;
        if (excludeFiles) config.exclude_files = excludeFiles.value.split('\n').filter(f => f.trim());
        
        if (envVars) {
            const envVarsObj = {};
            envVars.value.split('\n').forEach(line => {
                const [key, value] = line.split('=');
                if (key && value) envVarsObj[key.trim()] = value.trim();
            });
            config.env_vars = envVarsObj;
        }

        try {
            await this.apiPost('/api/packaging/build', config);
            this.showSuccess('Build démarré');
            await this.loadCurrentBuild();
        } catch (error) {
            console.error('Erreur démarrage build:', error);
            this.showToastError('Erreur démarrage build');
        }
    }

    async saveConfig() {
        const form = this.$('#build-form');
        if (!form) return;
        
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        try {
            await this.apiPost('/api/packaging/config', config);
            this.config = config;
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    async autoVersion() {
        try {
            const data = await this.apiGet('/api/packaging/version');
            const versionInput = this.$('#version-input');
            if (versionInput) {
                versionInput.value = data.next_version || '1.0.0';
            }
        } catch (error) {
            console.error('Erreur auto version:', error);
        }
    }

    toggleAllAddons() {
        const checkboxes = this.$$('[name^="addon_"]');
        const allChecked = Array.from(checkboxes).every(cb => cb.checked);
        checkboxes.forEach(cb => cb.checked = !allChecked);
    }

    async downloadArtifact(path) {
        if (!path) return;
        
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
            this.showToastError('Erreur téléchargement');
        }
    }

    async viewBuildLog(buildId) {
        if (!buildId) return;
        
        try {
            const data = await this.apiGet(`/api/packaging/builds/${buildId}/log`);
            // Show log in a modal or panel
            alert('Log du build:\n\n' + (data.log || []).join('\n'));
        } catch (error) {
            console.error('Erreur chargement log:', error);
        }
    }

    async deleteBuild(buildId) {
        if (!buildId || !confirm('Supprimer ce build ?')) return;

        try {
            await this.apiDelete(`/api/packaging/builds/${buildId}`);
            await this.loadBuilds();
            this.showSuccess('Build supprimé');
        } catch (error) {
            console.error('Erreur suppression build:', error);
            this.showToastError('Erreur suppression');
        }
    }

    async deleteArtifact(artifactId) {
        if (!artifactId || !confirm('Supprimer cet artefact ?')) return;

        try {
            await this.apiDelete(`/api/packaging/artifacts/${artifactId}`);
            await this.loadArtifacts();
            this.showSuccess('Artefact supprimé');
        } catch (error) {
            console.error('Erreur suppression artefact:', error);
            this.showToastError('Erreur suppression');
        }
    }

    showProfileModal() {
        this.$('#profile-modal')?.classList.remove('hidden');
    }

    hideProfileModal() {
        this.$('#profile-modal')?.classList.add('hidden');
        this.$('#profile-form')?.reset();
    }

    async saveProfile() {
        const form = this.$('#profile-form');
        const buildForm = this.$('#build-form');
        if (!form || !buildForm) return;
        
        const profile = {
            name: form.elements.profile_name.value,
            description: form.elements.profile_description.value,
            config: Object.fromEntries(new FormData(buildForm))
        };

        try {
            await this.apiPost('/api/packaging/profiles', profile);
            this.hideProfileModal();
            await this.loadProfiles();
            this.showSuccess('Profil sauvegardé');
        } catch (error) {
            console.error('Erreur sauvegarde profil:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    async loadProfile(profileId) {
        if (!profileId) return;
        
        try {
            const data = await this.apiGet(`/api/packaging/profiles/${profileId}`);
            if (data.config) {
                this.config = data.config;
                this.populateForm();
                this.showSuccess('Profil chargé');
            }
        } catch (error) {
            console.error('Erreur chargement profil:', error);
            this.showToastError('Erreur chargement');
        }
    }

    async deleteProfile(profileId) {
        if (!profileId || !confirm('Supprimer ce profil ?')) return;

        try {
            await this.apiDelete(`/api/packaging/profiles/${profileId}`);
            await this.loadProfiles();
            this.showSuccess('Profil supprimé');
        } catch (error) {
            console.error('Erreur suppression profil:', error);
            this.showToastError('Erreur suppression');
        }
    }

    startBuildStatusPolling() {
        this.buildPollingInterval = setInterval(() => {
            if (this.currentBuild && ['pending', 'running'].includes(this.currentBuild.status)) {
                this.loadCurrentBuild();
            }
        }, 2000);
    }

    destroy() {
        if (this.buildPollingInterval) {
            clearInterval(this.buildPollingInterval);
            this.buildPollingInterval = null;
        }
        super.destroy();
    }
}

window.PackagingSection = PackagingSection;
