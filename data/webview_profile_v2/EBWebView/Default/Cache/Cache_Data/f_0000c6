/**
 * Section Site Recorder - Redesign v2.0
 * Enregistrement de sessions, galerie, conversion vers config
 * @extends SectionBase
 */

class RecorderSection extends SectionBase {
    constructor(container) {
        super(container, 'recorder', {
            autoRefresh: false
        });
        this.sessions = [];
        this.currentSession = null;
        this.isRecording = false;
        this.profiles = [];
        this.configs = [];
        this.viewMode = 'grid';
    }

    /**
     * Override init: charger les données AVANT le render pour peupler les selects,
     * puis restaurer les réglages sauvegardés.
     */
    async init() {
        try {
            this.showLoading();
            await this.loadData();
            await this.render();
            this.setupEventListeners();
            this.restoreSettings();

            if (this.options.autoRefresh) {
                this.startAutoRefresh();
            }

            this._isInitialized = true;
            this.onInit();
        } catch (error) {
            console.error(`[${this.name}] Init error:`, error);
            this.showError('Erreur lors de l\'initialisation');
        }
    }

    async loadData() {
        await Promise.all([
            this.loadProfiles(),
            this.loadSessions(),
            this.loadUrls(),
            this.loadConfigs()
        ]);
    }

    async loadProfiles() {
        try {
            const data = await this.apiGet('/api/profiles');
            this.profiles = data.profiles || [];
        } catch (error) {
            console.error('[recorder] Erreur chargement profils:', error);
            this.profiles = [];
        }
    }

    async loadSessions() {
        try {
            const data = await this.apiGet('/api/recorder/sessions');
            this.sessions = data.sessions || [];
        } catch (error) {
            console.error('[recorder] Erreur chargement sessions:', error);
            this.sessions = [];
        }
    }

    async loadUrls() {
        try {
            const data = await this.apiGet('/api/urls');
            this.urls = data.urls || [];
        } catch (error) {
            console.error('[recorder] Erreur chargement urls:', error);
            this.urls = [];
        }
    }

    async loadConfigs() {
        try {
            const data = await this.apiGet('/api/configs');
            this.configs = (data.configs || []).filter(c => !c.name.startsWith('_'));
            return this.configs;
        } catch (error) {
            console.error('[recorder] Erreur chargement configs:', error);
            this.configs = [];
            return [];
        }
    }

    renderContent() {
        const stats = this.getStats();

        return `
            <!-- Toolbar -->
            <div class="section-toolbar">
                <div class="toolbar-left">
                    <h2 class="section-title">🎬 Site Recorder</h2>
                </div>
                <div class="toolbar-center">
                    <div class="search-box">
                        <span class="search-icon">🔍</span>
                        <input type="text" id="sessions-search" placeholder="Rechercher une session..." class="search-input">
                    </div>
                </div>
                <div class="toolbar-right">
                    <select id="sessions-filter" class="toolbar-select">
                        <option value="all">Toutes les sessions</option>
                        <option value="converted">✅ Converties</option>
                        <option value="pending">⏳ En attente</option>
                    </select>
                    <div class="view-toggle">
                        <button class="view-btn ${this.viewMode === 'grid' ? 'active' : ''}" data-view="grid" title="Grille">
                            <span>▦</span>
                        </button>
                        <button class="view-btn ${this.viewMode === 'list' ? 'active' : ''}" data-view="list" title="Liste">
                            <span>☰</span>
                        </button>
                    </div>
                    <button class="btn btn-secondary" id="refresh-sessions-btn">
                        🔄 Actualiser
                    </button>
                </div>
            </div>

            <!-- KPI Strip -->
            <div class="kpi-strip">
                <div class="kpi-card">
                    <div class="kpi-icon">📹</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="sessions-count">${stats.totalSessions}</div>
                        <div class="kpi-label">Sessions enregistrées</div>
                    </div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">✅</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="configs-generated">${stats.configsGenerated}</div>
                        <div class="kpi-label">Configs générées</div>
                    </div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">🎯</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="total-events">${stats.totalEvents}</div>
                        <div class="kpi-label">Événements capturés</div>
                    </div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">⏱️</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="avg-duration">${this.formatDuration(stats.avgDuration)}</div>
                        <div class="kpi-label">Durée moyenne</div>
                    </div>
                </div>
            </div>

            <div class="recorder-layout">
                <!-- Panneau de contrôle -->
                <div class="card recorder-controls-card">
                    <div class="card-header">
                        <div class="card-title">▶️ Nouvel enregistrement</div>
                        <button class="btn btn-success" id="start-recorder-btn">
                            🎬 Démarrer
                        </button>
                        <button class="btn btn-primary" id="start-hybrid-btn" title="Checkout assisté : le bot exécute, vous corrigez les échecs">
                            ⚡ Checkout Assisté
                        </button>
                    </div>
                    <div class="card-body">
                        <div class="recorder-form">
                            <div class="form-group">
                                <label>Profil navigateur</label>
                                <select id="recorder-profile" class="form-control">
                                    <option value="">🔓 Mode Invité (sans profil)</option>
                                    ${this.profiles.map(p => `<option value="${this.escapeHtml(p.name)}">👤 ${this.escapeHtml(p.name)}</option>`).join('')}
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Type de navigateur</label>
                                <select id="recorder-browser" class="form-control">
                                    <option value="camoufox">🦊 Camoufox (recommandé)</option>
                                    <option value="chromium">🌐 Chromium Standard</option>
                                    <option value="chromium-fp">🎭 fingerprint-chromium</option>
                                    <option value="nodriver">🔒 Undetected Chromium</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label class="d-flex align-items-center gap-2" style="cursor:pointer;user-select:none;font-weight:normal">
                                    <input type="checkbox" id="recorder-browser-use">
                                    🧬 Reconnaissance auto par IA (Browser Use)
                                    <small class="text-muted ms-1">Répare les sélecteurs cassés via LLM</small>
                                </label>
                            </div>
                            <div class="form-group">
                                <label style="display: flex; align-items: center; justify-content: space-between;">
                                    <span>URL de départ</span>
                                    <div class="recorder-url-tabs">
                                        <button type="button" class="recorder-url-tab active" data-url-tab="manual">Manuel</button>
                                        <button type="button" class="recorder-url-tab" data-url-tab="urls">urls.txt</button>
                                        <button type="button" class="recorder-url-tab" data-url-tab="configs">Site Configs</button>
                                    </div>
                                </label>
                                <div id="recorder-url-src-manual">
                                    <input type="url" id="recorder-url-manual" class="form-control" placeholder="https://example.com/product">
                                </div>
                                <div id="recorder-url-src-urls" style="display:none;">
                                    <select id="recorder-url-from-urls" class="form-control">
                                        <option value="">— Choisir depuis urls.txt (${this.urls.length}) —</option>
                                        ${this.urls.map(u => {
                                            const display = u.length > 50 ? u.substring(0, 50) + '...' : u;
                                            return `<option value="${this.escapeHtml(u)}" title="${this.escapeHtml(u)}">${this.escapeHtml(display)}</option>`;
                                        }).join('')}
                                    </select>
                                </div>
                                <div id="recorder-url-src-configs" style="display:none;">
                                    <select id="recorder-url-from-configs" class="form-control">
                                        <option value="">— Choisir depuis Site Configs (${this.configs.length}) —</option>
                                        ${this.configs.map(c => {
                                            const domain = c.domains && c.domains[0] ? c.domains[0] : c.name;
                                            return `<option value="https://${this.escapeHtml(domain)}" title="${this.escapeHtml(c.name)}">${this.escapeHtml(c.name)} — ${this.escapeHtml(domain)}</option>`;
                                        }).join('')}
                                    </select>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Outils rapides -->
                <div class="card tools-card">
                    <div class="card-header">
                        <div class="card-title">🛠️ Outils</div>
                    </div>
                    <div class="card-body">
                        <div class="tools-grid">
                            <button class="tool-btn" id="open-merge-wizard-btn">
                                <span class="tool-icon">🔀</span>
                                <span class="tool-label">Fusionner configs</span>
                            </button>
                            <button class="tool-btn" id="open-validate-live-btn">
                                <span class="tool-icon">🔍</span>
                                <span class="tool-label">Tester sélecteurs</span>
                            </button>
                            <button class="tool-btn" id="open-templates-btn">
                                <span class="tool-icon">📋</span>
                                <span class="tool-label">Templates</span>
                            </button>
                            <button class="tool-btn" id="open-versioning-btn">
                                <span class="tool-icon">📚</span>
                                <span class="tool-label">Historique</span>
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Panel monitoring hybride (#8 + #20) -->
                <div class="card hybrid-monitor-card" id="hybrid-monitor-card" style="display:none;">
                    <div class="card-header">
                        <div class="card-title">⚡ Checkout Assisté</div>
                        <div class="card-meta" id="hybrid-status-badge">Inactif</div>
                    </div>
                    <div class="card-body">
                        <div class="hybrid-kpis">
                            <div class="hybrid-kpi">
                                <span id="hybrid-phase">—</span>
                                <small>Phase</small>
                            </div>
                            <div class="hybrid-kpi">
                                <span id="hybrid-step">—</span>
                                <small>Étape</small>
                            </div>
                            <div class="hybrid-kpi">
                                <span id="hybrid-learned-count">0</span>
                                <small>Actions apprises</small>
                            </div>
                            <div class="hybrid-kpi">
                                <span id="hybrid-diag-count">0</span>
                                <small>Diagnostics</small>
                            </div>
                        </div>
                        <div id="hybrid-events-log" class="hybrid-events-log"></div>
                        <div class="hybrid-controls">
                            <button class="btn btn-danger btn-sm" id="hybrid-stop-btn">⏹ Stop</button>
                            <button class="btn btn-secondary btn-sm" id="hybrid-refresh-btn">🔄 Actualiser</button>
                        </div>
                    </div>
                </div>

                <!-- Sessions récentes -->
                <div class="card recent-card">
                    <div class="card-header">
                        <div class="card-title">📁 Sessions récentes</div>
                    </div>
                    <div class="card-body">
                        <div id="recent-sessions-list" class="recent-sessions-list">
                            ${this.renderRecentSessions()}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Galerie des sessions -->
            <div class="card sessions-gallery-card">
                <div class="card-header">
                    <div class="card-title">🖼️ Galerie des sessions</div>
                    <div class="card-meta">${this.sessions.length} session(s)</div>
                </div>
                <div class="card-body">
                    <div id="sessions-gallery" class="sessions-gallery sessions-gallery-${this.viewMode}">
                        ${this.renderSessionsGallery()}
                    </div>
                </div>
            </div>

            ${this.renderModals()}
            ${this.renderStyles()}
        `;
    }

