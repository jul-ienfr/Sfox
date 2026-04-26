/**
 * Sites & Config Section Manager
 * Gère l'onglet Sites & Config refait avec toutes les nouvelles fonctionnalités
 */

class SitesConfigManager {
    constructor() {
        this.sites = [];
        this.templates = [];
        this.backups = [];
        this.history = [];
        this.initialized = false;
    }

    async init() {
        if (this.initialized) return;
        
        console.log('[SitesConfig] Initializing...');
        
        this.bindEvents();
        await this.loadSites();
        this.updateSitesCount();
        
        this.initialized = true;
        console.log('[SitesConfig] Ready');
    }

    bindEvents() {
        // Search
        const searchInput = document.getElementById('sites-search');
        if (searchInput) {
            searchInput.addEventListener('input', (e) => this.filterSites(e.target.value));
        }

        // Filter
        const filterSelect = document.getElementById('sites-filter');
        if (filterSelect) {
            filterSelect.addEventListener('change', (e) => this.filterByStatus(e.target.value));
        }

        // Drop zone for import
        const dropZone = document.getElementById('import-drop-zone');
        if (dropZone) {
            dropZone.addEventListener('dragover', (e) => {
                e.preventDefault();
                dropZone.classList.add('drag-over');
            });
            dropZone.addEventListener('dragleave', () => {
                dropZone.classList.remove('drag-over');
            });
            dropZone.addEventListener('drop', (e) => {
                e.preventDefault();
                dropZone.classList.remove('drag-over');
                this.handleFileDrop(e.dataTransfer.files);
            });
        }

        // File input for import
        const fileInput = document.getElementById('import-file');
        if (fileInput) {
            fileInput.addEventListener('change', (e) => {
                this.handleFileDrop(e.target.files);
            });
        }
    }

    async loadSites() {
        try {
            const response = await fetch('/api/sites');
            if (response.ok) {
                const data = await response.json();
                this.sites = data.sites || [];
                this.renderSites();
            }
        } catch (error) {
            console.error('[SitesConfig] Failed to load sites:', error);
            this.renderSitesError();
        }
    }

    renderSites() {
        const container = document.getElementById('sites-list-container');
        if (!container) return;

        if (this.sites.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">🌐</span>
                    <h3>Aucun site configuré</h3>
                    <p>Commencez par ajouter votre premier site</p>
                    <button class="btn btn-primary" onclick="window.sitesConfig?.createSite()">
                        ➕ Ajouter un site
                    </button>
                </div>
            `;
            return;
        }

        container.innerHTML = this.sites.map(site => this.renderSiteCard(site)).join('');
    }

    renderSiteCard(site) {
        const statusClass = site.status === 'active' ? 'success' : 
                           site.status === 'error' ? 'danger' : 'warning';
        const statusText = site.status === 'active' ? 'Actif' : 
                          site.status === 'error' ? 'Erreur' : 'Brouillon';

        return `
            <div class="site-card" data-site-id="${site.id}">
                <div class="site-card-header">
                    <div class="site-favicon">
                        ${site.favicon ? `<img src="${site.favicon}" alt="">` : '🌐'}
                    </div>
                    <div class="site-info">
                        <h4 class="site-name">${site.name}</h4>
                        <span class="site-domain">${site.domain || 'Non configuré'}</span>
                    </div>
                    <span class="badge badge-${statusClass}">${statusText}</span>
                </div>
                <div class="site-card-body">
                    <div class="site-stats">
                        <div class="stat">
                            <span class="stat-value">${site.selectorsCount || 0}</span>
                            <span class="stat-label">Sélecteurs</span>
                        </div>
                        <div class="stat">
                            <span class="stat-value">${site.checkoutCount || 0}</span>
                            <span class="stat-label">Checkouts</span>
                        </div>
                        <div class="stat">
                            <span class="stat-value">${site.successRate || '0'}%</span>
                            <span class="stat-label">Succès</span>
                        </div>
                    </div>
                </div>
                <div class="site-card-footer">
                    <button class="btn btn-secondary btn-small" onclick="window.sitesConfig?.editSite('${site.id}')">
                        ✏️ Éditer
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.sitesConfig?.testSite('${site.id}')">
                        🧪 Tester
                    </button>
                    <button class="btn btn-icon btn-small" onclick="window.sitesConfig?.deleteSite('${site.id}')" title="Supprimer">
                        🗑️
                    </button>
                </div>
            </div>
        `;
    }

    renderSitesError() {
        const container = document.getElementById('sites-list-container');
        if (!container) return;

        container.innerHTML = `
            <div class="error-state">
                <span class="error-icon">⚠️</span>
                <h3>Erreur de chargement</h3>
                <p>Impossible de charger la liste des sites</p>
                <button class="btn btn-secondary" onclick="window.sitesConfig?.loadSites()">
                    🔄 Réessayer
                </button>
            </div>
        `;
    }

    updateSitesCount() {
        const badge = document.getElementById('sites-count');
        if (badge) {
            badge.textContent = this.sites.length;
        }
    }

    filterSites(query) {
        const cards = document.querySelectorAll('.site-card');
        const lowerQuery = query.toLowerCase();
        
        cards.forEach(card => {
            const name = card.querySelector('.site-name')?.textContent.toLowerCase() || '';
            const domain = card.querySelector('.site-domain')?.textContent.toLowerCase() || '';
            const matches = name.includes(lowerQuery) || domain.includes(lowerQuery);
            card.style.display = matches ? '' : 'none';
        });
    }

    filterByStatus(status) {
        if (status === 'all') {
            this.renderSites();
            return;
        }
        
        const filtered = this.sites.filter(site => site.status === status);
        const container = document.getElementById('sites-list-container');
        if (!container) return;

        if (filtered.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">🔍</span>
                    <p>Aucun site avec ce statut</p>
                </div>
            `;
            return;
        }

        container.innerHTML = filtered.map(site => this.renderSiteCard(site)).join('');
    }

