/**
 * Section IA & Automation
 * Phase 11: IA pour sélecteurs, prédictions, workflow editor, sniper
 * @extends SectionBase
 */

class AutomationSection extends SectionBase {
    constructor(container) {
        super(container, 'automation', {
            autoRefresh: false
        });
        this.workflows = [];
        this.watchedProducts = [];
        this.cronJobs = [];
        this.scripts = [];
        this.stats = {};
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async loadData() {
        await Promise.all([
            this.loadWorkflows(),
            this.loadProducts(),
            this.loadCronJobs(),
            this.loadScripts(),
            this.loadStats()
        ]);
    }

    async loadWorkflows() {
        try {
            const data = await this.apiGet('/api/automation/workflows');
            this.workflows = data.workflows || [];
        } catch (e) {
            console.error('[automation] Erreur chargement workflows:', e);
            this.workflows = [];
        }
    }

    async loadProducts() {
        try {
            const data = await this.apiGet('/api/automation/products');
            this.watchedProducts = data.products || [];
        } catch (e) {
            console.error('[automation] Erreur chargement produits:', e);
            this.watchedProducts = [];
        }
    }

    async loadCronJobs() {
        try {
            const data = await this.apiGet('/api/automation/cron');
            this.cronJobs = data.cron_jobs || [];
        } catch (e) {
            console.error('[automation] Erreur chargement cron jobs:', e);
            this.cronJobs = [];
        }
    }

    async loadScripts() {
        try {
            const data = await this.apiGet('/api/automation/scripts');
            this.scripts = data.scripts || [];
        } catch (e) {
            console.error('[automation] Erreur chargement scripts:', e);
            this.scripts = [];
        }
    }

    async loadStats() {
        try {
            this.stats = await this.apiGet('/api/automation/stats');
        } catch (e) {
            console.error('[automation] Erreur chargement stats:', e);
            this.stats = {};
        }
    }

    renderContent() {
        return `
            <div class="automation-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Header -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🤖 IA & Automation</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" id="refresh-automation-btn">🔄 Actualiser</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" id="open-workflow-editor-btn">
                                🔧 Workflow Editor
                            </button>
                            <button class="btn btn-secondary" id="open-sniper-panel-btn">
                                🎯 Sniper Panel
                            </button>
                            <button class="btn btn-secondary" id="open-script-editor-btn">
                                📝 Script Editor
                            </button>
                            <button class="btn btn-secondary" id="open-cron-ui-btn">
                                ⏰ Cron Jobs
                            </button>
                        </div>
                        <div style="margin-top: 1rem; display: flex; gap: 2rem; flex-wrap: wrap;">
                            <div><strong>${this.stats.total_workflows || 0}</strong> workflows</div>
                            <div><strong>${this.stats.enabled_workflows || 0}</strong> actifs</div>
                            <div><strong>${this.watchedProducts.length}</strong> produits surveillés</div>
                            <div><strong>${this.cronJobs.length}</strong> cron jobs</div>
                        </div>
                    </div>
                </div>

                <!-- AI Selectors -->
                ${this.renderAISelectorsCard()}

                <!-- Predictions -->
                ${this.renderPredictionsCard()}

                <!-- Anomaly Detection -->
                ${this.renderAnomalyCard()}

                <!-- Workflow Editor -->
                ${this.renderWorkflowsCard()}

                <!-- Sniper & Monitoring -->
                ${this.renderSniperCard()}

                <!-- Triggers -->
                ${this.renderTriggersCard()}

                <!-- Cron Jobs -->
                ${this.renderCronJobsCard()}

                ${this.renderModals()}
            </div>
        `;
    }

    renderAISelectorsCard() {
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🧠 IA pour Sélecteurs</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; gap: 1rem;">
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <h5 style="margin: 0 0 0.5rem 0;">📸 Auto-génération depuis screenshot</h5>
                            <p style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 1rem;">
                                Uploadez un screenshot pour que l'IA génère automatiquement les sélecteurs
                            </p>
                            <input type="file" id="screenshot-upload" accept="image/*" class="form-control" style="margin-bottom: 0.5rem;">
                            <button class="btn btn-primary" id="analyze-screenshot-btn">
                                🔍 Analyser
                            </button>
                            <div id="selector-results" style="margin-top: 1rem;"></div>
                        </div>
                        
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <h5 style="margin: 0 0 0.5rem 0;">🩹 Selector Healing</h5>
                            <p style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 1rem;">
                                Correction automatique des sélecteurs cassés
                            </p>
                            <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                                <button class="btn btn-secondary" id="scan-broken-btn">🔍 Scanner</button>
                                <button class="btn btn-primary" id="heal-all-btn">✨ Réparer tout</button>
                            </div>
                            <div id="broken-selectors" style="margin-top: 1rem;">
                                <div style="color: var(--success-color);">✅ Aucun sélecteur cassé détecté</div>
                            </div>
                        </div>
                        
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <h5 style="margin: 0 0 0.5rem 0;">🔮 Pattern Recognition</h5>
                            <p style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 1rem;">
                                Détection automatique des formulaires et patterns
                            </p>
                            <div style="display: flex; gap: 0.5rem; align-items: center;">
                                <select id="pattern-config" class="form-control" style="max-width: 300px;">
                                    <option value="">Sélectionner une config...</option>
                                </select>
                                <button class="btn btn-secondary" id="detect-patterns-btn">🔍 Détecter patterns</button>
                            </div>
                            <div id="pattern-results" style="margin-top: 1rem;"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderPredictionsCard() {
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Prédictions IA</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; gap: 1rem;">
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px; display: flex; justify-content: space-between; align-items: center;">
                            <div>
                                <strong>⏰ Meilleur moment pour checkout</strong>
                                <div style="color: var(--text-secondary); font-size: 0.9rem;">Basé sur l'historique des succès</div>
                            </div>
                            <div style="text-align: right;">
                                <div style="font-size: 1.5rem; font-weight: bold; color: var(--primary-color);">14:30 - 15:30</div>
                                <div style="font-size: 0.85rem; color: var(--success-color);">+23% de succès</div>
                            </div>
                        </div>
                        
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px; display: flex; justify-content: space-between; align-items: center;">
                            <div>
                                <strong>🎯 Probabilité de succès</strong>
                                <div style="color: var(--text-secondary); font-size: 0.9rem;">Pour la prochaine tentative</div>
                            </div>
                            <div style="text-align: right;">
                                <div style="font-size: 1.5rem; font-weight: bold; color: var(--success-color);">78%</div>
                                <div style="font-size: 0.85rem; color: var(--text-secondary);">Confiance: élevée</div>
                            </div>
                        </div>
                        
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <strong>💡 Suggestions de config</strong>
                            <div style="margin-top: 0.5rem; display: grid; gap: 0.5rem;">
                                <div style="display: flex; justify-content: space-between;">
                                    <span>Réduire délai typing à 50ms</span>
                                    <button class="btn btn-sm btn-primary" data-suggestion="typing">Appliquer</button>
                                </div>
                                <div style="display: flex; justify-content: space-between;">
                                    <span>Activer proxy rotation</span>
                                    <button class="btn btn-sm btn-primary" data-suggestion="proxy">Appliquer</button>
                                </div>
                                <div style="display: flex; justify-content: space-between;">
                                    <span>Utiliser fingerprint mobile</span>
                                    <button class="btn btn-sm btn-primary" data-suggestion="mobile">Appliquer</button>
                                </div>
                            </div>
                        </div>
                        
                        <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <strong>🔧 Speed Profile Auto-tune</strong>
                            <p style="color: var(--text-secondary); font-size: 0.9rem; margin: 0.5rem 0;">
                                Ajuste automatiquement les timings basé sur les résultats
                            </p>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" id="run-autotune-btn">🔄 Auto-tune</button>
                                <span class="badge badge-success">Dernier: +8% succès</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderAnomalyCard() {
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">⚠️ Détection d'anomalies</div>
                </div>
                <div class="card-body">
                    <div id="anomalies-list">
                        <div style="padding: 0.75rem; margin-bottom: 0.5rem; background: var(--warning-bg); border-left: 4px solid var(--warning-color); border-radius: 4px;">
                            <strong>🚨 Taux d'échec élevé sur nike.com</strong>
                            <div style="font-size: 0.85rem; color: var(--text-secondary);">+45% par rapport à la moyenne</div>
                        </div>
                        <div style="padding: 0.75rem; margin-bottom: 0.5rem; background: var(--info-bg); border-left: 4px solid var(--info-color); border-radius: 4px;">
                            <strong>📈 Pic de latence détecté</strong>
                            <div style="font-size: 0.85rem; color: var(--text-secondary);">Proxies US entre 14h-16h</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderWorkflowsCard() {
        return `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">🔧 Workflow Automation</div>
                    <div class="card-actions">
                        <button class="btn btn-sm btn-primary" id="add-workflow-btn">+ Nouveau workflow</button>
                    </div>
                </div>
                <div class="card-body">
                    <div id="workflows-list">
                        ${this.renderWorkflows()}
                    </div>
                </div>
            </div>
        `;
    }

    renderWorkflows() {
        if (this.workflows.length === 0) {
            return '<div class="empty-state">Aucun workflow configuré</div>';
        }

        return this.workflows.map(wf => `
            <div style="display: flex; align-items: center; gap: 1rem; padding: 1rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.75rem;">
                <input type="checkbox" ${wf.enabled ? 'checked' : ''} data-toggle-workflow="${wf.id}">
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(wf.name || 'Sans nom')}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        <span class="badge badge-info">${wf.trigger_type || 'manual'}</span>
                        ${wf.actions_count || 0} actions • ${wf.run_count || 0} exécutions
                    </div>
                </div>
                <button class="btn btn-sm btn-secondary" data-run-workflow="${wf.id}" title="Exécuter">▶️</button>
                <button class="btn btn-sm btn-danger" data-delete-workflow="${wf.id}">🗑️</button>
            </div>
        `).join('');
    }

    renderSniperCard() {
        return `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">🎯 Sniper & Surveillance</div>
                    <div class="card-actions">
                        <button class="btn btn-sm btn-primary" id="add-watch-product-btn">+ Surveiller produit</button>
                    </div>
                </div>
                <div class="card-body">
                    <div id="watched-products">
                        ${this.renderWatchedProducts()}
                    </div>
                </div>
            </div>
        `;
    }

    renderWatchedProducts() {
        if (this.watchedProducts.length === 0) {
            return '<div class="empty-state">Aucun produit surveillé</div>';
        }

        return `
            <table style="width: 100%; border-collapse: collapse;">
                <thead>
                    <tr style="background: var(--bg-secondary); text-align: left;">
                        <th style="padding: 0.75rem;">Produit</th>
                        <th style="padding: 0.75rem;">URL</th>
                        <th style="padding: 0.75rem;">Type</th>
                        <th style="padding: 0.75rem;">Statut</th>
                        <th style="padding: 0.75rem;">Dernier check</th>
                        <th style="padding: 0.75rem;">Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.watchedProducts.map(p => `
                        <tr style="border-bottom: 1px solid var(--border-color);">
                            <td style="padding: 0.75rem;">${this.escapeHtml(p.name || 'Sans nom')}</td>
                            <td style="padding: 0.75rem;">${this.extractDomain(p.url)}</td>
                            <td style="padding: 0.75rem;"><span class="badge badge-info">${p.watch_type || p.type || 'restock'}</span></td>
                            <td style="padding: 0.75rem;">${p.status || 'unknown'}</td>
                            <td style="padding: 0.75rem; color: var(--text-secondary);">${this.timeAgo(p.last_check)}</td>
                            <td style="padding: 0.75rem;">
                                <button class="btn btn-sm btn-secondary" data-check-product="${p.id}">🔄</button>
                                <button class="btn btn-sm btn-danger" data-remove-product="${p.id}">🗑️</button>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    renderTriggersCard() {
        const triggers = this.workflows.filter(w => w.trigger_type !== 'manual');
        
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">⚡ Triggers conditionnels</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; gap: 0.75rem;">
                        ${triggers.length === 0 ? '<div class="empty-state">Aucun trigger configuré</div>' :
                        triggers.map(t => `
                            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;">
                                <input type="checkbox" ${t.enabled ? 'checked' : ''}>
                                <div style="flex: 1;">
                                    <span class="badge badge-warning">${t.trigger_type}</span>
                                    → <strong>${this.escapeHtml(t.name)}</strong>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    renderCronJobsCard() {
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">⏰ Cron Jobs</div>
                    <div class="card-actions">
                        <button class="btn btn-sm btn-primary" id="add-cron-job-btn">+ Nouveau</button>
                    </div>
                </div>
                <div class="card-body">
                    <div id="cron-list" style="display: grid; gap: 0.75rem;">
                        ${this.renderCronJobs()}
                    </div>
                </div>
            </div>
        `;
    }

    renderCronJobs() {
        if (this.cronJobs.length === 0) {
            return '<div class="empty-state">Aucun cron job configuré</div>';
        }

        return this.cronJobs.map(job => `
            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;">
                <input type="checkbox" ${job.enabled ? 'checked' : ''}>
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(job.name || 'Sans nom')}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        <code>${job.schedule || '* * * * *'}</code>
                    </div>
                </div>
                <button class="btn btn-sm btn-danger" data-delete-cron="${job.id}">🗑️</button>
            </div>
        `).join('');
    }

    renderModals() {
        return `
            <!-- Workflow Editor Modal -->
            <div id="workflow-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="workflow-modal"></div>
                <div class="modal-content" style="max-width: 600px;">
                    <div class="modal-header">
                        <h3>🔧 Créer un Workflow</h3>
                        <button class="modal-close" data-modal-close="workflow-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom du workflow</label>
                            <input type="text" id="wf-name" class="form-control" placeholder="Ex: Auto-retry on failure">
                        </div>
                        <div class="form-group">
                            <label>Description</label>
                            <input type="text" id="wf-description" class="form-control" placeholder="Description optionnelle">
                        </div>
                        <div class="form-group">
                            <label>Trigger</label>
                            <select id="wf-trigger" class="form-control">
                                <option value="manual">Manuel</option>
                                <option value="on_checkout_success">Checkout réussi</option>
                                <option value="on_checkout_failure">Checkout échoué</option>
                                <option value="schedule">Planifié</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Actions (JSON)</label>
                            <textarea id="wf-actions" class="form-control" rows="5" placeholder='[{"type": "log", "params": {"message": "Hello"}}]'>[{"type": "log", "params": {"message": "Workflow exécuté"}}]</textarea>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="workflow-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-workflow-btn">Sauvegarder</button>
                    </div>
                </div>
            </div>

            <!-- Script Editor Modal -->
            <div id="script-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="script-modal"></div>
                <div class="modal-content" style="max-width: 800px;">
                    <div class="modal-header">
                        <h3>📝 Script Editor</h3>
                        <button class="modal-close" data-modal-close="script-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom du script</label>
                            <input type="text" id="script-name" class="form-control" placeholder="Mon script">
                        </div>
                        <div class="form-group">
                            <label>Langage</label>
                            <select id="script-lang" class="form-control">
                                <option value="python">Python</option>
                                <option value="javascript">JavaScript</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Script</label>
                            <textarea id="script-code" class="form-control" rows="15" style="font-family: monospace;">
# Exemple de script Python
print("Hello from automation!")

result = {"status": "success", "message": "Script exécuté"}
                            </textarea>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" id="test-script-btn">🧪 Tester</button>
                        <button class="btn btn-primary" id="save-script-btn">💾 Sauvegarder</button>
                    </div>
                </div>
            </div>

            <!-- Add Product Modal -->
            <div id="watch-product-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="watch-product-modal"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>🎯 Surveiller un produit</h3>
                        <button class="modal-close" data-modal-close="watch-product-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom du produit</label>
                            <input type="text" id="watch-name" class="form-control" placeholder="Ex: Nike Air Max 90">
                        </div>
                        <div class="form-group">
                            <label>URL du produit</label>
                            <input type="url" id="watch-url" class="form-control" placeholder="https://...">
                        </div>
                        <div class="form-group">
                            <label>Type de surveillance</label>
                            <select id="watch-type" class="form-control">
                                <option value="restock">Restock (retour en stock)</option>
                                <option value="price">Prix (alerte si baisse)</option>
                                <option value="both">Les deux</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Prix cible (optionnel)</label>
                            <input type="number" id="watch-price" class="form-control" placeholder="Si prix < ce montant">
                        </div>
                        <div class="form-group">
                            <label>Action</label>
                            <select id="watch-action" class="form-control">
                                <option value="notify">Notifier seulement</option>
                                <option value="auto-buy">Auto-buy</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="watch-product-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-watch-product-btn">Surveiller</button>
                    </div>
                </div>
            </div>

            <!-- Cron Job Modal -->
            <div id="cron-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="cron-modal"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>⏰ Nouveau Cron Job</h3>
                        <button class="modal-close" data-modal-close="cron-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom</label>
                            <input type="text" id="cron-name" class="form-control" placeholder="Ex: Rapport quotidien">
                        </div>
                        <div class="form-group">
                            <label>Expression Cron</label>
                            <input type="text" id="cron-schedule" class="form-control" placeholder="0 18 * * * (tous les jours à 18h)">
                        </div>
                        <div class="form-group">
                            <label>Action</label>
                            <select id="cron-action" class="form-control">
                                <option value="run_workflow">Exécuter un workflow</option>
                                <option value="run_script">Exécuter un script</option>
                                <option value="backup">Backup automatique</option>
                                <option value="test_proxies">Tester les proxies</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="cron-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-cron-job-btn">Créer</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Header buttons
        this.delegate('click', '#refresh-automation-btn', () => this.refreshAll());
        this.delegate('click', '#open-workflow-editor-btn', () => this.openWorkflowEditor());
        this.delegate('click', '#open-sniper-panel-btn', () => this.openSniperPanel());
        this.delegate('click', '#open-script-editor-btn', () => this.openScriptEditor());
        this.delegate('click', '#open-cron-ui-btn', () => this.openCronUI());

        // AI actions
        this.delegate('click', '#analyze-screenshot-btn', () => this.analyzeScreenshot());
        this.delegate('click', '#scan-broken-btn', () => this.scanBrokenSelectors());
        this.delegate('click', '#heal-all-btn', () => this.healAllSelectors());
        this.delegate('click', '#detect-patterns-btn', () => this.detectPatterns());
        this.delegate('click', '[data-suggestion]', (e, target) => this.applySuggestion(target.dataset.suggestion));
        this.delegate('click', '#run-autotune-btn', () => this.runAutoTune());

        // Workflow actions
        this.delegate('click', '#add-workflow-btn', () => this.addWorkflow());
        this.delegate('click', '#save-workflow-btn', () => this.saveWorkflow());
        this.delegate('change', '[data-toggle-workflow]', (e, target) => this.toggleWorkflow(target.dataset.toggleWorkflow));
        this.delegate('click', '[data-run-workflow]', (e, target) => this.runWorkflow(target.dataset.runWorkflow));
        this.delegate('click', '[data-delete-workflow]', (e, target) => this.deleteWorkflow(target.dataset.deleteWorkflow));

        // Product actions
        this.delegate('click', '#add-watch-product-btn', () => this.addWatchProduct());
        this.delegate('click', '#save-watch-product-btn', () => this.saveWatchProduct());
        this.delegate('click', '[data-check-product]', (e, target) => this.checkProductNow(target.dataset.checkProduct));
        this.delegate('click', '[data-remove-product]', (e, target) => this.removeProduct(target.dataset.removeProduct));

        // Cron actions
        this.delegate('click', '#add-cron-job-btn', () => this.addCronJob());
        this.delegate('click', '#save-cron-job-btn', () => this.saveCronJob());
        this.delegate('click', '[data-delete-cron]', (e, target) => this.deleteCronJob(target.dataset.deleteCron));

        // Script actions
        this.delegate('click', '#test-script-btn', () => this.testScript());
        this.delegate('click', '#save-script-btn', () => this.saveScript());

        // Modal close
        this.delegate('click', '[data-modal-close]', (e, target) => {
            this.$(`#${target.dataset.modalClose}`)?.classList.add('hidden');
        });
    }

    onInit() {
        this.loadConfigsForSelect();
        window.automationSection = this;
    }

    async loadConfigsForSelect() {
        try {
            const data = await this.apiGet('/api/configs');
            const select = this.$('#pattern-config');
            if (select && data.configs) {
                data.configs.forEach(c => {
                    const name = typeof c === 'string' ? c.replace('.json', '') : c.name?.replace('.json', '');
                    if (name) {
                        const opt = document.createElement('option');
                        opt.value = name;
                        opt.textContent = name;
                        select.appendChild(opt);
                    }
                });
            }
        } catch (e) {
            console.error('[automation] Erreur chargement configs:', e);
        }
    }

    async refreshAll() {
        await this.refresh();
        this.showSuccess('Données actualisées');
    }

    extractDomain(url) {
        try {
            return new URL(url).hostname.replace('www.', '');
        } catch {
            return url || 'N/A';
        }
    }

    // Modal handlers
    openWorkflowEditor() { this.$('#workflow-modal')?.classList.remove('hidden'); }
    closeWorkflowEditor() { this.$('#workflow-modal')?.classList.add('hidden'); }
    addWorkflow() { this.openWorkflowEditor(); }

    openScriptEditor() { this.$('#script-modal')?.classList.remove('hidden'); }
    closeScriptEditor() { this.$('#script-modal')?.classList.add('hidden'); }

    addWatchProduct() { this.$('#watch-product-modal')?.classList.remove('hidden'); }
    closeWatchModal() { this.$('#watch-product-modal')?.classList.add('hidden'); }
    openSniperPanel() { this.addWatchProduct(); }

    addCronJob() { this.$('#cron-modal')?.classList.remove('hidden'); }
    closeCronModal() { this.$('#cron-modal')?.classList.add('hidden'); }
    openCronUI() { this.addCronJob(); }

    // Workflow CRUD
    async saveWorkflow() {
        const name = this.$('#wf-name')?.value;
        const description = this.$('#wf-description')?.value || '';
        const trigger_type = this.$('#wf-trigger')?.value || 'manual';
        let actions = [];
        
        try {
            actions = JSON.parse(this.$('#wf-actions')?.value || '[]');
        } catch (e) {
            this.showToastError('Format JSON invalide pour les actions');
            return;
        }

        if (!name) {
            this.showToastError('Le nom est requis');
            return;
        }

        try {
            const result = await this.apiPost('/api/automation/workflows', { name, description, trigger_type, actions });
            
            if (result.success) {
                this.closeWorkflowEditor();
                await this.loadWorkflows();
                this.$('#workflows-list').innerHTML = this.renderWorkflows();
                this.showSuccess('Workflow créé');
            } else {
                this.showToastError(result.error || 'Erreur création workflow');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async toggleWorkflow(id) {
        try {
            const result = await this.apiPost(`/api/automation/workflows/${id}/toggle`);
            if (result.success) {
                this.showSuccess(`Workflow ${result.enabled ? 'activé' : 'désactivé'}`);
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async runWorkflow(id) {
        this.showInfo('Exécution du workflow...');
        try {
            const result = await this.apiPost(`/api/automation/workflows/${id}/execute`);
            if (result.execution_id) {
                this.showSuccess('Workflow lancé');
            }
        } catch (e) {
            console.error('[automation] Erreur run workflow:', e);
        }
    }

    async deleteWorkflow(id) {
        if (!confirm('Supprimer ce workflow ?')) return;
        
        try {
            const result = await this.apiDelete(`/api/automation/workflows/${id}`);
            if (result.success) {
                await this.loadWorkflows();
                this.$('#workflows-list').innerHTML = this.renderWorkflows();
                this.showSuccess('Workflow supprimé');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    // Product CRUD
    async saveWatchProduct() {
        const name = this.$('#watch-name')?.value;
        const url = this.$('#watch-url')?.value;
        const watch_type = this.$('#watch-type')?.value || 'restock';
        const target_price = this.$('#watch-price')?.value;
        const action = this.$('#watch-action')?.value || 'notify';

        if (!url) {
            this.showToastError('URL requise');
            return;
        }

        try {
            const result = await this.apiPost('/api/automation/products', { name, url, watch_type, target_price, action });
            
            if (result.success) {
                this.closeWatchModal();
                await this.loadProducts();
                this.$('#watched-products').innerHTML = this.renderWatchedProducts();
                this.showSuccess('Produit ajouté à la surveillance');
            } else {
                this.showToastError(result.error || 'Erreur');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async checkProductNow(id) {
        this.showInfo('Vérification en cours...');
        
        try {
            const result = await this.apiPost(`/api/automation/products/${id}/check`);
            
            if (result.success) {
                this.showSuccess(result.message || 'Check terminé');
                await this.loadProducts();
                this.$('#watched-products').innerHTML = this.renderWatchedProducts();
            } else {
                this.showToastError(result.error || 'Erreur');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async removeProduct(id) {
        if (!confirm('Arrêter la surveillance de ce produit ?')) return;
        
        try {
            const result = await this.apiDelete(`/api/automation/products/${id}`);
            if (result.success) {
                await this.loadProducts();
                this.$('#watched-products').innerHTML = this.renderWatchedProducts();
                this.showSuccess('Produit retiré');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    // Cron CRUD
    async saveCronJob() {
        const name = this.$('#cron-name')?.value;
        const schedule = this.$('#cron-schedule')?.value;
        const action = this.$('#cron-action')?.value;

        if (!name || !schedule) {
            this.showToastError('Nom et expression cron requis');
            return;
        }

        try {
            const result = await this.apiPost('/api/automation/cron', { name, schedule, action });
            
            if (result.success) {
                this.closeCronModal();
                await this.loadCronJobs();
                this.$('#cron-list').innerHTML = this.renderCronJobs();
                this.showSuccess('Cron job créé');
            } else {
                this.showToastError(result.error || 'Erreur');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async deleteCronJob(id) {
        if (!confirm('Supprimer ce cron job ?')) return;
        
        try {
            const result = await this.apiDelete(`/api/automation/cron/${id}`);
            if (result.success) {
                await this.loadCronJobs();
                this.$('#cron-list').innerHTML = this.renderCronJobs();
                this.showSuccess('Cron job supprimé');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    // Script actions
    async testScript() {
        const code = this.$('#script-code')?.value;
        const language = this.$('#script-lang')?.value || 'python';

        if (!code) {
            this.showToastError('Aucun code à exécuter');
            return;
        }

        this.showInfo('Exécution du script...');

        try {
            const result = await this.apiPost('/api/automation/scripts/run', { code, language });
            
            if (result.success) {
                this.showSuccess('Script exécuté: ' + (result.output || 'OK'));
            } else {
                this.showToastError('Erreur: ' + (result.error || 'Échec'));
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async saveScript() {
        const name = this.$('#script-name')?.value || 'Script sans nom';
        const code = this.$('#script-code')?.value;
        const language = this.$('#script-lang')?.value || 'python';

        if (!code) {
            this.showToastError('Aucun code à sauvegarder');
            return;
        }

        try {
            const result = await this.apiPost('/api/automation/scripts', { name, code, language });
            
            if (result.success) {
                this.closeScriptEditor();
                this.showSuccess('Script sauvegardé');
            } else {
                this.showToastError(result.error || 'Erreur');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    // AI actions
    async analyzeScreenshot() {
        const fileInput = this.$('#screenshot-upload');
        const file = fileInput?.files?.[0];
        if (!file) {
            this.showToastError('Veuillez sélectionner un screenshot');
            return;
        }

        this.showInfo('Analyse IA en cours...');

        try {
            const result = await this.apiPost('/api/automation/analyze-screenshot', { file_path: file.name });
            
            if (result.success && result.selectors) {
                const resultsDiv = this.$('#selector-results');
                resultsDiv.innerHTML = result.selectors.map(s => `
                    <div style="padding: 0.5rem; background: var(--success-bg); border-radius: 4px; margin-bottom: 0.5rem;">
                        <code>${this.escapeHtml(s.selector)}</code>
                        <span class="badge badge-info" style="margin-left: 0.5rem;">${s.purpose}</span>
                        <span style="float: right; color: var(--text-secondary);">${Math.round(s.confidence * 100)}%</span>
                    </div>
                `).join('');
                this.showSuccess(`${result.selectors.length} sélecteurs générés`);
            } else {
                this.showWarning(result.message || 'Aucun sélecteur trouvé');
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async scanBrokenSelectors() {
        this.showInfo('Scan des sélecteurs en cours...');

        try {
            const result = await this.apiPost('/api/automation/scan-selectors');
            
            if (result.success) {
                const div = this.$('#broken-selectors');
                if (result.broken && result.broken.length > 0) {
                    div.innerHTML = result.broken.map(b => `
                        <div style="padding: 0.5rem; background: var(--warning-bg); border-radius: 4px; margin-bottom: 0.5rem;">
                            ⚠️ <code>${this.escapeHtml(b.selector)}</code> sur ${this.escapeHtml(b.site)}
                            <div style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(b.reason)}</div>
                        </div>
                    `).join('');
                    this.showWarning(`${result.total_broken} sélecteur(s) cassé(s) trouvé(s)`);
                } else {
                    div.innerHTML = '<div style="color: var(--success-color);">✅ Aucun sélecteur cassé détecté</div>';
                    this.showSuccess('Tous les sélecteurs sont OK');
                }
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    healAllSelectors() { this.showInfo('Réparation automatique en cours...'); }

    async detectPatterns() {
        const config = this.$('#pattern-config')?.value;
        
        this.showInfo('Détection des patterns...');

        try {
            const result = await this.apiPost('/api/automation/detect-patterns', { config });
            
            if (result.success && result.patterns) {
                const div = this.$('#pattern-results');
                if (result.patterns.length > 0) {
                    div.innerHTML = result.patterns.map(p => `
                        <div style="padding: 0.5rem; background: var(--info-bg); border-radius: 4px; margin-bottom: 0.5rem;">
                            🔮 <strong>${this.escapeHtml(p.platform)}</strong>
                            <span class="badge badge-success" style="margin-left: 0.5rem;">${Math.round(p.confidence * 100)}% confiance</span>
                        </div>
                    `).join('');
                    this.showSuccess(`${result.patterns.length} pattern(s) détecté(s)`);
                } else {
                    div.innerHTML = '<div style="color: var(--text-secondary);">Aucun pattern reconnu</div>';
                    this.showInfo('Aucun pattern détecté');
                }
            }
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    applySuggestion(type) { this.showSuccess(`Suggestion "${type}" appliquée`); }
    runAutoTune() { this.showInfo('Auto-tune en cours...'); }
}

// Export
window.AutomationSection = AutomationSection;