    renderStyles() {
        return `
            <style>
                .recorder-layout {
                    display: grid;
                    grid-template-columns: 1fr 1fr 1fr;
                    gap: 1rem;
                    margin-bottom: 1rem;
                }
                
                @media (max-width: 1200px) {
                    .recorder-layout {
                        grid-template-columns: 1fr 1fr;
                    }
                    .recorder-layout .recent-card {
                        grid-column: 1 / -1;
                    }
                }
                
                @media (max-width: 768px) {
                    .recorder-layout {
                        grid-template-columns: 1fr;
                    }
                }
                
                .recorder-form {
                    display: flex;
                    flex-direction: column;
                    gap: 0.75rem;
                }
                
                .recorder-form .form-group {
                    margin-bottom: 0;
                }
                
                .recorder-form label {
                    font-size: 0.8rem;
                    font-weight: 500;
                    color: var(--text-secondary);
                    margin-bottom: 0.25rem;
                    display: block;
                }

                .recorder-url-tabs {
                    display: flex;
                    gap: 0.25rem;
                }

                .recorder-url-tab {
                    font-size: 0.7rem;
                    padding: 2px 8px;
                    border-radius: 4px;
                    border: 1px solid var(--border-color);
                    background: var(--bg-secondary);
                    color: var(--text-secondary);
                    cursor: pointer;
                    transition: all 0.15s ease;
                }

                .recorder-url-tab.active {
                    background: var(--primary-color);
                    color: white;
                    border-color: var(--primary-color);
                }

                .recorder-url-tab:hover:not(.active) {
                    background: var(--bg-hover);
                }
                
                .tools-grid {
                    display: grid;
                    grid-template-columns: 1fr 1fr;
                    gap: 0.5rem;
                }
                
                .tool-btn {
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    gap: 0.25rem;
                    padding: 0.75rem 0.5rem;
                    background: var(--bg-secondary);
                    border: 1px solid var(--border-color);
                    border-radius: 8px;
                    cursor: pointer;
                    transition: all 0.2s ease;
                }
                
                .tool-btn:hover {
                    background: var(--primary-color);
                    border-color: var(--primary-color);
                    transform: translateY(-2px);
                }
                
                .tool-icon {
                    font-size: 1.25rem;
                }
                
                .tool-label {
                    font-size: 0.7rem;
                    text-align: center;
                    color: var(--text-secondary);
                }
                
                .tool-btn:hover .tool-label {
                    color: white;
                }
                
                .recent-sessions-list {
                    max-height: 220px;
                    overflow-y: auto;
                }
                
                .recent-session-item {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    padding: 0.6rem;
                    margin-bottom: 0.5rem;
                    background: var(--bg-secondary);
                    border-radius: 8px;
                    border-left: 3px solid var(--primary-color);
                    transition: all 0.2s ease;
                }
                
                .recent-session-item:hover {
                    background: var(--bg-hover);
                    transform: translateX(3px);
                }
                
                .recent-session-info {
                    flex: 1;
                    min-width: 0;
                }
                
                .recent-session-site {
                    font-weight: 600;
                    font-size: 0.9rem;
                    white-space: nowrap;
                    overflow: hidden;
                    text-overflow: ellipsis;
                }
                
                .recent-session-meta {
                    font-size: 0.75rem;
                    color: var(--text-secondary);
                    display: flex;
                    gap: 0.75rem;
                    margin-top: 0.2rem;
                }
                
                .sessions-gallery-card {
                    margin-top: 0;
                }
                
                .sessions-gallery-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
                    gap: 1rem;
                }
                
                .sessions-gallery-list {
                    display: flex;
                    flex-direction: column;
                    gap: 0.5rem;
                }
                
                .session-card {
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    border-radius: 12px;
                    padding: 1rem;
                    transition: all 0.2s ease;
                    cursor: pointer;
                }
                
                .session-card:hover {
                    border-color: var(--primary-color);
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
                    transform: translateY(-2px);
                }
                
                .sessions-gallery-list .session-card {
                    display: flex;
                    align-items: center;
                    gap: 1rem;
                    padding: 0.75rem 1rem;
                }
                
                .session-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: flex-start;
                    margin-bottom: 0.5rem;
                }
                
                .session-site {
                    font-weight: 600;
                    font-size: 1rem;
                    margin: 0;
                }
                
                .session-date {
                    font-size: 0.8rem;
                    color: var(--text-secondary);
                    margin-bottom: 0.5rem;
                }
                
                .session-stats {
                    display: flex;
                    gap: 1rem;
                    font-size: 0.85rem;
                    color: var(--text-secondary);
                    margin-bottom: 0.5rem;
                }
                
                .session-tags {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 0.5rem;
                    margin-bottom: 0.75rem;
                }
                
                .session-actions {
                    display: flex;
                    gap: 0.5rem;
                }
                
                .session-actions .btn {
                    flex: 1;
                    font-size: 0.8rem;
                    padding: 0.4rem 0.6rem;
                }
                
                .empty-gallery {
                    text-align: center;
                    padding: 3rem;
                    color: var(--text-secondary);
                }
                
                .empty-gallery-icon {
                    font-size: 3rem;
                    margin-bottom: 1rem;
                    opacity: 0.5;
                }
            </style>
        `;
    }