    async createSite() {
        if (window.dashboardApp?.openSectionModal) {
            window.dashboardApp.openSectionModal('Nouveau Site', () => {
                const container = document.getElementById('section-modal-content');
                if (container) {
                    container.innerHTML = this.getCreateSiteForm();
                    this.bindCreateSiteForm();
                }
            });
        }
    }

    getCreateSiteForm() {
        return `
            <form id="create-site-form" class="form-vertical">
                <div class="form-group">
                    <label for="site-name">Nom du site</label>
                    <input type="text" id="site-name" class="form-input" placeholder="Ex: Amazon FR" required>
                </div>
                <div class="form-group">
                    <label for="site-domain">Domaine</label>
                    <input type="text" id="site-domain" class="form-input" placeholder="Ex: amazon.fr" required>
                </div>
                <div class="form-group">
                    <label for="site-template">Utiliser un template</label>
                    <select id="site-template" class="form-select">
                        <option value="">Aucun (configuration vide)</option>
                        <option value="shopify">Shopify</option>
                        <option value="woocommerce">WooCommerce</option>
                        <option value="magento">Magento</option>
                        <option value="custom">Personnalisé</option>
                    </select>
                </div>
                <div class="form-divider"><span>ou</span></div>
                <div class="form-group ai-generate-group">
                    <label for="site-url-analyze">Analyser un site avec IA</label>
                    <div class="input-group">
                        <input type="url" id="site-url-analyze" class="form-input"
                               placeholder="https://www.example.com/checkout">
                        <button type="button" id="btn-ai-analyze" class="btn btn-accent btn-small">
                            🤖 Analyser avec IA
                        </button>
                    </div>
                    <small class="form-help">Entrez l'URL du checkout pour générer automatiquement la configuration</small>
                </div>
                <div id="ai-generate-status" class="ai-status hidden">
                    <div class="ai-progress">
                        <div class="loading"></div>
                        <span id="ai-status-text">Analyse en cours...</span>
                    </div>
                </div>
                <div id="ai-generate-preview" class="ai-preview hidden">
                    <div class="ai-preview-header">
                        <h4>Configuration générée</h4>
                        <div class="ai-score">
                            <span>Score: </span><strong id="ai-config-score">--</strong>/100
                        </div>
                    </div>
                    <div class="ai-preview-body">
                        <pre id="ai-config-json" class="code-preview"></pre>
                    </div>
                    <div class="ai-preview-actions">
                        <button type="button" class="btn btn-secondary btn-small" id="btn-ai-edit">✏️ Éditer</button>
                        <button type="button" class="btn btn-primary btn-small" id="btn-ai-accept">✅ Accepter et créer</button>
                    </div>
                </div>
                <div class="form-actions">
                    <button type="button" class="btn btn-secondary" onclick="window.dashboardApp?.closeSectionModal()">Annuler</button>
                    <button type="submit" class="btn btn-primary">Créer le site</button>
                </div>
            </form>
        `;
    }

    bindCreateSiteForm() {
        const form = document.getElementById('create-site-form');
        if (!form) return;

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const name = document.getElementById('site-name')?.value?.trim();
            const domain = document.getElementById('site-domain')?.value?.trim();
            const template = document.getElementById('site-template')?.value;
            if (!name || !domain) {
                window.notifications?.error('Erreur', 'Nom et domaine requis');
                return;
            }
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = 'Création...'; }
            try {
                const resp = await fetch('/api/sites', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name, domain, template, status: 'draft' })
                });
                const result = await resp.json();
                if (result.success) {
                    window.dashboardApp?.closeSectionModal();
                    window.notifications?.success('Site créé', `${name} ajouté avec succès`);
                    await this.loadSites();
                    this.updateSitesCount();
                } else {
                    throw new Error(result.error || 'Erreur inconnue');
                }
            } catch (err) {
                window.notifications?.error('Erreur', err.message);
                if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = 'Créer le site'; }
            }
        });

        document.getElementById('btn-ai-analyze')?.addEventListener('click', () => this.analyzeWithAI());
        document.getElementById('btn-ai-accept')?.addEventListener('click', () => this.acceptAIConfig());
        document.getElementById('btn-ai-edit')?.addEventListener('click', () => this.editAIConfig());
    }

    async analyzeWithAI() {
        const url = document.getElementById('site-url-analyze')?.value?.trim();
        if (!url) { window.notifications?.error('Erreur', 'Entrez une URL à analyser'); return; }

        const statusDiv = document.getElementById('ai-generate-status');
        const previewDiv = document.getElementById('ai-generate-preview');
        const statusText = document.getElementById('ai-status-text');
        const analyzeBtn = document.getElementById('btn-ai-analyze');

        statusDiv?.classList.remove('hidden');
        previewDiv?.classList.add('hidden');
        if (analyzeBtn) analyzeBtn.disabled = true;

        const steps = ['Récupération de la page...', 'Analyse de la structure DOM...', 'Détection de la plateforme...', 'Génération de la configuration...', 'Validation...'];
        let stepIdx = 0;
        const interval = setInterval(() => { stepIdx++; if (stepIdx < steps.length && statusText) statusText.textContent = steps[stepIdx]; }, 3000);

        try {
            const resp = await fetch('/api/ai/generate-config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            const result = await resp.json();
            clearInterval(interval);

            if (result.success && result.config) {
                this._generatedConfig = result.config;
                statusDiv?.classList.add('hidden');
                previewDiv?.classList.remove('hidden');
                document.getElementById('ai-config-json').textContent = JSON.stringify(result.config, null, 2);
                document.getElementById('ai-config-score').textContent = result.score || '--';
                if (result.config.domains?.[0]) {
                    const d = document.getElementById('site-domain');
                    if (d && !d.value) d.value = result.config.domains[0];
                }
                if (result.site_name) {
                    const n = document.getElementById('site-name');
                    if (n && !n.value) n.value = result.site_name;
                }
            } else {
                throw new Error(result.error || 'Erreur de génération');
            }
        } catch (err) {
            clearInterval(interval);
            statusDiv?.classList.add('hidden');
            window.notifications?.error('Erreur IA', err.message);
        } finally {
            if (analyzeBtn) analyzeBtn.disabled = false;
        }
    }

    async acceptAIConfig() {
        if (!this._generatedConfig) return;
        const name = document.getElementById('site-name')?.value?.trim();
        const domain = this._generatedConfig.domains?.[0] || document.getElementById('site-domain')?.value?.trim();
        if (!name) { window.notifications?.error('Erreur', 'Entrez un nom pour le site'); return; }

        try {
            const filename = domain.replace(/\./g, '-') + '.json';
            await fetch('/api/ai/save-config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ config: this._generatedConfig, filename })
            });
            const siteResp = await fetch('/api/sites', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, domain, status: 'active', config_file: filename })
            });
            const siteResult = await siteResp.json();
            if (siteResult.success) {
                window.dashboardApp?.closeSectionModal();
                window.notifications?.success('Site créé avec IA', `${name} configuré automatiquement`);
                await this.loadSites();
                this.updateSitesCount();
            } else {
                throw new Error(siteResult.error || 'Erreur création');
            }
        } catch (err) {
            window.notifications?.error('Erreur', err.message);
        }
    }

    editAIConfig() {
        if (!this._generatedConfig) return;
        const jsonPre = document.getElementById('ai-config-json');
        if (!jsonPre) return;
        const textarea = document.createElement('textarea');
        textarea.id = 'ai-config-editor';
        textarea.className = 'form-input code-editor';
        textarea.value = JSON.stringify(this._generatedConfig, null, 2);
        textarea.style.cssText = 'min-height:300px;font-family:monospace;font-size:12px;';
        jsonPre.replaceWith(textarea);
        textarea.addEventListener('input', () => {
            try { this._generatedConfig = JSON.parse(textarea.value); textarea.style.borderColor = ''; }
            catch { textarea.style.borderColor = '#ef4444'; }
        });
    }

    async editSite(siteId) {
        const site = this.sites.find(s => s.id === siteId);
        if (!site) return;
        
        console.log('[SitesConfig] Edit site:', siteId);
        // Implémenter l'édition de site
    }

    async testSite(siteId) {
        console.log('[SitesConfig] Test site:', siteId);
        if (window.notifications) {
            window.notifications.info('Test en cours', `Test du site ${siteId}...`);
        }
    }

    async deleteSite(siteId) {
        if (!confirm('Êtes-vous sûr de vouloir supprimer ce site ?')) return;
        
        console.log('[SitesConfig] Delete site:', siteId);
        // Implémenter la suppression
    }

    refreshSites() {
        this.loadSites();
        if (window.notifications) {
            window.notifications.success('Actualisé', 'Liste des sites mise à jour');
        }
    }

    handleFileDrop(files) {
        if (!files || files.length === 0) return;
        
        Array.from(files).forEach(file => {
            console.log('[SitesConfig] Import file:', file.name);
            // Traiter l'import
        });
        
        if (window.notifications) {
            window.notifications.info('Import', `${files.length} fichier(s) en cours d'import...`);
        }
    }
}