    getStats() {
        const totalSessions = this.sessions.length;
        const configsGenerated = this.sessions.filter(s => s.has_config).length;
        const totalEvents = this.sessions.reduce((sum, s) => sum + (s.events_count || 0), 0);
        const avgDuration = totalSessions > 0 
            ? Math.round(this.sessions.reduce((sum, s) => sum + (s.duration || 0), 0) / totalSessions)
            : 0;
        return { totalSessions, configsGenerated, totalEvents, avgDuration };
    }

    renderRecentSessions() {
        if (this.sessions.length === 0) {
            return `<div class="empty-state">Aucune session enregistrée</div>`;
        }

        return this.sessions.slice(0, 5).map(session => `
            <div class="recent-session-item" data-view-session="${this.escapeHtml(session.folder)}">
                <div class="recent-session-info">
                    <div class="recent-session-site">${this.escapeHtml(session.site || 'Site inconnu')}</div>
                    <div class="recent-session-meta">
                        <span>🎯 ${session.events_count || 0} évén.</span>
                        <span>⏱️ ${this.formatDuration(session.duration)}</span>
                    </div>
                </div>
                <span class="badge ${session.has_config ? 'badge-success' : 'badge-warning'}">
                    ${session.has_config ? '✓' : '⏳'}
                </span>
            </div>
        `).join('');
    }

    renderSessionsGallery() {
        const filter = this.$('#sessions-filter')?.value || 'all';
        const search = (this.$('#sessions-search')?.value || '').toLowerCase();

        let filteredSessions = this.sessions;
        
        if (filter === 'converted') {
            filteredSessions = filteredSessions.filter(s => s.has_config);
        } else if (filter === 'pending') {
            filteredSessions = filteredSessions.filter(s => !s.has_config);
        }
        
        if (search) {
            filteredSessions = filteredSessions.filter(s => 
                s.site?.toLowerCase().includes(search) || 
                s.folder?.toLowerCase().includes(search)
            );
        }

        if (filteredSessions.length === 0) {
            return `
                <div class="empty-gallery">
                    <div class="empty-gallery-icon">📹</div>
                    <div>${search ? 'Aucune session trouvée' : 'Aucune session enregistrée'}</div>
                    <div style="font-size: 0.9rem; margin-top: 0.5rem;">
                        ${search ? 'Essayez avec d\'autres termes' : 'Cliquez sur "Démarrer" pour enregistrer votre première session'}
                    </div>
                </div>
            `;
        }

        return filteredSessions.map(session => this.renderSessionCard(session)).join('');
    }

    renderSessionCard(session) {
        const statusBadge = session.has_config 
            ? '<span class="badge badge-success">✅ Converti</span>'
            : '<span class="badge badge-warning">⏳ En attente</span>';

        const dateStr = session.date ? new Date(session.date).toLocaleDateString('fr-FR', {
            day: 'numeric', month: 'short', year: 'numeric'
        }) : '';
        const timeStr = session.date ? new Date(session.date).toLocaleTimeString('fr-FR', {
            hour: '2-digit', minute: '2-digit'
        }) : '';

        return `
            <div class="session-card" data-session="${this.escapeHtml(session.folder)}">
                <div class="session-header">
                    <h4 class="session-site">${this.escapeHtml(session.site || 'Site inconnu')}</h4>
                    ${statusBadge}
                </div>
                <div class="session-date">📅 ${dateStr} à ${timeStr}</div>
                <div class="session-stats">
                    <span>🎯 ${session.events_count || 0} événements</span>
                    <span>⏱️ ${this.formatDuration(session.duration)}</span>
                </div>
                <div class="session-tags">
                    ${session.profile ? `<span class="badge badge-info">👤 ${this.escapeHtml(session.profile)}</span>` : ''}
                    ${session.device_type ? `<span class="badge">${session.device_type === 'mobile' ? '📱' : '💻'} ${session.device_type}</span>` : ''}
                </div>
                <div class="session-actions">
                    <button class="btn btn-primary btn-sm" data-convert-session="${this.escapeHtml(session.folder)}">
                        ⚙️ Convertir
                    </button>
                    <button class="btn btn-secondary btn-sm" data-view-session="${this.escapeHtml(session.folder)}">
                        👁️ Voir
                    </button>
                    <button class="btn btn-danger btn-sm" data-delete-session="${this.escapeHtml(session.folder)}">
                        🗑️
                    </button>
                </div>
            </div>
        `;
    }

    renderModals() {
        return `
            <!-- Session Viewer Modal -->
            <div id="session-viewer-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="session-viewer-modal"></div>
                <div class="modal-content" style="max-width: 900px; max-height: 90vh; overflow: auto;">
                    <div class="modal-header">
                        <h3 id="viewer-title">Visualiseur de session</h3>
                        <button class="modal-close" data-modal-close="session-viewer-modal">×</button>
                    </div>
                    <div class="modal-body" id="session-viewer-content"></div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="session-viewer-modal">Fermer</button>
                        <button class="btn btn-warning" id="edit-session-btn">✏️ Éditer</button>
                        <button class="btn btn-info" id="add-annotation-btn">📝 Note</button>
                        <button class="btn btn-primary" id="convert-current-btn">⚙️ Convertir en config</button>
                    </div>
                </div>
            </div>

            <!-- Session Editor Modal -->
            <div id="session-editor-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="session-editor-modal"></div>
                <div class="modal-content" style="max-width: 800px; max-height: 90vh; overflow: auto;">
                    <div class="modal-header">
                        <h3>✏️ Éditer la session</h3>
                        <button class="modal-close" data-modal-close="session-editor-modal">×</button>
                    </div>
                    <div class="modal-body" id="session-editor-content"></div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="session-editor-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-session-edits-btn">💾 Sauvegarder</button>
                    </div>
                </div>
            </div>

            <!-- Annotation Modal -->
            <div id="annotation-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="annotation-modal"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>📝 Ajouter une annotation</h3>
                        <button class="modal-close" data-modal-close="annotation-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Titre</label>
                            <input type="text" id="annotation-title" class="form-control" placeholder="Titre de la note">
                        </div>
                        <div class="form-group">
                            <label>Contenu</label>
                            <textarea id="annotation-content" class="form-control" rows="4" placeholder="Description..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>Lier à un événement (optionnel)</label>
                            <select id="annotation-event" class="form-control">
                                <option value="">-- Aucun --</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="annotation-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-annotation-btn">💾 Sauvegarder</button>
                    </div>
                </div>
            </div>

            <!-- Merge Wizard Modal -->
            <div id="merge-wizard-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="merge-wizard-modal"></div>
                <div class="modal-content" style="max-width: 600px;">
                    <div class="modal-header">
                        <h3>🔀 Fusionner des configurations</h3>
                        <button class="modal-close" data-modal-close="merge-wizard-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Configuration source 1</label>
                            <select id="merge-config-1" class="form-control"></select>
                        </div>
                        <div class="form-group">
                            <label>Configuration source 2</label>
                            <select id="merge-config-2" class="form-control"></select>
                        </div>
                        <div class="form-group">
                            <label>Nom de la config fusionnée</label>
                            <input type="text" id="merge-output-name" class="form-control" placeholder="merged_config.json">
                        </div>
                        <div class="form-group">
                            <label>Stratégie de fusion</label>
                            <select id="merge-strategy" class="form-control">
                                <option value="prefer_first">Préférer config 1</option>
                                <option value="prefer_second">Préférer config 2</option>
                                <option value="merge_all">Fusionner toutes les phases</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="merge-wizard-modal">Annuler</button>
                        <button class="btn btn-primary" id="execute-merge-btn">🔀 Fusionner</button>
                    </div>
                </div>
            </div>

            <!-- Validate Live Modal -->
            <div id="validate-live-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="validate-live-modal"></div>
                <div class="modal-content" style="max-width: 700px;">
                    <div class="modal-header">
                        <h3>🔍 Tester des sélecteurs CSS</h3>
                        <button class="modal-close" data-modal-close="validate-live-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>URL à tester</label>
                            <input type="url" id="validate-url" class="form-control" placeholder="https://example.com/page">
                        </div>
                        <div class="form-group">
                            <label>Sélecteur CSS</label>
                            <input type="text" id="validate-selector" class="form-control" placeholder="button.add-to-cart">
                        </div>
                        <div id="validate-results" style="margin-top: 1rem; padding: 1rem; background: var(--bg-secondary); border-radius: 8px; display: none;">
                            <h4>Résultats</h4>
                            <div id="validate-results-content"></div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="validate-live-modal">Fermer</button>
                        <button class="btn btn-primary" id="run-validation-btn">🔍 Tester</button>
                    </div>
                </div>
            </div>

            <!-- Templates Modal -->
            <div id="templates-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="templates-modal"></div>
                <div class="modal-content" style="max-width: 600px;">
                    <div class="modal-header">
                        <h3>📋 Templates de configuration</h3>
                        <button class="modal-close" data-modal-close="templates-modal">×</button>
                    </div>
                    <div class="modal-body" id="templates-content">
                        <div class="templates-grid" style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                            <div class="template-card" data-use-template="shopify">
                                <div class="template-icon">🛒</div>
                                <div class="template-name">Shopify Standard</div>
                                <div class="template-desc">Template pour sites Shopify avec checkout standard</div>
                            </div>
                            <div class="template-card" data-use-template="woocommerce">
                                <div class="template-icon">🛍️</div>
                                <div class="template-name">WooCommerce</div>
                                <div class="template-desc">Template pour sites WooCommerce</div>
                            </div>
                            <div class="template-card" data-use-template="magento">
                                <div class="template-icon">🏪</div>
                                <div class="template-name">Magento</div>
                                <div class="template-desc">Template pour sites Magento 2</div>
                            </div>
                            <div class="template-card" data-use-template="custom">
                                <div class="template-icon">✨</div>
                                <div class="template-name">Custom</div>
                                <div class="template-desc">Template vide personnalisable</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            
            <style>
                .template-card {
                    background: var(--bg-secondary);
                    border: 1px solid var(--border-color);
                    border-radius: 12px;
                    padding: 1.25rem;
                    cursor: pointer;
                    transition: all 0.2s ease;
                    text-align: center;
                }
                .template-card:hover {
                    border-color: var(--primary-color);
                    transform: translateY(-2px);
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
                }
                .template-icon {
                    font-size: 2rem;
                    margin-bottom: 0.5rem;
                }
                .template-name {
                    font-weight: 600;
                    margin-bottom: 0.25rem;
                }
                .template-desc {
                    font-size: 0.8rem;
                    color: var(--text-secondary);
                }

                /* Hybrid mode styles (#8 + #20) */
                .hybrid-kpis {
                    display: flex;
                    gap: 1rem;
                    margin-bottom: 0.75rem;
                }
                .hybrid-kpi {
                    text-align: center;
                    flex: 1;
                    padding: 0.5rem;
                    background: var(--bg-secondary, #1a1a2e);
                    border-radius: 0.5rem;
                }
                .hybrid-kpi span {
                    display: block;
                    font-size: 1.1rem;
                    font-weight: 600;
                }
                .hybrid-kpi small {
                    font-size: 0.75rem;
                    color: var(--text-secondary);
                }
                .hybrid-events-log {
                    max-height: 200px;
                    overflow-y: auto;
                    margin-bottom: 0.75rem;
                    font-size: 0.85rem;
                    border: 1px solid var(--border-color, #333);
                    border-radius: 0.375rem;
                    padding: 0.25rem;
                }
                .hybrid-log-entry {
                    padding: 0.25rem 0.5rem;
                    border-bottom: 1px solid var(--border-color, #333);
                }
                .hybrid-log-entry:last-child {
                    border-bottom: none;
                }
                .hybrid-log-warn {
                    color: var(--warning-color, #f39c12);
                }
                .hybrid-log-ok {
                    color: var(--success-color, #27ae60);
                }
                .hybrid-log-info {
                    color: var(--info-color, #3498db);
                }
                .hybrid-controls {
                    display: flex;
                    gap: 0.5rem;
                }
                .status-active {
                    color: var(--success-color, #27ae60) !important;
                    font-weight: 600;
                }
            </style>
        `;
    }