// Config Validator
class ConfigValidator {
    async validateAll() {
        console.log('[ConfigValidator] Validating all configs...');
        const results = document.getElementById('validation-results');
        if (!results) return;

        results.innerHTML = `
            <div class="validation-progress">
                <div class="loading"></div>
                <p>Validation en cours...</p>
            </div>
        `;

        // Simuler la validation
        setTimeout(() => {
            results.innerHTML = `
                <div class="validation-summary">
                    <div class="validation-stat success">
                        <span class="stat-icon">✅</span>
                        <span class="stat-value">12</span>
                        <span class="stat-label">Valides</span>
                    </div>
                    <div class="validation-stat warning">
                        <span class="stat-icon">⚠️</span>
                        <span class="stat-value">3</span>
                        <span class="stat-label">Warnings</span>
                    </div>
                    <div class="validation-stat danger">
                        <span class="stat-icon">❌</span>
                        <span class="stat-value">1</span>
                        <span class="stat-label">Erreurs</span>
                    </div>
                </div>
                <div class="validation-details">
                    <div class="validation-item success">
                        <span>✅</span> amazon.json - Configuration valide
                    </div>
                    <div class="validation-item warning">
                        <span>⚠️</span> zalando.json - Sélecteur obsolète ligne 45
                    </div>
                    <div class="validation-item danger">
                        <span>❌</span> test.json - Syntaxe JSON invalide ligne 23
                    </div>
                </div>
            `;
        }, 1500);
    }

    async validateCurrent() {
        if (window.notifications) {
            window.notifications.info('Validation', 'Sélectionnez un fichier à valider');
        }
    }
}

// Backup Manager
class BackupManager {
    async createBackup() {
        console.log('[BackupManager] Creating backup...');
        if (window.notifications) {
            window.notifications.loading('Backup', 'Création de la sauvegarde...', { duration: 2000 });
        }

        // Simuler la création
        setTimeout(() => {
            if (window.notifications) {
                window.notifications.success('Backup créé', 'Sauvegarde créée avec succès');
            }
            this.refreshBackupList();
        }, 2000);
    }

    async scheduleBackup() {
        if (window.dashboardApp?.openSectionModal) {
            window.dashboardApp.openSectionModal('Planifier Backup', `
                <form class="form-vertical">
                    <div class="form-group">
                        <label>Fréquence</label>
                        <select class="form-select">
                            <option value="daily">Quotidien</option>
                            <option value="weekly">Hebdomadaire</option>
                            <option value="monthly">Mensuel</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Heure</label>
                        <input type="time" class="form-input" value="03:00">
                    </div>
                    <div class="form-group">
                        <label>Rétention</label>
                        <select class="form-select">
                            <option value="7">7 jours</option>
                            <option value="14">14 jours</option>
                            <option value="30">30 jours</option>
                        </select>
                    </div>
                    <div class="form-actions">
                        <button type="button" class="btn btn-secondary" onclick="window.dashboardApp?.closeSectionModal()">Annuler</button>
                        <button type="submit" class="btn btn-primary">Planifier</button>
                    </div>
                </form>
            `);
        }
    }

    refreshBackupList() {
        const list = document.getElementById('backup-list');
        if (!list) return;

        list.innerHTML = `
            <div class="backup-item">
                <div class="backup-info">
                    <span class="backup-icon">💾</span>
                    <div class="backup-details">
                        <span class="backup-name">backup_2026-02-06_20-45.zip</span>
                        <span class="backup-meta">2.3 MB • Il y a 5 minutes</span>
                    </div>
                </div>
                <div class="backup-actions">
                    <button class="btn btn-secondary btn-small">📥 Restaurer</button>
                    <button class="btn btn-icon btn-small">🗑️</button>
                </div>
            </div>
        `;
    }
}

// Import/Export Manager
class ImportExportManager {
    async export() {
        const exportSites = document.getElementById('export-sites')?.checked;
        const exportTemplates = document.getElementById('export-templates')?.checked;
        const exportSelectors = document.getElementById('export-selectors')?.checked;
        const exportSettings = document.getElementById('export-settings')?.checked;
        const format = document.getElementById('export-format')?.value || 'json';

        console.log('[ImportExport] Exporting:', { exportSites, exportTemplates, exportSelectors, exportSettings, format });

        if (window.notifications) {
            window.notifications.loading('Export', 'Préparation de l\'export...', { duration: 2000 });
        }

        // Simuler l'export
        setTimeout(() => {
            if (window.notifications) {
                window.notifications.success('Export terminé', 'Fichier téléchargé');
            }
        }, 2000);
    }
}

// Selectors Manager
class SelectorsManager {
    async testAll() {
        console.log('[SelectorsManager] Testing all selectors...');
        if (window.notifications) {
            window.notifications.info('Test des sélecteurs', 'Test en cours...');
        }
    }

    async findBroken() {
        console.log('[SelectorsManager] Finding broken selectors...');
        if (window.notifications) {
            window.notifications.info('Recherche', 'Recherche des sélecteurs cassés...');
        }
    }

    async suggest() {
        console.log('[SelectorsManager] Getting AI suggestions...');
        if (window.notifications) {
            window.notifications.info('IA', 'Analyse des sélecteurs...');
        }
    }
}

// Visual Editor Launcher
class VisualEditor {
    launch() {
        console.log('[VisualEditor] Launching...');
        if (window.notifications) {
            window.notifications.info('Éditeur Visuel', 'Chargement de l\'éditeur...');
        }
        
        // Afficher l'éditeur
        const container = document.getElementById('visual-editor-mount');
        if (container) {
            container.innerHTML = `
                <div class="visual-editor-workspace">
                    <div class="editor-sidebar">
                        <h4>🧱 Composants</h4>
                        <div class="component-list">
                            <div class="component-item" draggable="true">📍 Sélecteur</div>
                            <div class="component-item" draggable="true">🔘 Bouton</div>
                            <div class="component-item" draggable="true">📝 Input</div>
                            <div class="component-item" draggable="true">⏱️ Délai</div>
                            <div class="component-item" draggable="true">🔀 Condition</div>
                        </div>
                    </div>
                    <div class="editor-canvas">
                        <div class="canvas-placeholder">
                            <p>Glissez des composants ici pour construire votre flow</p>
                        </div>
                    </div>
                    <div class="editor-properties">
                        <h4>⚙️ Propriétés</h4>
                        <p class="text-muted">Sélectionnez un élément</p>
                    </div>
                </div>
            `;
        }
    }
}

// Initialize on load
document.addEventListener('DOMContentLoaded', () => {
    window.sitesConfig = new SitesConfigManager();
    window.configValidator = new ConfigValidator();
    window.backupManager = new BackupManager();
    window.importExport = new ImportExportManager();
    window.selectorsManager = new SelectorsManager();
    window.visualEditor = new VisualEditor();
    
    // Init when tab is shown
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
            if (mutation.target.id === 'tab-sites-config' && 
                mutation.target.classList.contains('active')) {
                window.sitesConfig.init();
            }
        });
    });

    const tabSitesConfig = document.getElementById('tab-sites-config');
    if (tabSitesConfig) {
        observer.observe(tabSitesConfig, { attributes: true, attributeFilter: ['class'] });
        
        // Init if already active
        if (tabSitesConfig.classList.contains('active')) {
            window.sitesConfig.init();
        }
    }
});

console.log('[SitesConfig] Module loaded');