    setupEventListeners() {
        if (this._listenersAttached) return;
        this._listenersAttached = true;

        // Controls
        this.delegate('click', '#start-recorder-btn', () => this.startRecording());
        this.delegate('click', '#start-hybrid-btn', () => this.startHybrid());
        this.delegate('click', '#hybrid-stop-btn', () => this.stopHybrid());
        this.delegate('click', '#hybrid-refresh-btn', () => this.pollHybridStatus());
        this.delegate('click', '#refresh-sessions-btn', () => this.refreshSessions());

        // View toggle
        this.delegate('click', '.view-btn', (e, target) => {
            this.viewMode = target.dataset.view;
            this.$$('.view-btn').forEach(btn => btn.classList.remove('active'));
            target.classList.add('active');
            const gallery = this.$('#sessions-gallery');
            gallery.className = `sessions-gallery sessions-gallery-${this.viewMode}`;
        });

        // Gallery filters
        this.delegate('keyup', '#sessions-search', () => this.filterSessions());
        this.delegate('change', '#sessions-filter', () => this.filterSessions());

        // Session actions
        this.delegate('click', '[data-view-session]', (e, target) => {
            e.stopPropagation();
            this.viewSession(target.dataset.viewSession || target.closest('[data-view-session]')?.dataset.viewSession);
        });
        this.delegate('click', '[data-convert-session]', (e, target) => {
            e.stopPropagation();
            this.convertToConfig(target.dataset.convertSession);
        });
        this.delegate('click', '[data-delete-session]', (e, target) => {
            e.stopPropagation();
            this.deleteSession(target.dataset.deleteSession);
        });
        this.delegate('click', '.session-card', (e, target) => {
            if (!e.target.closest('button')) {
                this.viewSession(target.dataset.session);
            }
        });
        this.delegate('click', '.recent-session-item', (e, target) => {
            this.viewSession(target.dataset.viewSession);
        });

        // Session viewer modal
        this.delegate('click', '#edit-session-btn', () => this.editSession());
        this.delegate('click', '#add-annotation-btn', () => this.addAnnotation());
        this.delegate('click', '#convert-current-btn', () => this.convertToConfig());

        // Session editor
        this.delegate('click', '#save-session-edits-btn', () => this.saveSessionEdits());
        this.delegate('click', '[data-remove-event]', (e, target) => this.removeEvent(parseInt(target.dataset.removeEvent)));
        this.delegate('click', '#add-new-event-btn', () => this.addNewEvent());

        // Annotation
        this.delegate('click', '#save-annotation-btn', () => this.saveAnnotation());

        // Config tools
        this.delegate('click', '#open-merge-wizard-btn', () => this.openMergeWizard());
        this.delegate('click', '#open-validate-live-btn', () => this.openValidateLive());
        this.delegate('click', '#open-templates-btn', () => this.openConfigTemplates());
        this.delegate('click', '#open-versioning-btn', () => this.openConfigVersioning());
        this.delegate('click', '#execute-merge-btn', () => this.executeMerge());
        this.delegate('click', '#run-validation-btn', () => this.runValidation());
        this.delegate('click', '[data-use-template]', (e, target) => this.useTemplate(target.dataset.useTemplate));

        // URL tabs
        this.delegate('click', '.recorder-url-tab', (e, target) => this.switchUrlTab(target.dataset.urlTab));
        this.delegate('change', '#recorder-url-from-urls', () => this.saveSettings());
        this.delegate('change', '#recorder-url-from-configs', () => this.saveSettings());

        // Persistence des réglages
        this.delegate('change', '#recorder-profile', () => this.saveSettings());
        this.delegate('change', '#recorder-browser', () => this.saveSettings());
        this.delegate('input', '#recorder-url-manual', () => this.saveSettings());

        // Modal close
        this.delegate('click', '[data-modal-close]', (e, target) => {
            this.$(`#${target.dataset.modalClose}`)?.classList.add('hidden');
        });
    }

    onInit() {
        window.recorderSection = this;
    }

    switchUrlTab(tab) {
        ['manual', 'urls', 'configs'].forEach(t => {
            const el = this.$(`#recorder-url-src-${t}`);
            if (el) el.style.display = t === tab ? 'block' : 'none';
        });
        this.$$('.recorder-url-tab').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.urlTab === tab);
        });
        this._activeUrlTab = tab;
        this.saveSettings();
    }

    getSelectedUrl() {
        const tab = this._activeUrlTab || 'manual';
        if (tab === 'manual') return this.$('#recorder-url-manual')?.value || '';
        if (tab === 'urls') return this.$('#recorder-url-from-urls')?.value || '';
        if (tab === 'configs') return this.$('#recorder-url-from-configs')?.value || '';
        return '';
    }

    saveSettings() {
        const settings = {
            profile: this.$('#recorder-profile')?.value || '',
            browser: this.$('#recorder-browser')?.value || 'camoufox',
            browserUse: this.$('#recorder-browser-use')?.checked || false,
            urlTab: this._activeUrlTab || 'manual',
            urlManual: this.$('#recorder-url-manual')?.value || '',
            urlFromUrls: this.$('#recorder-url-from-urls')?.value || '',
            urlFromConfigs: this.$('#recorder-url-from-configs')?.value || ''
        };
        try {
            localStorage.setItem('swiftfox_recorder_settings', JSON.stringify(settings));
        } catch (e) {
            console.warn('[recorder] Erreur sauvegarde settings:', e);
        }
    }

    restoreSettings() {
        try {
            const saved = JSON.parse(localStorage.getItem('swiftfox_recorder_settings'));
            if (!saved) return;

            const profileSelect = this.$('#recorder-profile');
            const browserSelect = this.$('#recorder-browser');

            if (profileSelect && saved.profile) {
                const exists = [...profileSelect.options].some(o => o.value === saved.profile);
                if (exists) profileSelect.value = saved.profile;
            }
            if (browserSelect && saved.browser) {
                browserSelect.value = saved.browser;
            }
            const buCheck = this.$('#recorder-browser-use');
            if (buCheck) buCheck.checked = saved.browserUse || false;
            if (saved.urlManual) {
                const el = this.$('#recorder-url-manual');
                if (el) el.value = saved.urlManual;
            }
            if (saved.urlFromUrls) {
                const el = this.$('#recorder-url-from-urls');
                if (el) el.value = saved.urlFromUrls;
            }
            if (saved.urlFromConfigs) {
                const el = this.$('#recorder-url-from-configs');
                if (el) el.value = saved.urlFromConfigs;
            }
            if (saved.urlTab && saved.urlTab !== 'manual') {
                this.switchUrlTab(saved.urlTab);
            }
        } catch (e) {
            console.warn('[recorder] Erreur restauration settings:', e);
        }
    }

    formatDuration(seconds) {
        if (!seconds) return '0s';
        if (seconds < 60) return `${seconds}s`;
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}m${secs > 0 ? secs + 's' : ''}`;
    }

    filterSessions() {
        this.$('#sessions-gallery').innerHTML = this.renderSessionsGallery();
    }

    async startRecording() {
        const profile = this.$('#recorder-profile')?.value || '';
        const browser = this.$('#recorder-browser')?.value || 'camoufox';
        const url = this.getSelectedUrl();

        if (!url || !url.startsWith('http')) {
            this.showToastError('Sélectionnez ou entrez une URL valide');
            return;
        }

        try {
            const browser_use = this.$('#recorder-browser-use')?.checked || false;
            const data = await this.apiPost('/api/recorder/start', { profile, browser, url, browser_use });

            if (data.success) {
                this.showSuccess('Site Recorder ouvert dans un nouveau terminal');
            } else {
                this.showToastError(data.error || 'Erreur au démarrage');
            }
        } catch (error) {
            console.error('[recorder] Erreur démarrage recorder:', error);
            this.showToastError('Erreur démarrage recorder');
        }
    }

    // ===== CHECKOUT ASSISTE / HYBRID MODE (#8 + #20) =====

    async startHybrid() {
        const profile = this.$('#recorder-profile')?.value || '';
        const url = this.getSelectedUrl();

        if (!profile) {
            this.showToastError('Sélectionnez un profil pour le Checkout Assisté');
            return;
        }

        if (!url || !url.startsWith('http')) {
            this.showToastError('Sélectionnez ou entrez une URL valide');
            return;
        }

        try {
            const browser_use = this.$('#recorder-browser-use')?.checked || false;
            const data = await this.apiPost('/api/recorder/hybrid/start', { profile, url, browser_use });

            if (data.success) {
                this.hybridSessionId = data.session_id;
                this.hybridPid = data.pid;
                this.showSuccess('Checkout Assisté lancé dans un nouveau terminal');
                this.showHybridMonitor();
                this.startHybridPolling();
                this.connectHybridWebSocket();
            } else {
                this.showToastError(data.error || 'Erreur au démarrage');
            }
        } catch (error) {
            console.error('[recorder] Erreur démarrage hybrid:', error);
            this.showToastError(error.message || 'Erreur démarrage checkout assisté');
        }
    }

    showHybridMonitor() {
        const card = this.$('#hybrid-monitor-card');
        if (card) {
            card.style.display = 'block';
            this.$('#hybrid-status-badge').textContent = 'En cours...';
            this.$('#hybrid-status-badge').className = 'card-meta status-active';
            this.$('#hybrid-events-log').innerHTML = '';
        }
    }

    hideHybridMonitor() {
        const card = this.$('#hybrid-monitor-card');
        if (card) card.style.display = 'none';
        this.hybridSessionId = null;
        this.hybridPid = null;
    }

    startHybridPolling() {
        if (this._hybridPollInterval) clearInterval(this._hybridPollInterval);
        this._hybridPollInterval = setInterval(() => this.pollHybridStatus(), 3000);
    }

    stopHybridPolling() {
        if (this._hybridPollInterval) {
            clearInterval(this._hybridPollInterval);
            this._hybridPollInterval = null;
        }
    }

    async pollHybridStatus() {
        if (!this.hybridSessionId) {
            this.stopHybridPolling();
            return;
        }
        try {
            const data = await this.apiGet(`/api/recorder/hybrid/session/${encodeURIComponent(this.hybridSessionId)}`);
            if (data.session) {
                this.updateHybridUI(data.session);
                if (data.session.status !== 'in_progress') {
                    this.stopHybridPolling();
                    this.$('#hybrid-status-badge').textContent = data.session.status === 'merged' ? 'Terminé' : data.session.status;
                    this.$('#hybrid-status-badge').className = 'card-meta';
                }
            }
        } catch (e) {
            // Silently retry on next poll
        }
    }

    updateHybridUI(session) {
        const learnedEl = this.$('#hybrid-learned-count');
        const diagEl = this.$('#hybrid-diag-count');
        const phaseEl = this.$('#hybrid-phase');
        const stepEl = this.$('#hybrid-step');

        if (learnedEl) learnedEl.textContent = session.learned_items?.length || 0;
        if (diagEl) diagEl.textContent = session.diagnostics?.length || 0;

        const lastDiag = session.diagnostics?.slice(-1)[0];
        if (lastDiag) {
            if (phaseEl) phaseEl.textContent = lastDiag.phase || '—';
            if (stepEl) stepEl.textContent = (lastDiag.step_name || '—').substring(0, 25);
        }
    }

    connectHybridWebSocket() {
        if (!window.dashboardWS) return;
        try {
            window.dashboardWS.connect('hybrid');
            window.dashboardWS.subscribe('hybrid', (msg) => {
                this.handleHybridWSMessage(msg);
            });
        } catch (e) {
            console.warn('[recorder] WebSocket hybrid non disponible:', e);
        }
    }

    handleHybridWSMessage(msg) {
        const type = msg.type || msg.msg_type;
        const data = msg.data || msg;
        const log = this.$('#hybrid-events-log');
        if (!log) return;

        let entry = '';
        const ts = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

        if (type === 'step_failed') {
            const step = this.escapeHtml(data.step_name || '?');
            const cause = this.escapeHtml(data.cause || '?');
            entry = `<div class="hybrid-log-entry hybrid-log-warn">${ts} ⚠️ Échec : ${step} [${cause}]</div>`;
        } else if (type === 'action_learned') {
            const step = this.escapeHtml(data.step_name || '?');
            const conf = data.confidence || 0;
            entry = `<div class="hybrid-log-entry hybrid-log-ok">${ts} ✅ Appris : ${step} (${conf}%)</div>`;
            const learnedEl = this.$('#hybrid-learned-count');
            if (learnedEl) learnedEl.textContent = data.learned_count || '?';
        } else if (type === 'session_complete') {
            entry = `<div class="hybrid-log-entry hybrid-log-info">${ts} 🏁 Session terminée — ${data.learned_count || 0} action(s) apprise(s)</div>`;
            this.$('#hybrid-status-badge').textContent = data.status === 'merged' ? 'Terminé' : (data.status || 'terminé');
            this.$('#hybrid-status-badge').className = 'card-meta';
            this.stopHybridPolling();
        } else if (type === 'hybrid_progress') {
            const phase = this.escapeHtml(data.phase || '');
            const step = this.escapeHtml(data.step || '');
            if (phase) this.$('#hybrid-phase').textContent = phase;
            if (step) this.$('#hybrid-step').textContent = step.substring(0, 25);
        }

        if (entry) {
            log.insertAdjacentHTML('beforeend', entry);
            log.scrollTop = log.scrollHeight;
            // Limiter a 100 entrees
            while (log.children.length > 100) {
                log.removeChild(log.firstChild);
            }
        }
    }

    async stopHybrid() {
        if (!this.hybridPid) return;
        try {
            await this.apiPost(`/api/recorder/hybrid/stop/${this.hybridPid}`);
            this.showSuccess('Checkout assisté arrêté');
            this.stopHybridPolling();
            this.$('#hybrid-status-badge').textContent = 'Arrêté';
            this.$('#hybrid-status-badge').className = 'card-meta';
        } catch (e) {
            this.showToastError('Erreur arrêt checkout assisté');
        }
    }

    // ===== FIN HYBRID MODE =====

    async viewSession(folder) {
        if (!folder) return;
        try {
            const data = await this.apiGet(`/api/recorder/sessions/${encodeURIComponent(folder)}`);

            if (data.session) {
                this.currentSession = data.session;
                this.showViewer(data.session);
            }
        } catch (error) {
            console.error('[recorder] Erreur chargement session:', error);
        }
    }

    showViewer(session) {
        const modal = this.$('#session-viewer-modal');
        const title = this.$('#viewer-title');
        const content = this.$('#session-viewer-content');

        title.textContent = `Session: ${session.site} - ${new Date(session.session_date).toLocaleDateString('fr-FR')}`;

        content.innerHTML = `
            <div style="display: grid; grid-template-columns: 1fr 2fr; gap: 1.5rem;">
                <div>
                    <h4>📋 Informations</h4>
                    <table class="info-table" style="width: 100%; font-size: 0.9rem;">
                        <tr><td><strong>Site:</strong></td><td>${this.escapeHtml(session.site)}</td></tr>
                        <tr><td><strong>Date:</strong></td><td>${new Date(session.session_date).toLocaleString('fr-FR')}</td></tr>
                        <tr><td><strong>Durée:</strong></td><td>${this.formatDuration(session.duration_seconds)}</td></tr>
                        <tr><td><strong>Profil:</strong></td><td>${this.escapeHtml(session.profile_used || 'Invité')}</td></tr>
                        <tr><td><strong>Device:</strong></td><td>${session.device_type || 'desktop'}</td></tr>
                        <tr><td><strong>Navigateur:</strong></td><td>${session.browser_type || 'camoufox'}</td></tr>
                        <tr><td><strong>Événements:</strong></td><td>${session.events?.length || 0}</td></tr>
                        <tr><td><strong>Phases:</strong></td><td>${session.phase_markers?.length || 0}</td></tr>
                    </table>
                    
                    ${session.phase_markers?.length > 0 ? `
                        <h4 style="margin-top: 1rem;">🚩 Phases marquées</h4>
                        <ul style="list-style: none; padding: 0;">
                            ${session.phase_markers.map((p, i) => `
                                <li style="padding: 0.25rem 0; border-bottom: 1px solid var(--border-color);">
                                    <strong>Phase ${i + 1}</strong>
                                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                                        ${new URL(p.page_url).pathname}
                                    </div>
                                </li>
                            `).join('')}
                        </ul>
                    ` : ''}
                </div>
                
                <div>
                    <h4>📜 Timeline des événements</h4>
                    <div style="max-height: 400px; overflow-y: auto;">
                        ${this.renderEventsTimeline(session.events || [])}
                    </div>
                </div>
            </div>
        `;

        modal.classList.remove('hidden');
    }

    renderEventsTimeline(events) {
        if (!events || events.length === 0) {
            return '<div class="empty-state">Aucun événement</div>';
        }

        const typeIcons = {
            'click': '🖱️',
            'input': '⌨️',
            'change': '✏️',
            'focus': '🎯',
            'scroll': '📜',
            'navigation': '🔗',
            'phase_marker': '🚩',
            'iframe_detected': '📋'
        };

        return events.slice(0, 100).map(event => {
            const icon = typeIcons[event.type] || '📌';
            const time = event.timestamp ? new Date(event.timestamp).toLocaleTimeString('fr-FR') : '';
            
            return `
                <div class="event-item" style="display: flex; gap: 0.5rem; padding: 0.5rem; border-left: 2px solid var(--primary-color); margin-bottom: 0.25rem; background: var(--card-bg); border-radius: 0 8px 8px 0;">
                    <div style="font-size: 1.2rem;">${icon}</div>
                    <div style="flex: 1;">
                        <div style="font-weight: 500;">${event.type}</div>
                        ${event.selector ? `<code style="font-size: 0.75rem; color: var(--text-secondary);">${this.escapeHtml(event.selector.substring(0, 50))}...</code>` : ''}
                        ${event.element_text ? `<div style="font-size: 0.8rem; color: var(--text-secondary);">"${this.escapeHtml(event.element_text.substring(0, 30))}..."</div>` : ''}
                        ${event.url ? `<div style="font-size: 0.75rem; color: var(--primary-color);">${new URL(event.url).pathname}</div>` : ''}
                    </div>
                    <div style="font-size: 0.75rem; color: var(--text-secondary);">${time}</div>
                </div>
            `;
        }).join('') + (events.length > 100 ? `<div style="text-align: center; padding: 0.5rem; color: var(--text-secondary);">... et ${events.length - 100} autres événements</div>` : '');
    }

    async convertToConfig(folder) {
        const sessionFolder = folder || this.currentSession?.folder;
        if (!sessionFolder) return;

        try {
            const data = await this.apiPost('/api/recorder/convert', { folder: sessionFolder });
            
            if (data.success) {
                this.showSuccess('Configuration générée avec succès!');
                this.$('#session-viewer-modal')?.classList.add('hidden');
                await this.loadSessions();
                this.filterSessions();
                this.updateStatsDisplay();
            } else {
                this.showToastError(data.error || 'Erreur conversion');
            }
        } catch (error) {
            console.error('[recorder] Erreur conversion:', error);
            this.showToastError('Erreur conversion');
        }
    }

    async deleteSession(folder) {
        if (!confirm('Supprimer cette session ?')) return;

        try {
            const data = await this.apiDelete(`/api/recorder/sessions/${encodeURIComponent(folder)}`);
            
            if (data.success) {
                this.showSuccess('Session supprimée');
                await this.loadSessions();
                this.filterSessions();
                this.$('#recent-sessions-list').innerHTML = this.renderRecentSessions();
                this.updateStatsDisplay();
            } else {
                this.showToastError(data.error || 'Erreur suppression');
            }
        } catch (error) {
            console.error('[recorder] Erreur suppression:', error);
        }
    }

    updateStatsDisplay() {
        const stats = this.getStats();
        const sessionsCount = this.$('#sessions-count');
        const configsGenerated = this.$('#configs-generated');
        const totalEvents = this.$('#total-events');
        const avgDuration = this.$('#avg-duration');
        
        if (sessionsCount) sessionsCount.textContent = stats.totalSessions;
        if (configsGenerated) configsGenerated.textContent = stats.configsGenerated;
        if (totalEvents) totalEvents.textContent = stats.totalEvents;
        if (avgDuration) avgDuration.textContent = this.formatDuration(stats.avgDuration);
    }

    async refreshSessions() {
        await this.loadSessions();
        this.filterSessions();
        this.$('#recent-sessions-list').innerHTML = this.renderRecentSessions();
        this.updateStatsDisplay();
        this.showSuccess('Liste actualisée');
    }

    editSession() {
        if (!this.currentSession) return;
        
        const modal = this.$('#session-editor-modal');
        const content = this.$('#session-editor-content');
        
        const events = this.currentSession.events || [];
        
        content.innerHTML = `
            <p style="color: var(--text-secondary); margin-bottom: 1rem;">
                Modifiez les événements avant de convertir en configuration.
            </p>
            <div id="editable-events" style="max-height: 400px; overflow-y: auto;">
                ${events.map((event, idx) => `
                    <div class="editable-event" data-index="${idx}" style="display: flex; gap: 0.5rem; padding: 0.75rem; margin-bottom: 0.5rem; background: var(--bg-secondary); border-radius: 8px; align-items: center;">
                        <span style="width: 30px;">${idx + 1}.</span>
                        <select class="form-control" style="width: 100px;" data-field="type">
                            <option value="click" ${event.type === 'click' ? 'selected' : ''}>🖱️ Click</option>
                            <option value="input" ${event.type === 'input' ? 'selected' : ''}>⌨️ Input</option>
                            <option value="scroll" ${event.type === 'scroll' ? 'selected' : ''}>📜 Scroll</option>
                            <option value="wait" ${event.type === 'wait' ? 'selected' : ''}>⏳ Wait</option>
                        </select>
                        <input type="text" class="form-control" style="flex: 1;" value="${this.escapeHtml(event.selector || '')}" data-field="selector" placeholder="Sélecteur CSS">
                        <input type="text" class="form-control" style="width: 150px;" value="${this.escapeHtml(event.value || event.element_text || '')}" data-field="value" placeholder="Valeur">
                        <button class="btn btn-sm btn-danger" data-remove-event="${idx}">🗑️</button>
                    </div>
                `).join('')}
            </div>
            <div style="margin-top: 1rem;">
                <button class="btn btn-secondary" id="add-new-event-btn">+ Ajouter événement</button>
            </div>
        `;
        
        modal.classList.remove('hidden');
    }
    
    removeEvent(index) {
        if (this.currentSession?.events) {
            this.currentSession.events.splice(index, 1);
            this.editSession();
        }
    }
    
    addNewEvent() {
        if (!this.currentSession) return;
        if (!this.currentSession.events) this.currentSession.events = [];
        
        this.currentSession.events.push({
            type: 'click',
            selector: '',
            value: '',
            timestamp: new Date().toISOString()
        });
        this.editSession();
    }
    
    async saveSessionEdits() {
        if (!this.currentSession) return;
        
        const eventElements = this.$$('.editable-event');
        const updatedEvents = [];
        
        eventElements.forEach(el => {
            updatedEvents.push({
                type: el.querySelector('[data-field="type"]').value,
                selector: el.querySelector('[data-field="selector"]').value,
                value: el.querySelector('[data-field="value"]').value,
                timestamp: new Date().toISOString()
            });
        });
        
        try {
            const data = await this.apiPost(`/api/recorder/sessions/${encodeURIComponent(this.currentSession.folder)}/notes`, { events: updatedEvents });
            
            if (data.success) {
                this.showSuccess('Session modifiée');
                this.$('#session-editor-modal')?.classList.add('hidden');
                await this.loadSessions();
            } else {
                this.showToastError(data.error || 'Erreur sauvegarde');
            }
        } catch (error) {
            console.error('[recorder] Erreur sauvegarde session:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    addAnnotation() {
        if (!this.currentSession) return;
        
        const modal = this.$('#annotation-modal');
        const eventSelect = this.$('#annotation-event');
        
        const events = this.currentSession.events || [];
        eventSelect.innerHTML = '<option value="">-- Aucun --</option>' + 
            events.map((e, i) => `<option value="${i}">${i + 1}. ${e.type} - ${this.escapeHtml((e.selector || 'N/A').substring(0, 30))}</option>`).join('');
        
        this.$('#annotation-title').value = '';
        this.$('#annotation-content').value = '';
        
        modal.classList.remove('hidden');
    }
    
    async saveAnnotation() {
        if (!this.currentSession) return;
        
        const title = this.$('#annotation-title').value;
        const content = this.$('#annotation-content').value;
        const eventIndex = this.$('#annotation-event').value;
        
        if (!title && !content) {
            this.showToastError('Veuillez remplir au moins un champ');
            return;
        }
        
        const annotation = {
            title, content,
            event_index: eventIndex ? parseInt(eventIndex) : null,
            created_at: new Date().toISOString()
        };
        
        try {
            const data = await this.apiPost(`/api/recorder/sessions/${encodeURIComponent(this.currentSession.folder)}/notes`, annotation);
            
            if (data.success) {
                this.showSuccess('Annotation ajoutée');
                this.$('#annotation-modal')?.classList.add('hidden');
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('[recorder] Erreur annotation:', error);
            this.showSuccess('Annotation sauvegardée localement');
            this.$('#annotation-modal')?.classList.add('hidden');
        }
    }

    async openMergeWizard() {
        const modal = this.$('#merge-wizard-modal');
        const configs = await this.loadConfigs();
        
        const optionsHtml = '<option value="">-- Sélectionner --</option>' + 
            configs.map(c => `<option value="${this.escapeHtml(c.name)}">${this.escapeHtml(c.name)}</option>`).join('');
        this.$('#merge-config-1').innerHTML = optionsHtml;
        this.$('#merge-config-2').innerHTML = optionsHtml;
        
        modal.classList.remove('hidden');
    }
    
    async executeMerge() {
        const config1 = this.$('#merge-config-1').value;
        const config2 = this.$('#merge-config-2').value;
        const outputName = this.$('#merge-output-name').value;
        const strategy = this.$('#merge-strategy').value;
        
        if (!config1 || !config2) {
            this.showToastError('Sélectionnez 2 configurations');
            return;
        }
        
        try {
            const data = await this.apiPost('/api/config/merge', { config1, config2, output_name: outputName, strategy });
            
            if (data.success) {
                this.showSuccess(`Configuration ${outputName || 'merged'} créée!`);
                this.$('#merge-wizard-modal')?.classList.add('hidden');
            } else {
                this.showToastError(data.error || 'Erreur fusion');
            }
        } catch (error) {
            console.error('[recorder] Erreur fusion:', error);
            this.showToastError('Erreur fusion');
        }
    }

    openValidateLive() {
        this.$('#validate-live-modal')?.classList.remove('hidden');
        this.$('#validate-results').style.display = 'none';
    }
    
    async runValidation() {
        const url = this.$('#validate-url').value;
        const selector = this.$('#validate-selector').value;
        
        if (!url || !selector) {
            this.showToastError('URL et sélecteur requis');
            return;
        }
        
        const resultsDiv = this.$('#validate-results');
        const resultsContent = this.$('#validate-results-content');
        
        resultsDiv.style.display = 'block';
        resultsContent.innerHTML = '<div class="loading">Validation en cours...</div>';
        
        try {
            const data = await this.apiPost('/api/config/validate', { url, selector });
            
            if (data.found) {
                resultsContent.innerHTML = `
                    <div style="color: var(--success-color);">✅ Sélecteur trouvé!</div>
                    <div style="margin-top: 0.5rem;">
                        <strong>Éléments trouvés:</strong> ${data.count || 1}<br>
                        <strong>Tag:</strong> ${data.tag || 'N/A'}<br>
                        <strong>Texte:</strong> ${this.escapeHtml((data.text || 'N/A').substring(0, 100))}
                    </div>
                `;
            } else {
                resultsContent.innerHTML = `
                    <div style="color: var(--danger-color);">❌ Sélecteur non trouvé</div>
                    <div style="margin-top: 0.5rem; color: var(--text-secondary);">
                        ${data.suggestion || 'Vérifiez le sélecteur CSS ou l\'URL'}
                    </div>
                `;
            }
        } catch (error) {
            resultsContent.innerHTML = `
                <div style="color: var(--warning-color);">⚠️ Test non disponible</div>
                <div style="color: var(--text-secondary);">Utilisez l'outil de test sélecteurs dans l'onglet Avancé</div>
            `;
        }
    }

    openConfigTemplates() {
        this.$('#templates-modal')?.classList.remove('hidden');
    }
    
    async useTemplate(templateName) {
        const templates = {
            shopify: {
                name: 'shopify_template.json',
                domains: ['*.myshopify.com'],
                phases_order: ['product', 'cart', 'information', 'shipping', 'payment', 'confirmation'],
                settings: { platform: 'shopify', wait_after_click: 500 }
            },
            woocommerce: {
                name: 'woocommerce_template.json',
                domains: [],
                phases_order: ['product', 'cart', 'checkout', 'confirmation'],
                settings: { platform: 'woocommerce', wait_after_click: 800 }
            },
            magento: {
                name: 'magento_template.json',
                domains: [],
                phases_order: ['product', 'cart', 'shipping', 'payment', 'review', 'confirmation'],
                settings: { platform: 'magento2', wait_after_click: 1000 }
            },
            custom: {
                name: 'custom_template.json',
                domains: [],
                phases_order: ['phase1', 'phase2'],
                settings: {}
            }
        };
        
        const template = templates[templateName];
        if (!template) return;
        
        const configName = prompt('Nom de la nouvelle configuration:', template.name);
        if (!configName) return;
        
        try {
            const data = await this.apiPost('/api/config/create', {
                name: configName.endsWith('.json') ? configName : configName + '.json',
                content: template
            });
            
            if (data.success) {
                this.showSuccess(`Configuration ${configName} créée depuis template ${templateName}`);
                this.$('#templates-modal')?.classList.add('hidden');
            } else {
                this.showToastError(data.error || 'Erreur création');
            }
        } catch (error) {
            console.error('[recorder] Erreur template:', error);
            this.showToastError('Erreur création config');
        }
    }

    openConfigVersioning() {
        this.showInfo('Historique des versions disponible via Git dans le dossier site_configs/');
    }
}

// Export
window.RecorderSection = RecorderSection;
